"""`/campaigns/{id}/pitches` and `/pitches/*` endpoints (A4). Kept in one
router without a shared path prefix since the resource is nested under
campaigns for creation/brand-listing but top-level for everything else."""

import uuid

import redis.asyncio as redis
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.redis import get_redis
from app.models.application import Application, ApplicationStatus
from app.models.campaign import Campaign
from app.models.profile import Profile
from app.models.user import User, UserRole
from app.modules.pitches import service
from app.modules.pitches.schemas import (
    CreatorSummary,
    DeliverableSubmit,
    PitchCreate,
    PitchListResponse,
    PitchRead,
    PitchStatusUpdate,
)

router = APIRouter(tags=["Pitches"])

_require_creator = require_role(UserRole.CREATOR)
_require_brand = require_role(UserRole.BRAND)
_require_creator_or_brand = require_role(UserRole.CREATOR, UserRole.BRAND)

_DAILY_PITCH_QUOTA = 30
_QUOTA_WINDOW_SECONDS = 86400


async def _enforce_daily_pitch_quota(
    current_user: User = Depends(_require_creator),
    redis_client: redis.Redis = Depends(get_redis),
) -> None:
    await enforce_rate_limit(
        redis_client,
        key=f"pitch_submit:{current_user.id}",
        limit=_DAILY_PITCH_QUOTA,
        window_seconds=_QUOTA_WINDOW_SECONDS,
    )


async def _to_pitch_read(db: AsyncSession, application: Application) -> PitchRead:
    campaign = await db.get(Campaign, application.campaign_id)
    creator_profile = await db.get(Profile, application.creator_id)

    # Built from an explicit dict, not `model_validate(application, ...)` —
    # `Application.creator` is a relationship onto `User`, not `Profile`,
    # and from_attributes mode would otherwise try to auto-populate the
    # nested `creator` field from that relationship and fail validation
    # against `CreatorSummary`'s (profile-shaped) fields.
    return PitchRead.model_validate(
        {
            "id": application.id,
            "campaign_id": application.campaign_id,
            "creator_id": application.creator_id,
            "proposed_rate_bdt": application.proposed_rate_bdt,
            "pitch_message": application.pitch_message,
            "screening_answer": application.screening_answer,
            "match_score": application.match_score,
            "match_breakdown": application.match_breakdown,
            "status": application.status,
            "deliverable_url": application.deliverable_url,
            "deliverable_status": application.deliverable_status,
            "accepted_at": application.accepted_at,
            "created_at": application.created_at,
            "campaign_title": campaign.title if campaign else None,
            "creator": CreatorSummary.model_validate(creator_profile) if creator_profile else None,
        }
    )


@router.post("/campaigns/{campaign_id}/pitches", response_model=PitchRead, status_code=201)
async def submit_pitch(
    campaign_id: uuid.UUID,
    body: PitchCreate,
    current_user: User = Depends(_require_creator),
    db: AsyncSession = Depends(get_db),
    _quota: None = Depends(_enforce_daily_pitch_quota),
) -> PitchRead:
    application = await service.submit_pitch(db, current_user, campaign_id=campaign_id, data=body)
    await db.commit()
    return await _to_pitch_read(db, application)


@router.get("/campaigns/{campaign_id}/pitches", response_model=PitchListResponse)
async def list_campaign_pitches(
    campaign_id: uuid.UUID,
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(_require_brand),
    db: AsyncSession = Depends(get_db),
) -> PitchListResponse:
    rows, total = await service.list_campaign_pitches(
        db, current_user, campaign_id=campaign_id, page=page, page_size=page_size
    )
    items = [await _to_pitch_read(db, a) for a in rows]
    return PitchListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/pitches", response_model=PitchListResponse)
async def list_brand_pitches(
    campaign_id: uuid.UUID | None = None,
    status: ApplicationStatus | None = None,
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(_require_brand),
    db: AsyncSession = Depends(get_db),
) -> PitchListResponse:
    rows, total = await service.list_brand_pitches(
        db,
        current_user,
        campaign_id=campaign_id,
        status=status,
        page=page,
        page_size=page_size,
    )
    items = [await _to_pitch_read(db, a) for a in rows]
    return PitchListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/pitches/me", response_model=PitchListResponse)
async def list_my_pitches(
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(_require_creator),
    db: AsyncSession = Depends(get_db),
) -> PitchListResponse:
    rows, total = await service.list_my_pitches(db, current_user, page=page, page_size=page_size)
    items = [await _to_pitch_read(db, a) for a in rows]
    return PitchListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/pitches/{pitch_id}", response_model=PitchRead)
async def get_pitch(
    pitch_id: uuid.UUID,
    current_user: User = Depends(_require_creator_or_brand),
    db: AsyncSession = Depends(get_db),
) -> PitchRead:
    application = await service.get_pitch(db, current_user, pitch_id=pitch_id)
    return await _to_pitch_read(db, application)


@router.patch("/pitches/{pitch_id}/status", response_model=PitchRead)
async def update_pitch_status(
    pitch_id: uuid.UUID,
    body: PitchStatusUpdate,
    current_user: User = Depends(_require_brand),
    db: AsyncSession = Depends(get_db),
) -> PitchRead:
    application = await service.update_pitch_status(
        db, current_user, pitch_id=pitch_id, new_status=body.status
    )
    await db.commit()
    return await _to_pitch_read(db, application)


@router.post("/pitches/{pitch_id}/withdraw", response_model=PitchRead)
async def withdraw_pitch(
    pitch_id: uuid.UUID,
    current_user: User = Depends(_require_creator),
    db: AsyncSession = Depends(get_db),
) -> PitchRead:
    application = await service.withdraw_pitch(db, current_user, pitch_id=pitch_id)
    await db.commit()
    return await _to_pitch_read(db, application)


@router.post("/pitches/{pitch_id}/deliverable", response_model=PitchRead)
async def submit_deliverable(
    pitch_id: uuid.UUID,
    body: DeliverableSubmit,
    current_user: User = Depends(_require_creator),
    db: AsyncSession = Depends(get_db),
) -> PitchRead:
    application = await service.submit_deliverable(
        db, current_user, pitch_id=pitch_id, deliverable_url=body.deliverable_url
    )
    await db.commit()
    return await _to_pitch_read(db, application)


@router.post("/pitches/{pitch_id}/deliverable/approve", response_model=PitchRead)
async def approve_deliverable(
    pitch_id: uuid.UUID,
    current_user: User = Depends(_require_brand),
    db: AsyncSession = Depends(get_db),
) -> PitchRead:
    application = await service.approve_deliverable(db, current_user, pitch_id=pitch_id)
    await db.commit()
    return await _to_pitch_read(db, application)
