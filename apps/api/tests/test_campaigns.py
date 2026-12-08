"""A4 — campaign CRUD, ownership isolation, and the SQL-ranked creator
feed (globally paginated and correctly ordered by match score)."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.campaign import Campaign, CampaignStatus
from app.models.profile import Profile
from app.models.user import User


def _campaign_payload(**overrides) -> dict:
    payload = {
        "title": "Winter Vitamin-C Serum Launch",
        "category": "Beauty",
        "platform": "INSTAGRAM",
        "budget_bdt": 10_000,
        "deliverables": ["1 Reel", "2 Stories"],
        "campaign_type": "PAID_PROMO",
    }
    payload.update(overrides)
    return payload


async def test_brand_can_create_campaign(brand_client: AsyncClient, brand_user: User):
    response = await brand_client.post("/api/v1/campaigns", json=_campaign_payload())
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["brand_id"] == str(brand_user.id)
    assert body["status"] == "OPEN"
    assert body["deliverables"] == ["1 Reel", "2 Stories"]


async def test_creator_cannot_create_campaign(creator_client: AsyncClient):
    response = await creator_client.post("/api/v1/campaigns", json=_campaign_payload())
    assert response.status_code == 403


async def test_brand_lists_only_own_campaigns(
    brand_client: AsyncClient,
    brand_user: User,
    second_brand_user: User,
    campaign_factory,
):
    await campaign_factory(brand=brand_user, title="Mine")
    await campaign_factory(brand=second_brand_user, title="Not mine")

    response = await brand_client.get("/api/v1/campaigns")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["title"] == "Mine"


async def test_brand_cannot_read_another_brands_campaign(
    brand_client: AsyncClient, second_brand_user: User, campaign_factory
):
    other_campaign = await campaign_factory(brand=second_brand_user)
    response = await brand_client.get(f"/api/v1/campaigns/{other_campaign.id}")
    assert response.status_code == 403


async def test_brand_cannot_update_another_brands_campaign(
    brand_client: AsyncClient, second_brand_user: User, campaign_factory
):
    other_campaign = await campaign_factory(brand=second_brand_user)
    response = await brand_client.put(
        f"/api/v1/campaigns/{other_campaign.id}", json={"title": "Hijacked"}
    )
    assert response.status_code == 403


async def test_brand_updates_own_campaign_partially(
    brand_client: AsyncClient, brand_user: User, campaign_factory, db_session: AsyncSession
):
    campaign = await campaign_factory(brand=brand_user, title="Original")
    response = await brand_client.put(
        f"/api/v1/campaigns/{campaign.id}", json={"title": "Updated Title"}
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Updated Title"

    reloaded = await db_session.get(Campaign, campaign.id)
    assert reloaded.title == "Updated Title"
    assert reloaded.category == campaign.category  # untouched field stays as-is


async def test_creator_sees_open_campaigns_ranked_by_match_score(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    db_session: AsyncSession,
):
    profile = await db_session.get(Profile, creator_user.id)
    profile.niche = "Beauty"
    profile.rate_or_budget_bdt = 10_000
    from app.models.profile import PlatformEnum

    profile.platform = PlatformEnum.INSTAGRAM
    await db_session.flush()

    perfect = await campaign_factory(
        brand=brand_user, title="Perfect Match", category="Beauty", budget_bdt=10_000
    )
    await campaign_factory(
        brand=brand_user, title="Niche Mismatch", category="Tech", budget_bdt=10_000
    )

    response = await creator_client.get("/api/v1/campaigns")
    assert response.status_code == 200
    body = response.json()
    assert body["items"][0]["title"] == "Perfect Match"
    assert body["items"][0]["match_score"] == 100
    assert body["items"][0]["match_breakdown"]["niche_match"] is True
    assert body["items"][1]["match_score"] < 100
    _ = perfect  # keep reference for readability


async def test_creator_feed_includes_brand_name(
    creator_client: AsyncClient, brand_user: User, campaign_factory, db_session: AsyncSession
):
    from app.models.brand_profile import BrandProfile

    brand_profile = await db_session.get(BrandProfile, brand_user.id)
    brand_profile.brand_name = "Aarong Glow Botanicals"
    await db_session.flush()

    await campaign_factory(brand=brand_user)
    response = await creator_client.get("/api/v1/campaigns")
    assert response.json()["items"][0]["brand_name"] == "Aarong Glow Botanicals"


async def test_creator_feed_excludes_non_open_campaigns(
    creator_client: AsyncClient, brand_user: User, campaign_factory
):
    await campaign_factory(brand=brand_user, status=CampaignStatus.CLOSED)
    response = await creator_client.get("/api/v1/campaigns")
    assert response.json()["total"] == 0


async def test_creator_campaign_detail_includes_my_application_state(
    creator_client: AsyncClient, creator_user: User, brand_user: User, campaign_factory
):
    campaign = await campaign_factory(brand=brand_user)
    response = await creator_client.get(f"/api/v1/campaigns/{campaign.id}")
    assert response.status_code == 200
    body = response.json()
    assert body["my_application_id"] is None
    assert body["match_score"] is not None
    assert body["brand_name"] is not None


async def test_get_nonexistent_campaign_is_404(creator_client: AsyncClient):
    import uuid

    response = await creator_client.get(f"/api/v1/campaigns/{uuid.uuid4()}")
    assert response.status_code == 404


async def test_creator_feed_search_filters_by_title(
    creator_client: AsyncClient, brand_user: User, campaign_factory
):
    await campaign_factory(brand=brand_user, title="Winter Vitamin-C Serum")
    await campaign_factory(brand=brand_user, title="Summer Lip Oil")

    response = await creator_client.get("/api/v1/campaigns", params={"search": "Vitamin"})
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["title"] == "Winter Vitamin-C Serum"


async def test_creator_feed_niche_filter(
    creator_client: AsyncClient, brand_user: User, campaign_factory
):
    await campaign_factory(brand=brand_user, category="Beauty")
    await campaign_factory(brand=brand_user, category="Food")

    response = await creator_client.get("/api/v1/campaigns", params={"niche": "Food"})
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["category"] == "Food"


async def test_creator_feed_sort_budget_desc(
    creator_client: AsyncClient, brand_user: User, campaign_factory
):
    await campaign_factory(brand=brand_user, title="Cheap", budget_bdt=5000)
    await campaign_factory(brand=brand_user, title="Expensive", budget_bdt=50000)

    response = await creator_client.get("/api/v1/campaigns", params={"sort": "budget_desc"})
    body = response.json()
    assert body["items"][0]["title"] == "Expensive"


async def test_public_featured_campaigns_require_no_auth(
    client: AsyncClient, brand_user: User, campaign_factory
):
    await campaign_factory(brand=brand_user, title="Open One", status=CampaignStatus.OPEN)
    await campaign_factory(brand=brand_user, title="Paused One", status=CampaignStatus.PAUSED)

    response = await client.get("/api/v1/campaigns/public/featured")

    assert response.status_code == 200
    body = response.json()
    titles = [item["title"] for item in body["items"]]
    assert "Open One" in titles
    assert "Paused One" not in titles
    assert "brand_id" not in body["items"][0]
    assert body["total_open"] == 1


async def test_public_featured_campaigns_respects_limit(
    client: AsyncClient, brand_user: User, campaign_factory
):
    for i in range(5):
        await campaign_factory(brand=brand_user, title=f"Campaign {i}")

    response = await client.get("/api/v1/campaigns/public/featured", params={"limit": 2})

    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 2
    assert body["total_open"] == 5
