"""A8 (part) — overview, settings with cache invalidation, the payments
ledger's manual approve/reject path, and user verify/suspend with a
token purge, every mutation audited."""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.brand_profile import BrandProfile
from app.models.payment import Payment, PaymentKind, PaymentStatus
from app.models.profile import Profile
from app.models.settings import AuditLog
from app.models.user import User, UserStatus


async def test_non_admin_cannot_access_overview(creator_client: AsyncClient):
    response = await creator_client.get("/api/v1/admin/overview")
    assert response.status_code == 403


async def test_overview_counts(
    admin_client: AsyncClient, brand_user: User, creator_user: User, campaign_factory
):
    await campaign_factory(brand=brand_user)
    response = await admin_client.get("/api/v1/admin/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["total_users"] >= 2
    assert body["total_campaigns"] >= 1
    assert body["open_campaigns"] >= 1


async def test_get_settings(admin_client: AsyncClient):
    response = await admin_client.get("/api/v1/admin/settings")
    assert response.status_code == 200
    assert response.json()["charge_enabled"] is False


async def test_update_settings_invalidates_cache_and_audits(
    admin_client: AsyncClient, admin_user: User, db_session: AsyncSession
):
    response = await admin_client.patch(
        "/api/v1/admin/settings", json={"charge_enabled": True, "creator_membership_bdt": 350}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["charge_enabled"] is True
    assert body["creator_membership_bdt"] == 350

    audit_rows = (
        await db_session.scalars(select(AuditLog).where(AuditLog.action == "admin.settings.update"))
    ).all()
    assert len(audit_rows) == 1
    assert audit_rows[0].actor_id == admin_user.id


async def test_non_admin_cannot_update_settings(brand_client: AsyncClient):
    response = await brand_client.patch("/api/v1/admin/settings", json={"charge_enabled": True})
    assert response.status_code == 403


async def test_list_and_approve_payment_grants_entitlement(
    admin_client: AsyncClient,
    admin_user: User,
    creator_user: User,
    db_session: AsyncSession,
):
    payment = Payment(
        user_id=creator_user.id,
        kind=PaymentKind.MEMBERSHIP,
        amount_bdt=299,
        gateway_provider="manual_bank_transfer",
        idempotency_key="manual-1",
        plan_code="creator_monthly",
        status=PaymentStatus.PENDING,
    )
    db_session.add(payment)
    await db_session.flush()

    listing = await admin_client.get("/api/v1/admin/payments?status=PENDING")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    response = await admin_client.post(f"/api/v1/admin/payments/{payment.id}/approve")
    assert response.status_code == 200
    assert response.json()["status"] == "CONFIRMED"

    profile = await db_session.get(Profile, creator_user.id)
    await db_session.refresh(profile)
    assert profile.membership_tier == "CREATOR_MONTHLY"

    audit_rows = (
        await db_session.scalars(select(AuditLog).where(AuditLog.action == "admin.payment.approve"))
    ).all()
    assert len(audit_rows) == 1


async def test_reject_payment(
    admin_client: AsyncClient, creator_user: User, db_session: AsyncSession
):
    payment = Payment(
        user_id=creator_user.id,
        kind=PaymentKind.MEMBERSHIP,
        amount_bdt=299,
        gateway_provider="manual_bank_transfer",
        idempotency_key="manual-2",
        plan_code="creator_monthly",
        status=PaymentStatus.PENDING,
    )
    db_session.add(payment)
    await db_session.flush()

    response = await admin_client.post(f"/api/v1/admin/payments/{payment.id}/reject")
    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"


async def test_cannot_approve_already_decided_payment(
    admin_client: AsyncClient, creator_user: User, db_session: AsyncSession
):
    payment = Payment(
        user_id=creator_user.id,
        kind=PaymentKind.MEMBERSHIP,
        amount_bdt=299,
        gateway_provider="manual_bank_transfer",
        idempotency_key="manual-3",
        plan_code="creator_monthly",
        status=PaymentStatus.CONFIRMED,
    )
    db_session.add(payment)
    await db_session.flush()

    response = await admin_client.post(f"/api/v1/admin/payments/{payment.id}/approve")
    assert response.status_code == 409


async def test_list_users_filtered_by_role(
    admin_client: AsyncClient, brand_user: User, creator_user: User
):
    response = await admin_client.get("/api/v1/admin/users?role=BRAND")
    assert response.status_code == 200
    body = response.json()
    assert all(item["role"] == "BRAND" for item in body["items"])


async def test_verify_creator(
    admin_client: AsyncClient, creator_user: User, db_session: AsyncSession
):
    response = await admin_client.post(f"/api/v1/admin/users/{creator_user.id}/verify")
    assert response.status_code == 200
    assert response.json()["is_verified"] is True

    profile = await db_session.get(Profile, creator_user.id)
    await db_session.refresh(profile)
    assert profile.is_verified is True


async def test_verify_brand(admin_client: AsyncClient, brand_user: User, db_session: AsyncSession):
    response = await admin_client.post(f"/api/v1/admin/users/{brand_user.id}/verify")
    assert response.status_code == 200

    brand_profile = await db_session.get(BrandProfile, brand_user.id)
    await db_session.refresh(brand_profile)
    assert brand_profile.is_verified is True


async def test_suspend_user_purges_session(
    admin_client: AsyncClient,
    creator_client: AsyncClient,
    creator_user: User,
    db_session: AsyncSession,
):
    response = await admin_client.post(f"/api/v1/admin/users/{creator_user.id}/suspend")
    assert response.status_code == 200
    assert response.json()["status"] == "SUSPENDED"

    user = await db_session.get(User, creator_user.id)
    await db_session.refresh(user)
    assert user.status == UserStatus.SUSPENDED

    # The already-issued access token is still structurally valid but the
    # revoked-user fast path (A2's get_current_user) now rejects it.
    me = await creator_client.get("/api/v1/auth/me")
    assert me.status_code == 401


async def test_admin_cannot_suspend_self(admin_client: AsyncClient, admin_user: User):
    response = await admin_client.post(f"/api/v1/admin/users/{admin_user.id}/suspend")
    assert response.status_code == 422


async def test_reactivate_user(
    admin_client: AsyncClient, creator_user: User, db_session: AsyncSession
):
    await admin_client.post(f"/api/v1/admin/users/{creator_user.id}/suspend")
    response = await admin_client.post(f"/api/v1/admin/users/{creator_user.id}/reactivate")
    assert response.status_code == 200
    assert response.json()["status"] == "ACTIVE"
