import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import settings

# ADR 008: Argon2id parameters are config so trial (OWASP-minimum) and
# production (hardware-permitting) can differ without touching this module.
# The cost factor is encoded into the hash itself, so raising
# ARGON2_MEMORY_COST/TIME_COST/PARALLELISM later rehashes transparently
# on the user's next login rather than invalidating existing passwords.
password_hasher = PasswordHash(
    (
        Argon2Hasher(
            memory_cost=settings.ARGON2_MEMORY_COST,
            time_cost=settings.ARGON2_TIME_COST,
            parallelism=settings.ARGON2_PARALLELISM,
        ),
    )
)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hasher.verify(plain_password, hashed_password)


def verify_and_rehash_if_needed(
    plain_password: str, hashed_password: str
) -> tuple[bool, str | None]:
    """Returns (is_valid, new_hash). The caller (auth login) should persist
    new_hash on the user row when it is not None — this is how ADR 008's
    cost-factor changes propagate transparently on the user's next login,
    without invalidating any existing password."""
    return password_hasher.verify_and_update(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return password_hasher.hash(password)


def create_access_token(
    subject: str | Any,
    role: str,
    jti: str | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))

    to_encode = {
        "sub": str(subject),
        "role": role,
        "jti": jti or str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(
    subject: str | Any,
    role: str,
    jti: str | None = None,
    family_id: str | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """`family_id` (claim `fam`) is the unit auth/tokens.py rotates and
    revokes as a whole on reuse detection — every refresh token minted
    from the same login shares one, so stealing and replaying an old
    token burns the entire chain, not just itself."""
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS))
    to_encode = {
        "sub": str(subject),
        "role": role,
        "type": "refresh",
        "jti": jti or str(uuid.uuid4()),
        "fam": family_id or str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_single_purpose_token(
    subject: str | Any, *, purpose: str, expires_delta: timedelta
) -> str:
    """For email verification and password reset: a short-lived, one-off
    JWT whose `type` claim names exactly what it's allowed to be used
    for, so a reset-password token can't also verify an email and vice
    versa."""
    now = datetime.now(UTC)
    expire = now + expires_delta
    to_encode = {
        "sub": str(subject),
        "type": purpose,
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
