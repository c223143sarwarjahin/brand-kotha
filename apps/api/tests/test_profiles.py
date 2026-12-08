"""A3 (part) — `GET/PUT /profiles/me`, role-dispatched between `Profile`
and `BrandProfile`, plus ownership/role isolation."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.brand_profile import BrandProfile
from app.models.profile import Profile
from app.models.user import User


async def test_get_my_profile_creator(creator_client: AsyncClient, creator_user: User):
    response = await creator_client.get("/api/v1/profiles/me")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(creator_user.id)
    assert body["email"] == creator_user.email
    assert body["role"] == "CREATOR"
    assert "handle" in body and "brand_name" not in body


async def test_get_my_profile_brand(brand_client: AsyncClient, brand_user: User):
    response = await brand_client.get("/api/v1/profiles/me")
    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "BRAND"
    assert "brand_name" in body and "handle" not in body


async def test_get_my_profile_requires_auth(client: AsyncClient):
    response = await client.get("/api/v1/profiles/me")
    assert response.status_code == 401


async def test_admin_cannot_access_profiles_me(admin_client: AsyncClient):
    response = await admin_client.get("/api/v1/profiles/me")
    assert response.status_code == 403


async def test_update_creator_profile_partial(
    creator_client: AsyncClient, creator_user: User, db_session: AsyncSession
):
    response = await creator_client.put(
        "/api/v1/profiles/me",
        json={"niche": "Beauty", "followers_count": 55000, "bio": "Hello world"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["niche"] == "Beauty"
    assert body["followers_count"] == 55000
    assert body["bio"] == "Hello world"

    profile = await db_session.get(Profile, creator_user.id)
    assert profile.niche == "Beauty"
    assert profile.followers_count == 55000


async def test_update_creator_profile_handle_must_be_unique(
    creator_client: AsyncClient,
    user_factory,
    profile_factory,
):
    other_user = await user_factory()
    await profile_factory(user=other_user, handle="@already-taken")

    response = await creator_client.put("/api/v1/profiles/me", json={"handle": "@already-taken"})
    assert response.status_code == 409


async def test_update_creator_profile_handle_can_be_changed_to_a_free_one(
    creator_client: AsyncClient,
):
    response = await creator_client.put("/api/v1/profiles/me", json={"handle": "@nadia-unique-1"})
    assert response.status_code == 200
    assert response.json()["handle"] == "@nadia-unique-1"


async def test_update_creator_profile_rejects_unknown_field(creator_client: AsyncClient):
    response = await creator_client.put("/api/v1/profiles/me", json={"avg_rating": 5.0})
    assert response.status_code == 422


async def test_update_brand_profile_partial(
    brand_client: AsyncClient, brand_user: User, db_session: AsyncSession
):
    response = await brand_client.put(
        "/api/v1/profiles/me",
        json={"brand_name": "Aarong Glow Botanicals", "industry": "Beauty"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["brand_name"] == "Aarong Glow Botanicals"
    assert body["industry"] == "Beauty"

    profile = await db_session.get(BrandProfile, brand_user.id)
    assert profile.brand_name == "Aarong Glow Botanicals"


async def test_update_brand_profile_rejects_max_below_min(brand_client: AsyncClient):
    response = await brand_client.put(
        "/api/v1/profiles/me", json={"budget_min_bdt": 20000, "budget_max_bdt": 5000}
    )
    assert response.status_code == 422


async def test_update_brand_profile_allows_raising_min_when_max_already_higher(
    brand_client: AsyncClient, brand_user: User, db_session: AsyncSession
):
    profile = await db_session.get(BrandProfile, brand_user.id)
    profile.budget_min_bdt = 1000
    profile.budget_max_bdt = 50000
    await db_session.flush()

    response = await brand_client.put("/api/v1/profiles/me", json={"budget_min_bdt": 10000})
    assert response.status_code == 200
    assert response.json()["budget_min_bdt"] == 10000


async def test_creator_cannot_update_brand_fields(creator_client: AsyncClient):
    response = await creator_client.put("/api/v1/profiles/me", json={"brand_name": "Hijack"})
    assert response.status_code == 422
