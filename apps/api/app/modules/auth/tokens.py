"""Redis-backed refresh-token rotation and reuse detection (A2).

Every login mints a *family* (claim `fam`): one Redis key holding the
single jti that is currently valid for that family. A refresh rotates
the family forward — the old jti stops being the one stored, a new one
takes its place. Presenting a jti that no longer matches what is stored
means that exact token already got rotated away once before: a replay,
almost always because it was stolen. The whole family is burned, not
just that token, so the attacker's entire stolen chain dies with it and
the legitimate user is forced back through `/auth/login`.

Render's Key Value is not persisted (§3.2) — if it is wiped, every
family key disappears, and `rotate_refresh_token` below treats that the
same as "logged out": force re-login. That is deliberate, not a bug.
"""

import uuid
from dataclasses import dataclass

import jwt
import redis.asyncio as redis

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, decode_token

_REFRESH_TTL_SECONDS = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
_REVOKED_USER_TTL_SECONDS = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60


def _family_key(family_id: str) -> str:
    return f"refresh:family:{family_id}"


def _user_families_key(user_id: str) -> str:
    return f"refresh:user:{user_id}"


def _revoked_user_key(user_id: str) -> str:
    return f"revoked_user:{user_id}"


class InvalidRefreshToken(Exception):
    """Malformed, expired, or no longer tracked — the caller always
    responds the same way: force re-login via `/auth/login`."""


class RefreshTokenReuseDetected(InvalidRefreshToken):
    """A jti was presented that has already been rotated away — the
    family has been revoked in full as a side effect of raising this."""


@dataclass(frozen=True, slots=True)
class TokenPair:
    access_token: str
    refresh_token: str
    family_id: str


async def issue_token_pair(redis_client: redis.Redis, *, user_id: str, role: str) -> TokenPair:
    family_id = str(uuid.uuid4())
    refresh_jti = str(uuid.uuid4())

    access_token = create_access_token(subject=user_id, role=role)
    refresh_token = create_refresh_token(
        subject=user_id, role=role, jti=refresh_jti, family_id=family_id
    )

    await redis_client.set(_family_key(family_id), refresh_jti, ex=_REFRESH_TTL_SECONDS)
    await redis_client.sadd(_user_families_key(user_id), family_id)
    await redis_client.expire(_user_families_key(user_id), _REFRESH_TTL_SECONDS)

    return TokenPair(access_token=access_token, refresh_token=refresh_token, family_id=family_id)


async def rotate_refresh_token(redis_client: redis.Redis, *, refresh_token: str) -> TokenPair:
    try:
        payload = decode_token(refresh_token)
    except jwt.PyJWTError as exc:
        raise InvalidRefreshToken("Token is malformed or expired.") from exc

    if payload.get("type") != "refresh":
        raise InvalidRefreshToken("Not a refresh token.")

    user_id = payload["sub"]
    role = payload["role"]
    presented_jti = payload["jti"]
    family_id = payload["fam"]

    current_jti = await redis_client.get(_family_key(family_id))
    if current_jti is None:
        raise InvalidRefreshToken("Token family is no longer tracked — log in again.")

    if current_jti != presented_jti:
        # Reuse: this exact token was already rotated away once. Burn the
        # whole family rather than just rejecting this one token.
        await redis_client.delete(_family_key(family_id))
        raise RefreshTokenReuseDetected(
            "This refresh token was already used — the session has been revoked."
        )

    new_jti = str(uuid.uuid4())
    access_token = create_access_token(subject=user_id, role=role)
    refresh_token_new = create_refresh_token(
        subject=user_id, role=role, jti=new_jti, family_id=family_id
    )
    await redis_client.set(_family_key(family_id), new_jti, ex=_REFRESH_TTL_SECONDS)

    return TokenPair(
        access_token=access_token, refresh_token=refresh_token_new, family_id=family_id
    )


async def revoke_family(redis_client: redis.Redis, *, family_id: str) -> None:
    """Used by `/auth/logout` — ends this one session only."""
    await redis_client.delete(_family_key(family_id))


async def revoke_all_user_sessions(redis_client: redis.Redis, *, user_id: str) -> None:
    """Used by admin suspend (A8) — ends every session for this user and
    sets the fast-path kill-switch `get_current_user` checks first."""
    family_ids = await redis_client.smembers(_user_families_key(user_id))
    if family_ids:
        await redis_client.delete(*(_family_key(str(f)) for f in family_ids))
    await redis_client.delete(_user_families_key(user_id))
    await redis_client.set(_revoked_user_key(user_id), "1", ex=_REVOKED_USER_TTL_SECONDS)


async def is_user_revoked(redis_client: redis.Redis, *, user_id: str) -> bool:
    return bool(await redis_client.exists(_revoked_user_key(user_id)))
