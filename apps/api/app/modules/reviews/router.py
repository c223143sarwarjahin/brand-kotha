"""`/reviews*` endpoints (A5)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.database import get_db
from app.models.user import User, UserRole
from app.modules.reviews import service
from app.modules.reviews.schemas import (
    PublicReviewTeaserListResponse,
    ReviewCreate,
    ReviewListResponse,
    ReviewRead,
)

router = APIRouter(tags=["Reviews"])

_require_creator_or_brand = require_role(UserRole.CREATOR, UserRole.BRAND)


@router.get("/reviews/public/featured", response_model=PublicReviewTeaserListResponse)
async def list_public_featured_reviews(
    limit: int = 3,
    db: AsyncSession = Depends(get_db),
) -> PublicReviewTeaserListResponse:
    """No auth — powers the landing page's testimonials section."""
    items = await service.list_public_featured_reviews(db, limit=limit)
    return PublicReviewTeaserListResponse(items=items)


@router.post("/pitches/{pitch_id}/reviews", response_model=ReviewRead, status_code=201)
async def submit_review(
    pitch_id: uuid.UUID,
    body: ReviewCreate,
    current_user: User = Depends(_require_creator_or_brand),
    db: AsyncSession = Depends(get_db),
) -> ReviewRead:
    review = await service.submit_review(db, current_user, pitch_id=pitch_id, data=body)
    await db.commit()
    return ReviewRead.model_validate(review)


@router.get("/reviews/me", response_model=ReviewListResponse)
async def list_my_reviews(
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(_require_creator_or_brand),
    db: AsyncSession = Depends(get_db),
) -> ReviewListResponse:
    rows, total = await service.list_reviews_for_user(
        db, current_user.id, page=page, page_size=page_size
    )
    return ReviewListResponse(
        items=[ReviewRead.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/pitches/{pitch_id}/reviews", response_model=list[ReviewRead])
async def list_pitch_reviews(
    pitch_id: uuid.UUID,
    current_user: User = Depends(_require_creator_or_brand),
    db: AsyncSession = Depends(get_db),
) -> list[ReviewRead]:
    rows = await service.list_reviews_for_pitch(db, current_user, pitch_id=pitch_id)
    return [ReviewRead.model_validate(r) for r in rows]
