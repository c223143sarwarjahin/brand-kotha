"""`/pitches*` business logic (A4) — submission with the single-pitch
invariant and a match-score snapshot, brand accept/decline under
`SELECT ... FOR UPDATE` on the campaign row (the lock that makes "only one
accepted pitch per campaign" race-free), and the canonical conversation
upsert fired the moment a pitch is accepted.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProblemDetailException
from app.models.application import Application, ApplicationStatus, DeliverableStatus
from app.models.campaign import Campaign, CampaignStatus
from app.models.conversation import Conversation
from app.models.profile import Profile
from app.models.user import User, UserRole
from app.modules.matching.engine import calculate_match_score
from app.modules.pitches.schemas import PitchCreate

_DAILY_PITCH_QUOTA = 30


async def get_or_create_conversation(
    db: AsyncSession, *, user_a_id: uuid.UUID, user_b_id: uuid.UUID
) -> Conversation:
    """The canonical pair is ordered (`user_one_id < user_two_id`, enforced
    by `check_canonical_user_order`) so the same two people always land on
    the same thread regardless of who messages whom, or which collaboration
    brought them together this time (ADR 006 — one thread per pair, deal
    context switches inside it rather than forking a new thread)."""
    user_one_id, user_two_id = sorted((user_a_id, user_b_id), key=str)
    conversation = await db.scalar(
        select(Conversation).where(
            Conversation.user_one_id == user_one_id, Conversation.user_two_id == user_two_id
        )
    )
    if conversation is not None:
        return conversation

    conversation = Conversation(user_one_id=user_one_id, user_two_id=user_two_id)
    db.add(conversation)
    await db.flush()
    return conversation


async def submit_pitch(
    db: AsyncSession, creator: User, *, campaign_id: uuid.UUID, data: PitchCreate
) -> Application:
    campaign = await db.get(Campaign, campaign_id)
    if campaign is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Campaign not found."
        )
    if campaign.status != CampaignStatus.OPEN:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail="This campaign is no longer accepting pitches.",
        )

    if campaign.screening_question and not data.screening_answer:
        raise ProblemDetailException(
            status_code=422,
            title="Validation Error",
            detail="This campaign requires an answer to its screening question.",
        )

    profile = await db.get(Profile, creator.id)
    if profile is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Profile does not exist for this account."
        )
    score, breakdown = calculate_match_score(
        creator_niche=profile.niche,
        creator_platform=profile.platform.value,
        creator_rate_bdt=profile.rate_or_budget_bdt,
        campaign_category=campaign.category,
        campaign_platform=campaign.platform.value,
        campaign_budget_bdt=campaign.budget_bdt,
    )

    application = Application(
        campaign_id=campaign.id,
        creator_id=creator.id,
        proposed_rate_bdt=data.proposed_rate_bdt,
        pitch_message=data.pitch_message,
        screening_answer=data.screening_answer,
        match_score=score,
        match_breakdown=breakdown,
    )
    db.add(application)
    try:
        await db.flush()
    except IntegrityError as exc:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail="You have already pitched this campaign.",
        ) from exc

    return application


async def get_pitch(db: AsyncSession, user: User, *, pitch_id: uuid.UUID) -> Application:
    application = await db.get(Application, pitch_id)
    if application is None:
        raise ProblemDetailException(status_code=404, title="Not Found", detail="Pitch not found.")

    if user.role == UserRole.CREATOR:
        if application.creator_id != user.id:
            raise ProblemDetailException(
                status_code=403, title="Forbidden", detail="This pitch belongs to another creator."
            )
    elif user.role == UserRole.BRAND:
        campaign = await db.get(Campaign, application.campaign_id)
        if campaign is None or campaign.brand_id != user.id:
            raise ProblemDetailException(
                status_code=403,
                title="Forbidden",
                detail="This pitch is on a campaign belonging to another brand.",
            )

    return application


async def list_my_pitches(
    db: AsyncSession, creator: User, *, page: int, page_size: int
) -> tuple[list[Application], int]:
    base = select(Application).where(Application.creator_id == creator.id)
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = await db.scalars(
        base.order_by(Application.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    return list(rows.all()), total


async def list_brand_pitches(
    db: AsyncSession,
    brand: User,
    *,
    campaign_id: uuid.UUID | None,
    status: ApplicationStatus | None,
    page: int,
    page_size: int,
) -> tuple[list[Application], int]:
    """The "Incoming Creator Pitches" screen's aggregate view — every
    pitch across every campaign this brand owns, not one campaign at a
    time. A join, not an N+1 over `list_campaign_pitches` per campaign."""
    filters = [Campaign.brand_id == brand.id]
    if campaign_id is not None:
        filters.append(Application.campaign_id == campaign_id)
    if status is not None:
        filters.append(Application.status == status)

    base = (
        select(Application).join(Campaign, Campaign.id == Application.campaign_id).where(*filters)
    )
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = await db.scalars(
        base.order_by(Application.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    return list(rows.all()), total


async def list_campaign_pitches(
    db: AsyncSession, brand: User, *, campaign_id: uuid.UUID, page: int, page_size: int
) -> tuple[list[Application], int]:
    campaign = await db.get(Campaign, campaign_id)
    if campaign is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Campaign not found."
        )
    if campaign.brand_id != brand.id:
        raise ProblemDetailException(
            status_code=403, title="Forbidden", detail="This campaign belongs to another brand."
        )

    base = select(Application).where(Application.campaign_id == campaign_id)
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = await db.scalars(
        base.order_by(Application.match_score.desc(), Application.created_at.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(rows.all()), total


async def update_pitch_status(
    db: AsyncSession, brand: User, *, pitch_id: uuid.UUID, new_status: ApplicationStatus
) -> Application:
    if new_status not in (ApplicationStatus.ACCEPTED, ApplicationStatus.DECLINED):
        raise ProblemDetailException(
            status_code=422,
            title="Validation Error",
            detail="A brand can only set a pitch to ACCEPTED or DECLINED.",
        )

    application = await db.get(Application, pitch_id)
    if application is None:
        raise ProblemDetailException(status_code=404, title="Not Found", detail="Pitch not found.")

    # Locks the campaign row for the duration of this transaction — two
    # concurrent accept attempts on the same campaign serialize here
    # instead of both succeeding.
    campaign = await db.scalar(
        select(Campaign).where(Campaign.id == application.campaign_id).with_for_update()
    )
    if campaign is None or campaign.brand_id != brand.id:
        raise ProblemDetailException(
            status_code=403,
            title="Forbidden",
            detail="This pitch is on a campaign belonging to another brand.",
        )

    if application.status != ApplicationStatus.PENDING:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail=f"This pitch is already {application.status.value.lower()}.",
        )

    if new_status == ApplicationStatus.DECLINED:
        application.status = ApplicationStatus.DECLINED
        await db.flush()
        return application

    if campaign.status != CampaignStatus.OPEN:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail="This campaign is no longer open — another pitch was already accepted.",
        )

    application.status = ApplicationStatus.ACCEPTED
    application.accepted_at = datetime.now(UTC)
    campaign.status = CampaignStatus.CLOSED

    await db.execute(
        update(Application)
        .where(
            Application.campaign_id == campaign.id,
            Application.id != application.id,
            Application.status == ApplicationStatus.PENDING,
        )
        .values(status=ApplicationStatus.DECLINED)
    )

    await get_or_create_conversation(db, user_a_id=brand.id, user_b_id=application.creator_id)
    await db.flush()
    return application


async def withdraw_pitch(db: AsyncSession, creator: User, *, pitch_id: uuid.UUID) -> Application:
    application = await db.get(Application, pitch_id)
    if application is None:
        raise ProblemDetailException(status_code=404, title="Not Found", detail="Pitch not found.")
    if application.creator_id != creator.id:
        raise ProblemDetailException(
            status_code=403, title="Forbidden", detail="This pitch belongs to another creator."
        )
    if application.status != ApplicationStatus.PENDING:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail=f"This pitch is already {application.status.value.lower()} — cannot withdraw.",
        )

    application.status = ApplicationStatus.WITHDRAWN
    await db.flush()
    return application


async def submit_deliverable(
    db: AsyncSession, creator: User, *, pitch_id: uuid.UUID, deliverable_url: str
) -> Application:
    """A5 happy path only — the revision-request workflow (`revision_count`
    capped at two, `revision_notes`) is Akash's `moderation` module scope."""
    application = await db.get(Application, pitch_id)
    if application is None:
        raise ProblemDetailException(status_code=404, title="Not Found", detail="Pitch not found.")
    if application.creator_id != creator.id:
        raise ProblemDetailException(
            status_code=403, title="Forbidden", detail="This pitch belongs to another creator."
        )
    if application.status != ApplicationStatus.ACCEPTED:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail="A deliverable can only be submitted for an accepted pitch.",
        )

    application.deliverable_url = deliverable_url
    application.deliverable_status = DeliverableStatus.SUBMITTED
    await db.flush()
    return application


async def approve_deliverable(db: AsyncSession, brand: User, *, pitch_id: uuid.UUID) -> Application:
    """ADR 005: this is what makes a review eligible (or starts the
    7-day `accepted_at` fallback clock if the brand never acts)."""
    application = await db.get(Application, pitch_id)
    if application is None:
        raise ProblemDetailException(status_code=404, title="Not Found", detail="Pitch not found.")

    campaign = await db.get(Campaign, application.campaign_id)
    if campaign is None or campaign.brand_id != brand.id:
        raise ProblemDetailException(
            status_code=403,
            title="Forbidden",
            detail="This pitch is on a campaign belonging to another brand.",
        )

    if application.deliverable_status != DeliverableStatus.SUBMITTED:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail="Only a submitted deliverable can be approved.",
        )

    application.deliverable_status = DeliverableStatus.APPROVED
    await db.flush()
    return application
