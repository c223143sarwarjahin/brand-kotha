"""FastAPI auth/authorization dependencies (A2).

`get_current_user` treats `users.status` in Postgres as authoritative —
the per-request `SELECT` to load the user already happens regardless,
so that check is never skipped. The Redis `revoked_user:{id}` key is a
genuine fast path on top of it: when present, it rejects before the DB
is even touched, which is what matters right after an admin suspends
someone and their next flood of requests shouldn't all cost a query.
Redis being unreachable fails *open* on that fast path only — Postgres
still gets checked either way, so nothing is actually bypassed.
"""

import uuid
from datetime import UTC, datetime

import jwt
import redis.asyncio as redis
import structlog
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ProblemDetailException
from app.core.redis import get_redis
from app.core.security import decode_token
from app.core.settings_cache import get_cached_platform_settings
from app.models.brand_profile import BrandProfile
from app.models.profile import Profile
from app.models.user import User, UserRole, UserStatus
from app.modules.auth.tokens import is_user_revoked

logger = structlog.get_logger(__name__)

_bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> ProblemDetailException:
    return ProblemDetailException(status_code=401, title="Unauthorized", detail=detail)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
) -> User:
    if credentials is None:
        raise _unauthorized("Missing bearer token.")

    try:
        payload = decode_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise _unauthorized("Token is invalid or expired.") from exc

    if payload.get("type") == "refresh":
        raise _unauthorized("A refresh token cannot be used to authenticate requests.")

    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise _unauthorized("Token subject is malformed.") from exc

    try:
        if await is_user_revoked(redis_client, user_id=str(user_id)):
            raise _unauthorized("This session has been revoked.")
    except redis.RedisError:
        logger.warning("redis_unavailable_on_revocation_check", user_id=str(user_id))

    user = await db.get(User, user_id)
    if user is None or user.status != UserStatus.ACTIVE:
        raise _unauthorized("Account is not active.")

    return user


def require_role(*roles: UserRole):
    async def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise ProblemDetailException(
                status_code=403,
                title="Forbidden",
                detail=f"This action requires one of: {', '.join(r.value for r in roles)}.",
            )
        return current_user

    return dependency


async def require_verified_email(current_user: User = Depends(get_current_user)) -> User:
    if current_user.email_verified_at is None:
        raise ProblemDetailException(
            status_code=403,
            title="Forbidden",
            detail="Verify your email address before pitching or publishing a campaign.",
        )
    return current_user


async def require_active_membership(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
) -> User:
    """A per-route guard, not middleware — `/billing/*` and `/auth/*`
    routes simply never add it, so they are exempt by construction
    rather than by a path-prefix special case."""
    platform_settings = await get_cached_platform_settings(db, redis_client)
    if not platform_settings.charge_enabled:
        return current_user

    model = Profile if current_user.role == UserRole.CREATOR else BrandProfile
    membership_expires_at = await db.scalar(
        select(model.membership_expires_at).where(model.id == current_user.id)
    )

    if membership_expires_at is None or membership_expires_at < datetime.now(UTC):
        raise ProblemDetailException(
            status_code=402,
            title="Payment Required",
            detail="An active membership is required.",
            extra={"code": "MEMBERSHIP_REQUIRED"},
        )
    return current_user
