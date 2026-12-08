"""`/reviews*` business logic (A5) — ADR 005 eligibility gating (an
`APPROVED` deliverable, or a 7-day fallback from `accepted_at`), one
review per side per deal, and the single-statement aggregate recompute
shared with admin hide-review (Akash's `moderation` module calls this
same function after hiding a review — the recompute logic itself lives
here so there is exactly one place that can get it wrong).
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProblemDetailException
from app.models.application import Application, ApplicationStatus, DeliverableStatus
from app.models.brand_profile import BrandProfile
from app.models.campaign import Campaign
from app.models.profile import Profile
from app.models.review import Review
from app.models.user import User, UserRole
from app.modules.reviews.schemas import PublicReviewTeaser, ReviewCreate

_REVIEW_FALLBACK_DAYS = 7


def _is_eligible_for_review(application: Application) -> bool:
    if application.status != ApplicationStatus.ACCEPTED:
        return False
    if application.deliverable_status == DeliverableStatus.APPROVED:
        return True
    if application.accepted_at is None:
        return False
    return datetime.now(UTC) - application.accepted_at >= timedelta(days=_REVIEW_FALLBACK_DAYS)


async def recompute_review_aggregate(db: AsyncSession, *, user_id: uuid.UUID) -> None:
    """One `UPDATE ... SET x = (correlated SELECT)` per call — never a
    SELECT-then-UPDATE round trip in Python, which is what "single
    statement" buys: the aggregate can never observe a different row
    count between computing it and writing it."""
    user = await db.get(User, user_id)
    if user is None:
        return

    avg_subquery = (
        select(func.coalesce(func.avg(Review.stars), 0))
        .where(Review.to_user_id == user_id, Review.is_hidden.is_(False))
        .scalar_subquery()
    )
    count_subquery = (
        select(func.count())
        .where(Review.to_user_id == user_id, Review.is_hidden.is_(False))
        .scalar_subquery()
    )

    model = Profile if user.role == UserRole.CREATOR else BrandProfile
    await db.execute(
        update(model)
        .where(model.id == user_id)
        .values(avg_rating=avg_subquery, review_count=count_subquery)
    )


async def _get_application_and_counterparty(
    db: AsyncSession, current_user: User, *, pitch_id: uuid.UUID
) -> tuple[Application, uuid.UUID]:
    application = await db.get(Application, pitch_id)
    if application is None:
        raise ProblemDetailException(status_code=404, title="Not Found", detail="Pitch not found.")

    campaign = await db.get(Campaign, application.campaign_id)
    if campaign is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Campaign not found."
        )

    if current_user.id == application.creator_id:
        return application, campaign.brand_id
    if current_user.id == campaign.brand_id:
        return application, application.creator_id

    raise ProblemDetailException(
        status_code=403, title="Forbidden", detail="You are not a party to this collaboration."
    )


async def submit_review(
    db: AsyncSession, current_user: User, *, pitch_id: uuid.UUID, data: ReviewCreate
) -> Review:
    application, to_user_id = await _get_application_and_counterparty(
        db, current_user, pitch_id=pitch_id
    )

    if not _is_eligible_for_review(application):
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail=(
                "This collaboration is not yet eligible for a review — the deliverable "
                "must be approved, or 7 days must pass since the pitch was accepted."
            ),
        )

    review = Review(
        application_id=application.id,
        from_user_id=current_user.id,
        to_user_id=to_user_id,
        stars=data.stars,
        comment=data.comment,
    )
    db.add(review)
    try:
        await db.flush()
    except IntegrityError as exc:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail="You have already reviewed this collaboration.",
        ) from exc

    await recompute_review_aggregate(db, user_id=to_user_id)
    return review


async def list_reviews_for_user(
    db: AsyncSession, user_id: uuid.UUID, *, page: int, page_size: int
) -> tuple[list[Review], int]:
    base = select(Review).where(Review.to_user_id == user_id, Review.is_hidden.is_(False))
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = await db.scalars(
        base.order_by(Review.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    return list(rows.all()), total


async def list_reviews_for_pitch(
    db: AsyncSession, current_user: User, *, pitch_id: uuid.UUID
) -> list[Review]:
    await _get_application_and_counterparty(db, current_user, pitch_id=pitch_id)
    rows = await db.scalars(
        select(Review).where(Review.application_id == pitch_id).order_by(Review.created_at.asc())
    )
    return list(rows.all())


async def list_public_featured_reviews(db: AsyncSession, *, limit: int) -> list[PublicReviewTeaser]:
    """The landing page's testimonials — highest-rated, non-hidden reviews
    with a real comment, reviewer identified only by display name + role."""
    rows = (
        await db.execute(
            select(Review)
            .where(
                Review.is_hidden.is_(False),
                Review.stars >= 4,
                func.length(Review.comment) >= 20,
            )
            .order_by(Review.stars.desc(), Review.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    if not rows:
        return []

    user_roles = {
        row.id: row.role
        for row in (
            await db.scalars(select(User).where(User.id.in_([r.from_user_id for r in rows])))
        ).all()
    }
    creator_ids = [uid for uid, role in user_roles.items() if role == UserRole.CREATOR]
    brand_ids = [uid for uid, role in user_roles.items() if role == UserRole.BRAND]

    creator_names = {
        row.id: row.display_name
        for row in (await db.scalars(select(Profile).where(Profile.id.in_(creator_ids)))).all()
    }
    brand_names = {
        row.id: row.brand_name
        for row in (
            await db.scalars(select(BrandProfile).where(BrandProfile.id.in_(brand_ids)))
        ).all()
    }

    teasers: list[PublicReviewTeaser] = []
    for review in rows:
        role = user_roles.get(review.from_user_id)
        name = (
            creator_names.get(review.from_user_id)
            if role == UserRole.CREATOR
            else brand_names.get(review.from_user_id)
        )
        if not name:
            continue
        teasers.append(
            PublicReviewTeaser(
                stars=review.stars,
                comment=review.comment,
                reviewer_name=name,
                reviewer_role=role.value if role else "CREATOR",
            )
        )
    return teasers
