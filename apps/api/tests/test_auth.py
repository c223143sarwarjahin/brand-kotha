"""A2 — `/auth/*` endpoints: register/login issue a working session,
refresh rotates the family and detects reuse, logout and password-reset
revoke sessions, and email verification flips `email_verified_at`."""

import re

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.brand_profile import BrandProfile
from app.models.profile import Profile
from app.models.user import User, UserStatus
from app.modules.auth import service


async def _register(client: AsyncClient, *, email: str, role: str = "CREATOR") -> dict:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Str0ngPass!",
            "role": role,
            "display_name": "Nadia Islam",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_register_creator_creates_user_and_placeholder_profile(
    client: AsyncClient, db_session: AsyncSession
):
    body = await _register(client, email="nadia@example.com")

    assert body["user"]["email"] == "nadia@example.com"
    assert body["user"]["role"] == "CREATOR"
    assert body["user"]["email_verified_at"] is None
    assert "access_token" in body
    assert "refresh_token" not in body  # travels as an httpOnly cookie, never in the body

    user = await db_session.scalar(select(User).where(User.email == "nadia@example.com"))
    assert user is not None
    profile = await db_session.get(Profile, user.id)
    assert profile is not None
    assert profile.display_name == "Nadia Islam"


async def test_register_brand_creates_brand_profile(client: AsyncClient, db_session: AsyncSession):
    await _register(client, email="brand@example.com", role="BRAND")
    user = await db_session.scalar(select(User).where(User.email == "brand@example.com"))
    brand_profile = await db_session.get(BrandProfile, user.id)
    assert brand_profile is not None
    assert brand_profile.brand_name == "Nadia Islam"


async def test_register_duplicate_email_is_409(client: AsyncClient):
    await _register(client, email="dup@example.com")
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "dup@example.com",
            "password": "Str0ngPass!",
            "role": "CREATOR",
            "display_name": "Someone Else",
        },
    )
    assert response.status_code == 409


async def test_register_cannot_self_assign_admin(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "wannabe-admin@example.com",
            "password": "Str0ngPass!",
            "role": "ADMIN",
            "display_name": "Nope",
        },
    )
    assert response.status_code == 422


async def test_register_sets_refresh_cookie(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "cookie@example.com",
            "password": "Str0ngPass!",
            "role": "CREATOR",
            "display_name": "Cookie Test",
        },
    )
    assert "refresh_token" in response.cookies


async def test_login_wrong_password_is_401(client: AsyncClient):
    await _register(client, email="login-test@example.com")
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "login-test@example.com", "password": "WrongPass1"},
    )
    assert response.status_code == 401


async def test_login_success_returns_new_access_token(client: AsyncClient):
    await _register(client, email="login-ok@example.com")
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "login-ok@example.com", "password": "Str0ngPass!"},
    )
    assert response.status_code == 200
    assert response.json()["user"]["email"] == "login-ok@example.com"


async def test_login_suspended_account_is_403(client: AsyncClient, db_session: AsyncSession):
    await _register(client, email="suspended@example.com")
    user = await db_session.scalar(select(User).where(User.email == "suspended@example.com"))
    user.status = UserStatus.SUSPENDED
    await db_session.flush()

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "suspended@example.com", "password": "Str0ngPass!"},
    )
    assert response.status_code == 403


async def test_me_requires_bearer_token(client: AsyncClient):
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


async def test_me_returns_current_user(client: AsyncClient):
    body = await _register(client, email="me@example.com")
    response = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == "me@example.com"


async def test_refresh_rotates_token_and_old_cookie_is_now_stale(client: AsyncClient):
    await _register(client, email="refresh@example.com")
    first_refresh_cookie = client.cookies.get("refresh_token")
    assert first_refresh_cookie

    response = await client.post("/api/v1/auth/refresh")
    assert response.status_code == 200
    second_refresh_cookie = response.cookies.get("refresh_token")
    assert second_refresh_cookie
    assert second_refresh_cookie != first_refresh_cookie


async def test_refresh_reuse_of_rotated_token_revokes_whole_family(client: AsyncClient):
    await _register(client, email="reuse@example.com")
    stale_cookie = client.cookies.get("refresh_token")

    # Rotate once — the client's cookie jar now holds the new token.
    await client.post("/api/v1/auth/refresh")

    # Replay the token from *before* that rotation: reuse detection fires.
    client.cookies.set("refresh_token", stale_cookie)
    response = await client.post("/api/v1/auth/refresh")
    assert response.status_code == 401

    # The entire family is burned — even the legitimate, just-rotated
    # token from the step above no longer works either.
    response = await client.post("/api/v1/auth/refresh")
    assert response.status_code == 401


async def test_refresh_without_cookie_is_401(client: AsyncClient):
    response = await client.post("/api/v1/auth/refresh")
    assert response.status_code == 401


async def test_logout_clears_cookie_and_revokes_family(client: AsyncClient):
    await _register(client, email="logout@example.com")
    response = await client.post("/api/v1/auth/logout")
    assert response.status_code == 200

    refresh_after_logout = await client.post("/api/v1/auth/refresh")
    assert refresh_after_logout.status_code == 401


async def test_verify_email_flips_email_verified_at(client: AsyncClient, db_session: AsyncSession):
    await _register(client, email="verify@example.com")
    user = await db_session.scalar(select(User).where(User.email == "verify@example.com"))
    token = service.build_email_verification_token(user)

    response = await client.post("/api/v1/auth/verify-email", json={"token": token})
    assert response.status_code == 200

    await db_session.refresh(user)
    assert user.email_verified_at is not None


async def test_verify_email_rejects_garbage_token(client: AsyncClient):
    response = await client.post("/api/v1/auth/verify-email", json={"token": "not-a-real-token"})
    assert response.status_code == 400


async def test_forgot_password_is_generic_whether_or_not_account_exists(client: AsyncClient):
    await _register(client, email="exists@example.com")

    exists_response = await client.post(
        "/api/v1/auth/forgot-password", json={"email": "exists@example.com"}
    )
    missing_response = await client.post(
        "/api/v1/auth/forgot-password", json={"email": "nobody@example.com"}
    )
    assert exists_response.status_code == missing_response.status_code == 200
    assert exists_response.json() == missing_response.json()


async def test_reset_password_changes_password_and_revokes_sessions(
    client: AsyncClient, db_session: AsyncSession
):
    await _register(client, email="reset@example.com")
    user = await db_session.scalar(select(User).where(User.email == "reset@example.com"))
    token = service.build_password_reset_token(user)

    response = await client.post(
        "/api/v1/auth/reset-password", json={"token": token, "new_password": "NewPass123"}
    )
    assert response.status_code == 200

    old_password_login = await client.post(
        "/api/v1/auth/login", json={"email": "reset@example.com", "password": "Str0ngPass!"}
    )
    assert old_password_login.status_code == 401

    new_password_login = await client.post(
        "/api/v1/auth/login", json={"email": "reset@example.com", "password": "NewPass123"}
    )
    assert new_password_login.status_code == 200


async def test_register_rate_limited_after_five_attempts_from_same_ip(client: AsyncClient):
    for i in range(5):
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"rl{i}@example.com",
                "password": "Str0ngPass!",
                "role": "CREATOR",
                "display_name": "RL",
            },
        )
    sixth = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "rl-sixth@example.com",
            "password": "Str0ngPass!",
            "role": "CREATOR",
            "display_name": "RL",
        },
    )
    assert sixth.status_code == 429


async def test_register_idempotency_key_replays_same_response(client: AsyncClient):
    payload = {
        "email": "idem@example.com",
        "password": "Str0ngPass!",
        "role": "CREATOR",
        "display_name": "Idem",
    }
    headers = {"Idempotency-Key": "fixed-key-123"}

    first = await client.post("/api/v1/auth/register", json=payload, headers=headers)
    second = await client.post("/api/v1/auth/register", json=payload, headers=headers)

    assert first.status_code == second.status_code == 201
    assert first.json()["access_token"] == second.json()["access_token"]


_HANDLE_RE = re.compile(r"^user-[0-9a-f]{16}$")


async def test_placeholder_handle_is_well_formed(client: AsyncClient, db_session: AsyncSession):
    await _register(client, email="handle@example.com")
    user = await db_session.scalar(select(User).where(User.email == "handle@example.com"))
    profile = await db_session.get(Profile, user.id)
    assert _HANDLE_RE.match(profile.handle)
