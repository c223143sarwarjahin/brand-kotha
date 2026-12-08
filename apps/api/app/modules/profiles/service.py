"""`/profiles/me` business logic (A3) — role-dispatched between `Profile`
and `BrandProfile` (ADR 007); kept free of FastAPI/HTTP concerns."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProblemDetailException
from app.models.brand_profile import BrandProfile
from app.models.profile import Profile
from app.models.user import User, UserRole
from app.modules.profiles.schemas import (
    BrandProfileRead,
    BrandProfileUpdate,
    CreatorProfileRead,
    CreatorProfileUpdate,
)


class _WithEmail:
    """`email` lives on `User`, everything else on the profile row — this
    lets `model_validate(..., from_attributes=True)` read both through one
    object instead of hand-copying every schema field."""

    def __init__(self, user: User, profile: Profile | BrandProfile) -> None:
        self._user = user
        self._profile = profile

    def __getattr__(self, name: str) -> object:
        if name == "email":
            return self._user.email
        return getattr(self._profile, name)


def _creator_read(user: User, profile: Profile) -> CreatorProfileRead:
    return CreatorProfileRead.model_validate(_WithEmail(user, profile))


def _brand_read(user: User, profile: BrandProfile) -> BrandProfileRead:
    return BrandProfileRead.model_validate(_WithEmail(user, profile))


async def get_my_profile(db: AsyncSession, user: User) -> CreatorProfileRead | BrandProfileRead:
    if user.role == UserRole.CREATOR:
        creator_profile = await db.get(Profile, user.id)
        if creator_profile is None:
            raise ProblemDetailException(
                status_code=404,
                title="Not Found",
                detail="Profile does not exist for this account.",
            )
        return _creator_read(user, creator_profile)

    brand_profile = await db.get(BrandProfile, user.id)
    if brand_profile is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Profile does not exist for this account."
        )
    return _brand_read(user, brand_profile)


async def update_creator_profile(
    db: AsyncSession, user: User, data: CreatorProfileUpdate
) -> CreatorProfileRead:
    profile = await db.get(Profile, user.id)
    if profile is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Profile does not exist for this account."
        )

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)

    try:
        await db.flush()
    except IntegrityError as exc:
        raise ProblemDetailException(
            status_code=409, title="Conflict", detail="This handle is already taken."
        ) from exc

    return _creator_read(user, profile)


async def update_brand_profile(
    db: AsyncSession, user: User, data: BrandProfileUpdate
) -> BrandProfileRead:
    profile = await db.get(BrandProfile, user.id)
    if profile is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Profile does not exist for this account."
        )

    updates = data.model_dump(exclude_unset=True)
    new_min = updates.get("budget_min_bdt", profile.budget_min_bdt)
    new_max = updates.get("budget_max_bdt", profile.budget_max_bdt)
    if new_max < new_min:
        raise ProblemDetailException(
            status_code=422,
            title="Validation Error",
            detail="budget_max_bdt must be greater than or equal to budget_min_bdt.",
        )

    for field, value in updates.items():
        setattr(profile, field, value)

    try:
        await db.flush()
    except IntegrityError as exc:
        raise ProblemDetailException(
            status_code=409, title="Conflict", detail="Could not save brand profile."
        ) from exc

    return _brand_read(user, profile)
