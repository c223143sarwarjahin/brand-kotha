"""`/auth/*` endpoints (A2) — HTTP concerns (refresh-token cookie,
background email delivery, rate limiting, idempotency) wrapped around the
pure functions in `app/modules/auth/service.py` and the Redis-backed
rotation logic in `app/modules/auth/tokens.py`.

The refresh token travels as an httpOnly cookie, never in a JSON body —
the access token is the only thing the frontend ever holds in JS-readable
state, which is what B0's "silent refresh interceptor" refreshes against
on a 401 by re-POSTing to `/auth/refresh` with `credentials: "include"`.
"""

import uuid

import redis.asyncio as redis
import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import ProblemDetailException
from app.core.idempotency import get_idempotency_context
from app.core.rate_limit import rate_limit
from app.core.redis import get_redis
from app.core.security import decode_token
from app.models.user import User
from app.modules.auth import service
from app.modules.auth.schemas import (
    AccessTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UserRead,
    VerifyEmailRequest,
)
from app.modules.auth.tokens import (
    InvalidRefreshToken,
    RefreshTokenReuseDetected,
    issue_token_pair,
    revoke_all_user_sessions,
    revoke_family,
    rotate_refresh_token,
)
from app.modules.email.provider import get_email_provider

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["Auth"])

_REFRESH_COOKIE_NAME = "refresh_token"
_REFRESH_COOKIE_MAX_AGE = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=_REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=_REFRESH_COOKIE_MAX_AGE,
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="lax",
        path="/",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=_REFRESH_COOKIE_NAME, path="/")


async def _send_email_background(*, to: str, subject: str, html_body: str, text_body: str) -> None:
    try:
        await get_email_provider().send(
            to=to, subject=subject, html_body=html_body, text_body=text_body
        )
    except Exception:  # noqa: BLE001 — best-effort background delivery, never 500s the request
        logger.warning("auth.email_send_failed", to=to, subject=subject)


@router.post("/register", response_model=AccessTokenResponse, status_code=201)
async def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
    _rate_limited: None = Depends(rate_limit(limit=5, window_seconds=60, scope="register")),
) -> AccessTokenResponse:
    client_ip = request.client.host if request.client else "unknown"
    idempotency = await get_idempotency_context(request, redis_client, identity=client_ip)

    user = await service.register_user(
        db,
        email=body.email,
        password=body.password,
        role=body.role,
        display_name=body.display_name,
    )
    await db.commit()

    token_pair = await issue_token_pair(redis_client, user_id=str(user.id), role=user.role.value)
    _set_refresh_cookie(response, token_pair.refresh_token)

    verification_token = service.build_email_verification_token(user)
    email = service.verification_email(to=user.email, token=verification_token)
    background_tasks.add_task(
        _send_email_background,
        to=email.to,
        subject=email.subject,
        html_body=email.html_body,
        text_body=email.text_body,
    )

    payload = AccessTokenResponse(
        access_token=token_pair.access_token, user=UserRead.model_validate(user)
    )
    if idempotency is not None:
        await idempotency.store(payload.model_dump(mode="json"), 201)
    return payload


@router.post("/login", response_model=AccessTokenResponse)
async def login(
    body: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
    _rate_limited: None = Depends(rate_limit(limit=10, window_seconds=60, scope="login")),
) -> AccessTokenResponse:
    user = await service.authenticate_user(db, email=body.email, password=body.password)
    await db.commit()

    token_pair = await issue_token_pair(redis_client, user_id=str(user.id), role=user.role.value)
    _set_refresh_cookie(response, token_pair.refresh_token)

    return AccessTokenResponse(
        access_token=token_pair.access_token, user=UserRead.model_validate(user)
    )


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
) -> AccessTokenResponse:
    presented = request.cookies.get(_REFRESH_COOKIE_NAME)
    if not presented:
        raise ProblemDetailException(
            status_code=401, title="Unauthorized", detail="No refresh token presented."
        )

    try:
        token_pair = await rotate_refresh_token(redis_client, refresh_token=presented)
    except (InvalidRefreshToken, RefreshTokenReuseDetected) as exc:
        _clear_refresh_cookie(response)
        raise ProblemDetailException(
            status_code=401, title="Unauthorized", detail=str(exc)
        ) from exc

    _set_refresh_cookie(response, token_pair.refresh_token)

    user_id = uuid.UUID(decode_token(token_pair.access_token)["sub"])
    user = await db.get(User, user_id)
    if user is None:
        _clear_refresh_cookie(response)
        raise ProblemDetailException(
            status_code=401, title="Unauthorized", detail="Account no longer exists."
        )

    return AccessTokenResponse(
        access_token=token_pair.access_token, user=UserRead.model_validate(user)
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    request: Request,
    response: Response,
    redis_client: redis.Redis = Depends(get_redis),
) -> MessageResponse:
    presented = request.cookies.get(_REFRESH_COOKIE_NAME)
    if presented:
        try:
            payload = decode_token(presented)
            family_id = payload.get("fam")
            if family_id:
                await revoke_family(redis_client, family_id=family_id)
        except Exception:  # noqa: BLE001 — logout always succeeds from the client's perspective
            logger.warning("auth.logout_decode_failed")

    _clear_refresh_cookie(response)
    return MessageResponse(message="Logged out.")


@router.get("/me", response_model=UserRead)
async def me(current_user: User = Depends(get_current_user)) -> UserRead:
    return UserRead.model_validate(current_user)


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(
    body: VerifyEmailRequest, db: AsyncSession = Depends(get_db)
) -> MessageResponse:
    try:
        await service.verify_email(db, token=body.token)
    except service.InvalidSinglePurposeToken as exc:
        raise ProblemDetailException(status_code=400, title="Bad Request", detail=str(exc)) from exc
    await db.commit()
    return MessageResponse(message="Email verified.")


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    body: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    _rate_limited: None = Depends(rate_limit(limit=5, window_seconds=300, scope="forgot_password")),
) -> MessageResponse:
    # Always the same response regardless of whether the email exists —
    # anything else would let an attacker enumerate registered accounts.
    user = await db.scalar(select(User).where(User.email == body.email))
    if user is not None:
        token = service.build_password_reset_token(user)
        email = service.password_reset_email(to=user.email, token=token)
        background_tasks.add_task(
            _send_email_background,
            to=email.to,
            subject=email.subject,
            html_body=email.html_body,
            text_body=email.text_body,
        )

    return MessageResponse(
        message="If an account exists for this email, a reset link has been sent."
    )


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    body: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
) -> MessageResponse:
    try:
        user = await service.reset_password(db, token=body.token, new_password=body.new_password)
    except service.InvalidSinglePurposeToken as exc:
        raise ProblemDetailException(status_code=400, title="Bad Request", detail=str(exc)) from exc
    await db.commit()

    # A reset is a credible signal of compromise or recovery — force every
    # existing session (on every device) back through /auth/login.
    await revoke_all_user_sessions(redis_client, user_id=str(user.id))

    return MessageResponse(message="Password has been reset.")
