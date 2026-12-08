"""`GET/PUT /profiles/me` (A3) — role-dispatched between the creator-shaped
`Profile` and `BrandProfile` (ADR 007). A single endpoint pair rather than
two role-specific routes, since the frontend always knows its own role
and should never have to pick which path to call.
"""

from typing import Any

from fastapi import APIRouter, Body, Depends
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.database import get_db
from app.core.exceptions import ProblemDetailException
from app.models.user import User, UserRole
from app.modules.profiles import service
from app.modules.profiles.schemas import (
    BrandProfileRead,
    BrandProfileUpdate,
    CreatorProfileRead,
    CreatorProfileUpdate,
)

router = APIRouter(prefix="/profiles", tags=["Profiles"])

_require_profile_owner = require_role(UserRole.CREATOR, UserRole.BRAND)


@router.get("/me", response_model=CreatorProfileRead | BrandProfileRead)
async def get_my_profile(
    current_user: User = Depends(_require_profile_owner),
    db: AsyncSession = Depends(get_db),
) -> CreatorProfileRead | BrandProfileRead:
    return await service.get_my_profile(db, current_user)


def _validate_or_422[SchemaT: BaseModel](
    schema: type[SchemaT], payload: dict[str, object]
) -> SchemaT:
    try:
        return schema.model_validate(payload)
    except ValidationError as exc:
        raise ProblemDetailException(
            status_code=422,
            title="Validation Error",
            detail="One or more fields failed validation.",
            extra={"errors": jsonable_encoder(exc.errors())},
        ) from exc


@router.put("/me", response_model=CreatorProfileRead | BrandProfileRead)
async def update_my_profile(
    # A plain `dict` body, not `CreatorProfileUpdate | BrandProfileUpdate` —
    # that union would validate `{"bio": "..."}` (a field both schemas
    # share) against whichever member pydantic's "smart" union mode picks
    # first, not against the caller's actual role, routing a brand's update
    # through the creator path. Role-dispatch happens explicitly below
    # instead; this still gives the generated TS client a real (if generic)
    # requestBody, rather than none at all.
    body: dict[str, Any] = Body(default_factory=dict),
    current_user: User = Depends(_require_profile_owner),
    db: AsyncSession = Depends(get_db),
) -> CreatorProfileRead | BrandProfileRead:
    result: CreatorProfileRead | BrandProfileRead

    if current_user.role == UserRole.CREATOR:
        creator_data = _validate_or_422(CreatorProfileUpdate, body)
        result = await service.update_creator_profile(db, current_user, creator_data)
    else:
        brand_data = _validate_or_422(BrandProfileUpdate, body)
        result = await service.update_brand_profile(db, current_user, brand_data)

    await db.commit()
    return result
