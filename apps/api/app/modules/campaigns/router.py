"""`/campaigns*` endpoints (A4)."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.database import get_db
from app.models.user import User, UserRole
from app.modules.campaigns import service
from app.modules.campaigns.schemas import (
    CampaignCreate,
    CampaignListResponse,
    CampaignRead,
    CampaignUpdate,
    PublicCampaignTeaserListResponse,
)

router = APIRouter(prefix="/campaigns", tags=["Campaigns"])

_require_brand = require_role(UserRole.BRAND)
_require_creator_or_brand = require_role(UserRole.CREATOR, UserRole.BRAND)


@router.get("/public/featured", response_model=PublicCampaignTeaserListResponse)
async def list_public_featured_campaigns(
    limit: int = Query(default=4, ge=1, le=12),
    db: AsyncSession = Depends(get_db),
) -> PublicCampaignTeaserListResponse:
    """No auth — powers the logged-out landing page's featured-briefs
    section. Two path segments, so it can never collide with
    `/{campaign_id}` regardless of registration order."""
    items, total_open = await service.list_public_featured_campaigns(db, limit=limit)
    return PublicCampaignTeaserListResponse(items=items, total_open=total_open)


@router.post("", response_model=CampaignRead, status_code=201)
async def create_campaign(
    body: CampaignCreate,
    current_user: User = Depends(_require_brand),
    db: AsyncSession = Depends(get_db),
) -> CampaignRead:
    campaign = await service.create_campaign(db, current_user, body)
    await db.commit()
    return CampaignRead.model_validate(campaign)


@router.get("", response_model=CampaignListResponse)
async def list_campaigns(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = None,
    niche: str | None = None,
    platform: str | None = None,
    sort: str = Query(default="match_score", pattern="^(match_score|budget_desc|newest)$"),
    current_user: User = Depends(_require_creator_or_brand),
    db: AsyncSession = Depends(get_db),
) -> CampaignListResponse:
    if current_user.role == UserRole.BRAND:
        rows, total = await service.list_my_campaigns(
            db, current_user, page=page, page_size=page_size
        )
        items = [CampaignRead.model_validate(c) for c in rows]
    else:
        # search/niche/platform/sort are a creator-feed-only concern — a
        # brand's own-campaigns list has no such filter bar in the
        # prototype, so these are silently ignored for that role rather
        # than erroring.
        items, total = await service.list_open_campaigns_ranked(
            db,
            current_user,
            page=page,
            page_size=page_size,
            search=search,
            niche=niche,
            platform=platform,
            sort=sort,
        )

    return CampaignListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{campaign_id}", response_model=CampaignRead)
async def get_campaign(
    campaign_id: uuid.UUID,
    current_user: User = Depends(_require_creator_or_brand),
    db: AsyncSession = Depends(get_db),
) -> CampaignRead:
    if current_user.role == UserRole.BRAND:
        campaign = await service.get_campaign_for_brand(db, current_user, campaign_id=campaign_id)
        return CampaignRead.model_validate(campaign)

    return await service.get_campaign_for_creator(db, current_user, campaign_id=campaign_id)


@router.put("/{campaign_id}", response_model=CampaignRead)
async def update_campaign(
    campaign_id: uuid.UUID,
    body: CampaignUpdate,
    current_user: User = Depends(_require_brand),
    db: AsyncSession = Depends(get_db),
) -> CampaignRead:
    campaign = await service.update_campaign(db, current_user, campaign_id=campaign_id, data=body)
    await db.commit()
    return CampaignRead.model_validate(campaign)
