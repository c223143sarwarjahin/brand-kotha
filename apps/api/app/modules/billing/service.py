"""`/billing/*` business logic (A7) — server-side pricing from
`platform_settings` (never a client-supplied amount), checkout
idempotency keyed on `payments.idempotency_key` itself rather than the
generic A2 Redis cache (the row *is* the idempotency store here), and the
webhook's serializable entitlement transaction: `SELECT ... FOR UPDATE`
on the `Payment` row makes a duplicate delivery a no-op rather than a
double-grant, which is what "duplicate-webhook immunity" means in
practice.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import redis.asyncio as redis
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProblemDetailException
from app.core.settings_cache import get_cached_platform_settings
from app.models.brand_profile import BrandProfile
from app.models.campaign import Campaign
from app.models.payment import Payment, PaymentKind, PaymentStatus
from app.models.profile import MembershipTier, Profile
from app.models.user import User, UserRole
from app.modules.billing.gateways.mock import get_payment_gateway
from app.modules.billing.schemas import CheckoutRequest, PlanRead

_MEMBERSHIP_DURATION_DAYS = 30
_BOOST_DURATION_DAYS = 7


@dataclass(frozen=True, slots=True)
class _PlanSpec:
    plan_code: str
    label: str
    kind: PaymentKind
    settings_field: str
    role: UserRole | None  # None = either role
    duration_days: int | None
    requires_campaign: bool


_CATALOG: tuple[_PlanSpec, ...] = (
    _PlanSpec(
        "creator_monthly",
        "Creator Monthly Membership",
        PaymentKind.MEMBERSHIP,
        "creator_membership_bdt",
        UserRole.CREATOR,
        _MEMBERSHIP_DURATION_DAYS,
        False,
    ),
    _PlanSpec(
        "brand_monthly",
        "Brand Monthly Membership",
        PaymentKind.MEMBERSHIP,
        "brand_membership_bdt",
        UserRole.BRAND,
        _MEMBERSHIP_DURATION_DAYS,
        False,
    ),
    _PlanSpec(
        "brand_premium",
        "Brand Premium Membership",
        PaymentKind.MEMBERSHIP,
        "brand_premium_bdt",
        UserRole.BRAND,
        _MEMBERSHIP_DURATION_DAYS,
        False,
    ),
    _PlanSpec(
        "profile_boost",
        "Profile Boost (7 days)",
        PaymentKind.BOOST_PROFILE,
        "profile_boost_bdt",
        None,
        _BOOST_DURATION_DAYS,
        False,
    ),
    _PlanSpec(
        "campaign_boost",
        "Campaign Boost (7 days)",
        PaymentKind.BOOST_CAMPAIGN,
        "campaign_boost_bdt",
        UserRole.BRAND,
        _BOOST_DURATION_DAYS,
        True,
    ),
    _PlanSpec(
        "sponsored_banner",
        "Sponsored Banner (7 days)",
        PaymentKind.SPONSORED_BANNER,
        "sponsored_banner_bdt",
        UserRole.BRAND,
        _BOOST_DURATION_DAYS,
        True,
    ),
    _PlanSpec(
        "verified_badge",
        "Verified Badge",
        PaymentKind.VERIFIED_BADGE,
        "verified_badge_bdt",
        None,
        None,
        False,
    ),
)
_CATALOG_BY_CODE = {spec.plan_code: spec for spec in _CATALOG}


async def list_plans_for_user(
    db: AsyncSession, redis_client: redis.Redis, user: User
) -> tuple[bool, list[PlanRead]]:
    settings = await get_cached_platform_settings(db, redis_client)
    items = [
        PlanRead(
            plan_code=spec.plan_code,
            label=spec.label,
            kind=spec.kind,
            amount_bdt=getattr(settings, spec.settings_field),
            duration_days=spec.duration_days,
        )
        for spec in _CATALOG
        if spec.role is None or spec.role == user.role
    ]
    return settings.charge_enabled, items


async def create_checkout_session(
    db: AsyncSession,
    redis_client: redis.Redis,
    user: User,
    *,
    data: CheckoutRequest,
    idempotency_key: str,
    success_url: str,
    fail_url: str,
) -> tuple[Payment, str]:
    existing = await db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
    if existing is not None:
        spec = _CATALOG_BY_CODE.get(existing.plan_code or "")
        gateway = get_payment_gateway(existing.gateway_provider)
        # The protocol contract (app/modules/billing/gateways/base.py)
        # requires `create_session` to be safe to call twice with the same
        # idempotency_key — calling it again here (rather than hand-
        # reconstructing a gateway-specific redirect URL) is what keeps
        # this replay path gateway-agnostic.
        session = await gateway.create_session(
            amount_bdt=existing.amount_bdt,
            idempotency_key=idempotency_key,
            success_url=success_url,
            fail_url=fail_url,
            metadata={"plan_code": existing.plan_code, "user_id": str(user.id)},
        )
        return existing, session.redirect_url

    spec = _CATALOG_BY_CODE.get(data.plan_code)
    if spec is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail=f"Unknown plan_code '{data.plan_code}'."
        )
    if spec.role is not None and spec.role != user.role:
        raise ProblemDetailException(
            status_code=403, title="Forbidden", detail="This plan is not available for your role."
        )

    target_campaign_id: uuid.UUID | None = None
    if spec.requires_campaign:
        if data.target_campaign_id is None:
            raise ProblemDetailException(
                status_code=422,
                title="Validation Error",
                detail="This plan requires a target_campaign_id.",
            )
        campaign = await db.get(Campaign, data.target_campaign_id)
        if campaign is None or campaign.brand_id != user.id:
            raise ProblemDetailException(
                status_code=403,
                title="Forbidden",
                detail="You can only boost your own campaign.",
            )
        target_campaign_id = campaign.id

    settings = await get_cached_platform_settings(db, redis_client)
    amount_bdt = getattr(settings, spec.settings_field)

    gateway = get_payment_gateway("mock_sandbox")
    session = await gateway.create_session(
        amount_bdt=amount_bdt,
        idempotency_key=idempotency_key,
        success_url=success_url,
        fail_url=fail_url,
        metadata={"plan_code": spec.plan_code, "user_id": str(user.id)},
    )

    payment = Payment(
        user_id=user.id,
        kind=spec.kind,
        item_target_id=target_campaign_id,
        amount_bdt=amount_bdt,
        gateway_provider=gateway.name,
        gateway_trx_id=session.gateway_trx_id,
        idempotency_key=idempotency_key,
        plan_code=spec.plan_code,
        status=PaymentStatus.PENDING,
    )
    db.add(payment)
    try:
        await db.flush()
    except IntegrityError as exc:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail="This idempotency key or gateway transaction already exists.",
        ) from exc

    return payment, session.redirect_url


async def apply_entitlement(db: AsyncSession, payment: Payment) -> None:
    spec = _CATALOG_BY_CODE.get(payment.plan_code or "")
    if spec is None:
        return

    now = datetime.now(UTC)

    if spec.kind == PaymentKind.BOOST_CAMPAIGN or spec.kind == PaymentKind.SPONSORED_BANNER:
        if payment.item_target_id is not None:
            campaign = await db.get(Campaign, payment.item_target_id)
            if campaign is not None:
                campaign.featured_until = now + timedelta(days=_BOOST_DURATION_DAYS)
        return

    user = await db.get(User, payment.user_id)
    if user is None:
        return

    # Two branches, not a dynamic `model = Profile if ... else BrandProfile`
    # dispatch — the two tables share no base class with these columns, so
    # that pattern loses static attribute checking entirely (mypy would
    # only ever see `Base`).
    if user.role == UserRole.CREATOR:
        creator_profile = await db.get(Profile, user.id)
        if creator_profile is None:
            return
        if spec.kind == PaymentKind.MEMBERSHIP:
            creator_profile.membership_tier = MembershipTier.CREATOR_MONTHLY
            creator_profile.membership_expires_at = now + timedelta(days=_MEMBERSHIP_DURATION_DAYS)
        elif spec.kind == PaymentKind.BOOST_PROFILE:
            creator_profile.featured_until = now + timedelta(days=_BOOST_DURATION_DAYS)
        elif spec.kind == PaymentKind.VERIFIED_BADGE:
            creator_profile.is_verified = True
        return

    brand_profile = await db.get(BrandProfile, user.id)
    if brand_profile is None:
        return
    if spec.kind == PaymentKind.MEMBERSHIP:
        tier = (
            MembershipTier.BRAND_PREMIUM
            if spec.plan_code == "brand_premium"
            else MembershipTier.BRAND_MONTHLY
        )
        brand_profile.membership_tier = tier
        brand_profile.membership_expires_at = now + timedelta(days=_MEMBERSHIP_DURATION_DAYS)
    elif spec.kind == PaymentKind.BOOST_PROFILE:
        brand_profile.featured_until = now + timedelta(days=_BOOST_DURATION_DAYS)
    elif spec.kind == PaymentKind.VERIFIED_BADGE:
        brand_profile.is_verified = True


async def process_webhook(
    db: AsyncSession, *, provider: str, headers: dict[str, str], body: bytes
) -> None:
    gateway = get_payment_gateway(provider)
    result = await gateway.verify_webhook(headers=headers, body=body)
    if not result.is_valid:
        raise ProblemDetailException(
            status_code=401, title="Unauthorized", detail="Invalid webhook signature."
        )

    payment = await db.scalar(
        select(Payment)
        .where(
            Payment.gateway_provider == provider, Payment.gateway_trx_id == result.gateway_trx_id
        )
        .with_for_update()
    )
    if payment is None:
        # A webhook for a transaction we never created a Payment row for —
        # ack with 200 regardless (nothing productive comes from retries).
        return

    if payment.status != PaymentStatus.PENDING:
        return  # Duplicate-webhook immunity — already processed, no-op.

    payment.raw_webhook_payload = result.raw

    if result.status == "CONFIRMED" and result.amount_bdt == payment.amount_bdt:
        payment.status = PaymentStatus.CONFIRMED
        payment.confirmed_at = datetime.now(UTC)
        await apply_entitlement(db, payment)
    else:
        payment.status = PaymentStatus.REJECTED

    await db.flush()


async def list_payment_history(
    db: AsyncSession, user: User, *, page: int, page_size: int
) -> tuple[list[Payment], int]:
    base = select(Payment).where(Payment.user_id == user.id)
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = await db.scalars(
        base.order_by(Payment.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    return list(rows.all()), total
