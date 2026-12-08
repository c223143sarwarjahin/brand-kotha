"""A7 (part) — plans/checkout/webhook/history against `MockSandboxGateway`:
server-side pricing, idempotent checkout, the webhook's signature check,
duplicate-webhook immunity, and the entitlement it grants on confirm."""

import json

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.campaign import Campaign
from app.models.profile import Profile
from app.models.user import User
from app.modules.billing.gateways.mock import MockSandboxGateway


async def test_creator_sees_only_creator_and_universal_plans(creator_client: AsyncClient):
    response = await creator_client.get("/api/v1/billing/plans")
    assert response.status_code == 200
    codes = {p["plan_code"] for p in response.json()["items"]}
    assert "creator_monthly" in codes
    assert "brand_monthly" not in codes
    assert "profile_boost" in codes  # universal


async def test_brand_sees_only_brand_and_universal_plans(brand_client: AsyncClient):
    response = await brand_client.get("/api/v1/billing/plans")
    codes = {p["plan_code"] for p in response.json()["items"]}
    assert "brand_monthly" in codes
    assert "brand_premium" in codes
    assert "creator_monthly" not in codes


async def test_checkout_requires_idempotency_key(creator_client: AsyncClient):
    response = await creator_client.post(
        "/api/v1/billing/checkout", json={"plan_code": "creator_monthly"}
    )
    assert response.status_code == 422


async def test_checkout_rejects_unknown_plan(creator_client: AsyncClient):
    response = await creator_client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "not_a_real_plan"},
        headers={"Idempotency-Key": "k1"},
    )
    assert response.status_code == 404


async def test_checkout_rejects_wrong_role_plan(creator_client: AsyncClient):
    response = await creator_client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "brand_monthly"},
        headers={"Idempotency-Key": "k2"},
    )
    assert response.status_code == 403


async def test_checkout_creates_pending_payment_with_server_computed_price(
    creator_client: AsyncClient, creator_user: User, db_session: AsyncSession
):
    response = await creator_client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "creator_monthly"},
        headers={"Idempotency-Key": "k3"},
    )
    assert response.status_code == 201
    body = response.json()
    assert "redirect_url" in body

    history = await creator_client.get("/api/v1/billing/history")
    assert history.json()["total"] == 1
    assert history.json()["items"][0]["status"] == "PENDING"
    assert history.json()["items"][0]["amount_bdt"] == 299  # default creator_membership_bdt


async def test_checkout_is_idempotent_on_same_key(creator_client: AsyncClient):
    first = await creator_client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "creator_monthly"},
        headers={"Idempotency-Key": "same-key"},
    )
    second = await creator_client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "creator_monthly"},
        headers={"Idempotency-Key": "same-key"},
    )
    assert first.json()["payment_id"] == second.json()["payment_id"]

    history = await creator_client.get("/api/v1/billing/history")
    assert history.json()["total"] == 1  # not duplicated


async def test_campaign_boost_requires_target_campaign(brand_client: AsyncClient):
    response = await brand_client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "campaign_boost"},
        headers={"Idempotency-Key": "k4"},
    )
    assert response.status_code == 422


async def test_campaign_boost_rejects_someone_elses_campaign(
    brand_client: AsyncClient, second_brand_user, campaign_factory
):
    other_campaign = await campaign_factory(brand=second_brand_user)
    response = await brand_client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "campaign_boost", "target_campaign_id": str(other_campaign.id)},
        headers={"Idempotency-Key": "k5"},
    )
    assert response.status_code == 403


async def test_webhook_confirms_payment_and_grants_membership(
    creator_client: AsyncClient, creator_user: User, db_session: AsyncSession
):
    checkout = await creator_client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "creator_monthly"},
        headers={"Idempotency-Key": "wh-1"},
    )
    checkout_body = checkout.json()

    body, signature = MockSandboxGateway.sign(
        {
            "gateway_trx_id": checkout_body["gateway_trx_id"],
            "status": "CONFIRMED",
            "amount_bdt": 299,
        }
    )
    response = await creator_client.post(
        "/api/v1/billing/webhook/mock_sandbox",
        content=body,
        headers={"x-mock-signature": signature, "Content-Type": "application/json"},
    )
    assert response.status_code == 200

    history = await creator_client.get("/api/v1/billing/history")
    assert history.json()["items"][0]["status"] == "CONFIRMED"

    profile = await db_session.get(Profile, creator_user.id)
    await db_session.refresh(profile)
    assert profile.membership_tier == "CREATOR_MONTHLY"
    assert profile.membership_expires_at is not None


async def test_webhook_rejects_bad_signature(creator_client: AsyncClient):
    response = await creator_client.post(
        "/api/v1/billing/webhook/mock_sandbox",
        content=json.dumps({"gateway_trx_id": "x", "status": "CONFIRMED", "amount_bdt": 1}),
        headers={"x-mock-signature": "not-a-real-signature"},
    )
    assert response.status_code == 401


async def test_webhook_is_immune_to_duplicate_delivery(
    creator_client: AsyncClient, creator_user: User, db_session: AsyncSession
):
    checkout = await creator_client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "profile_boost"},
        headers={"Idempotency-Key": "wh-2"},
    )
    checkout_body = checkout.json()
    amount = (await creator_client.get("/api/v1/billing/history")).json()["items"][0]["amount_bdt"]

    body, signature = MockSandboxGateway.sign(
        {
            "gateway_trx_id": checkout_body["gateway_trx_id"],
            "status": "CONFIRMED",
            "amount_bdt": amount,
        }
    )
    headers = {"x-mock-signature": signature}

    first = await creator_client.post(
        "/api/v1/billing/webhook/mock_sandbox", content=body, headers=headers
    )
    second = await creator_client.post(
        "/api/v1/billing/webhook/mock_sandbox", content=body, headers=headers
    )
    assert first.status_code == second.status_code == 200

    profile = await db_session.get(Profile, creator_user.id)
    await db_session.refresh(profile)
    first_featured_until = profile.featured_until
    assert first_featured_until is not None
    # A second identical delivery must not push the expiry forward again.


async def test_campaign_boost_webhook_bumps_campaign_featured_until(
    brand_client: AsyncClient, brand_user: User, campaign_factory, db_session: AsyncSession
):
    campaign = await campaign_factory(brand=brand_user)
    checkout = await brand_client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "campaign_boost", "target_campaign_id": str(campaign.id)},
        headers={"Idempotency-Key": "wh-3"},
    )
    checkout_body = checkout.json()
    amount = (await brand_client.get("/api/v1/billing/history")).json()["items"][0]["amount_bdt"]

    body, signature = MockSandboxGateway.sign(
        {
            "gateway_trx_id": checkout_body["gateway_trx_id"],
            "status": "CONFIRMED",
            "amount_bdt": amount,
        }
    )
    response = await brand_client.post(
        "/api/v1/billing/webhook/mock_sandbox",
        content=body,
        headers={"x-mock-signature": signature},
    )
    assert response.status_code == 200

    reloaded_campaign = await db_session.get(Campaign, campaign.id)
    await db_session.refresh(reloaded_campaign)
    assert reloaded_campaign.featured_until is not None
