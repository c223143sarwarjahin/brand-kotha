"""Auth business logic (A2) — kept free of FastAPI/HTTP concerns (cookies,
background tasks, rate limiting) so it's unit-testable on its own; those
concerns are wired by `app/modules/auth/router.py` around these functions.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ProblemDetailException
from app.core.security import (
    create_single_purpose_token,
    decode_token,
    get_password_hash,
    verify_and_rehash_if_needed,
)
from app.models.brand_profile import BrandProfile
from app.models.profile import PlatformEnum, Profile
from app.models.user import User, UserRole, UserStatus

EMAIL_VERIFY_PURPOSE = "email_verify"
# A token-purpose label, not a credential.
PASSWORD_RESET_PURPOSE = "password_reset"  # nosec B105


class InvalidSinglePurposeToken(Exception):
    """Malformed, expired, or the wrong `purpose` claim — the caller
    always responds the same generic way regardless of which it was."""


def _invalid_credentials() -> ProblemDetailException:
    return ProblemDetailException(
        status_code=401, title="Unauthorized", detail="Incorrect email or password."
    )


def _placeholder_handle() -> str:
    # Onboarding (B1) immediately overwrites this via `PUT /profiles/me` —
    # registration only needs a value that satisfies the NOT NULL/unique
    # constraint before the creator has chosen a real handle.
    return f"user-{uuid.uuid4().hex[:16]}"


async def register_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    role: UserRole,
    display_name: str,
) -> User:
    existing = await db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail="An account with this email already exists.",
        )

    user = User(
        email=email,
        password_hash=get_password_hash(password),
        role=role,
        status=UserStatus.ACTIVE,
        email_verified_at=None,
    )
    db.add(user)
    await db.flush()  # assigns user.id for the profile FK below

    if role == UserRole.CREATOR:
        db.add(
            Profile(
                id=user.id,
                display_name=display_name,
                handle=_placeholder_handle(),
                niche="General",
                platform=PlatformEnum.INSTAGRAM,
            )
        )
    else:
        db.add(
            BrandProfile(
                id=user.id,
                brand_name=display_name,
                industry="General",
            )
        )
    await db.flush()
    return user


async def authenticate_user(db: AsyncSession, *, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        raise _invalid_credentials()

    is_valid, new_hash = verify_and_rehash_if_needed(password, user.password_hash)
    if not is_valid:
        raise _invalid_credentials()

    if new_hash is not None:
        # ADR 008: a cost-factor change propagates transparently on the
        # user's next successful login — never a bulk migration.
        user.password_hash = new_hash

    if user.status != UserStatus.ACTIVE:
        raise ProblemDetailException(
            status_code=403, title="Forbidden", detail="This account has been suspended."
        )

    return user


def build_email_verification_token(user: User) -> str:
    return create_single_purpose_token(
        user.id,
        purpose=EMAIL_VERIFY_PURPOSE,
        expires_delta=timedelta(hours=settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS),
    )


def build_password_reset_token(user: User) -> str:
    return create_single_purpose_token(
        user.id,
        purpose=PASSWORD_RESET_PURPOSE,
        expires_delta=timedelta(hours=settings.PASSWORD_RESET_TOKEN_EXPIRE_HOURS),
    )


def _decode_single_purpose(token: str, *, purpose: str) -> uuid.UUID:
    try:
        payload = decode_token(token)
    except jwt.PyJWTError as exc:
        raise InvalidSinglePurposeToken("Token is malformed or expired.") from exc

    if payload.get("type") != purpose:
        raise InvalidSinglePurposeToken("Token is not valid for this operation.")

    try:
        return uuid.UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise InvalidSinglePurposeToken("Token subject is malformed.") from exc


async def verify_email(db: AsyncSession, *, token: str) -> User:
    user_id = _decode_single_purpose(token, purpose=EMAIL_VERIFY_PURPOSE)
    user = await db.get(User, user_id)
    if user is None:
        raise InvalidSinglePurposeToken("Account no longer exists.")

    if user.email_verified_at is None:
        user.email_verified_at = datetime.now(UTC)
        await db.flush()
    return user


async def reset_password(db: AsyncSession, *, token: str, new_password: str) -> User:
    user_id = _decode_single_purpose(token, purpose=PASSWORD_RESET_PURPOSE)
    user = await db.get(User, user_id)
    if user is None:
        raise InvalidSinglePurposeToken("Account no longer exists.")

    user.password_hash = get_password_hash(new_password)
    await db.flush()
    return user


@dataclass(frozen=True, slots=True)
class EmailMessage:
    to: str
    subject: str
    html_body: str
    text_body: str


def verification_email(*, to: str, token: str) -> EmailMessage:
    link = f"{settings.FRONTEND_URL}/verify-email?token={token}"
    return EmailMessage(
        to=to,
        subject="Verify your BrandKotha email",
        html_body=f'<p>Confirm your email: <a href="{link}">{link}</a></p>',
        text_body=f"Confirm your email: {link}",
    )


def password_reset_email(*, to: str, token: str) -> EmailMessage:
    link = f"{settings.FRONTEND_URL}/reset-password?token={token}"
    return EmailMessage(
        to=to,
        subject="Reset your BrandKotha password",
        html_body=f'<p>Reset your password: <a href="{link}">{link}</a></p>',
        text_body=f"Reset your password: {link}",
    )
