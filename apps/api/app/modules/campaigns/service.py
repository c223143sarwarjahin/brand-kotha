"""`/campaigns*` business logic (A4) — CRUD for the brand owner, plus the
SQL-ranked, globally-paginated feed a creator sees (`ORDER BY` happens in
Postgres via `match_score_sql`, never a Python sort after the page is
already cut, which is what makes the pagination globally correct)."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProblemDetailException
from app.models.application import Application
from app.models.brand_profile import BrandProfile
from app.models.campaign import Campaign, CampaignStatus
from app.models.profile import Profile
from app.models.user import User
from app.modules.campaigns.schemas import (
    CampaignCreate,
    CampaignRead,
    CampaignUpdate,
    MatchBreakdown,
    PublicCampaignTeaser,
)
from app.modules.matching.engine import calculate_match_score
from app.modules.matching.sql_expression import match_score_sql


async def _require_creator_profile(db: AsyncSession, creator: User) -> Profile:
    profile = await db.get(Profile, creator.id)
    if profile is None:
        # Registration (A2) always creates one in the same transaction as
        # the user row — reaching here means that invariant broke.
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Profile does not exist for this account."
        )
    return profile


async def create_campaign(db: AsyncSession, brand: User, data: CampaignCreate) -> Campaign:
    campaign = Campaign(brand_id=brand.id, **data.model_dump())
    db.add(campaign)
    await db.flush()
    return campaign


async def _get_owned_campaign(db: AsyncSession, *, campaign_id: uuid.UUID, brand: User) -> Campaign:
    campaign = await db.get(Campaign, campaign_id)
    if campaign is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Campaign not found."
        )
    if campaign.brand_id != brand.id:
        raise ProblemDetailException(
            status_code=403, title="Forbidden", detail="This campaign belongs to another brand."
        )
    return campaign


async def update_campaign(
    db: AsyncSession, brand: User, *, campaign_id: uuid.UUID, data: CampaignUpdate
) -> Campaign:
    campaign = await _get_owned_campaign(db, campaign_id=campaign_id, brand=brand)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(campaign, field, value)
    await db.flush()
    return campaign


async def get_campaign_for_brand(
    db: AsyncSession, brand: User, *, campaign_id: uuid.UUID
) -> Campaign:
    return await _get_owned_campaign(db, campaign_id=campaign_id, brand=brand)


async def list_my_campaigns(
    db: AsyncSession, brand: User, *, page: int, page_size: int
) -> tuple[list[Campaign], int]:
    base = select(Campaign).where(Campaign.brand_id == brand.id)
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = await db.scalars(
        base.order_by(Campaign.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    return list(rows.all()), total


async def get_campaign_for_creator(
    db: AsyncSession, creator: User, *, campaign_id: uuid.UUID
) -> CampaignRead:
    campaign = await db.get(Campaign, campaign_id)
    if campaign is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Campaign not found."
        )

    profile = await _require_creator_profile(db, creator)
    score, breakdown = calculate_match_score(
        creator_niche=profile.niche,
        creator_platform=profile.platform.value,
        creator_rate_bdt=profile.rate_or_budget_bdt,
        campaign_category=campaign.category,
        campaign_platform=campaign.platform.value,
        campaign_budget_bdt=campaign.budget_bdt,
    )

    existing = await db.scalar(
        select(Application).where(
            Application.campaign_id == campaign.id, Application.creator_id == creator.id
        )
    )
    brand_profile = await db.get(BrandProfile, campaign.brand_id)
    brand_name = brand_profile.brand_name if brand_profile else None

    read = CampaignRead.model_validate(campaign)
    read = read.model_copy(
        update={
            "brand_name": brand_name,
            "match_score": score,
            "match_breakdown": MatchBreakdown.model_validate(breakdown),
            "my_application_id": existing.id if existing else None,
            "my_application_status": existing.status if existing else None,
        }
    )
    return read


async def list_open_campaigns_ranked(
    db: AsyncSession,
    creator: User,
    *,
    page: int,
    page_size: int,
    search: str | None = None,
    niche: str | None = None,
    platform: str | None = None,
    sort: str = "match_score",
) -> tuple[list[CampaignRead], int]:
    profile = await _require_creator_profile(db, creator)

    score_expr = match_score_sql(
        niche_col=Campaign.category,  # type: ignore[arg-type]
        platform_col=Campaign.platform,  # type: ignore[arg-type]
        budget_col=Campaign.budget_bdt,  # type: ignore[arg-type]
        creator_niche=profile.niche,
        creator_platform=profile.platform.value,
        creator_rate_bdt=profile.rate_or_budget_bdt,
    )

    filters = [Campaign.status == CampaignStatus.OPEN]
    if search:
        filters.append(Campaign.title.ilike(f"%{search}%"))
    if niche:
        filters.append(Campaign.category == niche)
    if platform:
        filters.append(Campaign.platform == platform)

    base = select(Campaign).where(*filters)
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0

    order_by = (
        (Campaign.budget_bdt.desc(),)
        if sort == "budget_desc"
        else (Campaign.created_at.desc(),)
        if sort == "newest"
        else (score_expr.desc(),)
    )

    stmt = (
        select(Campaign, score_expr)
        .where(*filters)
        .order_by(*order_by, Campaign.created_at.desc(), Campaign.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await db.execute(stmt)).all()

    campaign_ids = [campaign.id for campaign, _ in rows]
    existing_applications = {
        app.campaign_id: app
        for app in (
            await db.scalars(
                select(Application).where(
                    Application.campaign_id.in_(campaign_ids),
                    Application.creator_id == creator.id,
                )
            )
        ).all()
    }
    brand_names = {
        brand_profile.id: brand_profile.brand_name
        for brand_profile in (
            await db.scalars(
                select(BrandProfile).where(
                    BrandProfile.id.in_([campaign.brand_id for campaign, _ in rows])
                )
            )
        ).all()
    }

    items: list[CampaignRead] = []
    for campaign, _sql_score in rows:
        score, breakdown = calculate_match_score(
            creator_niche=profile.niche,
            creator_platform=profile.platform.value,
            creator_rate_bdt=profile.rate_or_budget_bdt,
            campaign_category=campaign.category,
            campaign_platform=campaign.platform.value,
            campaign_budget_bdt=campaign.budget_bdt,
        )
        existing = existing_applications.get(campaign.id)
        read = CampaignRead.model_validate(campaign).model_copy(
            update={
                "brand_name": brand_names.get(campaign.brand_id),
                "match_score": score,
                "match_breakdown": MatchBreakdown.model_validate(breakdown),
                "my_application_id": existing.id if existing else None,
                "my_application_status": existing.status if existing else None,
            }
        )
        items.append(read)

    return items, total


async def list_public_featured_campaigns(
    db: AsyncSession, *, limit: int
) -> tuple[list[PublicCampaignTeaser], int]:
    """The landing page's "Featured Open Campaign Briefs" — no auth, so the
    query is kept to a narrow, safe projection rather than reusing
    `CampaignRead` (which carries `brand_id` and internal briefing fields).
    Also returns the total OPEN count for the landing page's live stat
    row — one extra cheap count, not a second round trip from the caller."""
    open_filter = Campaign.status == CampaignStatus.OPEN
    total_open = (
        await db.scalar(
            select(func.count()).select_from(select(Campaign.id).where(open_filter).subquery())
        )
        or 0
    )

    rows = (
        await db.execute(
            select(Campaign)
            .where(open_filter)
            .order_by(Campaign.featured_until.desc().nullslast(), Campaign.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()

    brand_names = {
        row.id: row.brand_name
        for row in (
            await db.scalars(
                select(BrandProfile).where(BrandProfile.id.in_([c.brand_id for c in rows]))
            )
        ).all()
    }

    items = [
        PublicCampaignTeaser(
            id=c.id,
            title=c.title,
            brand_name=brand_names.get(c.brand_id),
            category=c.category,
            platform=c.platform,
            budget_bdt=c.budget_bdt,
            deliverables_count=len(c.deliverables),
        )
        for c in rows
    ]
    return items, total_open
