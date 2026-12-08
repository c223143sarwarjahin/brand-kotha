"""`/admin/*` business logic (A8) — live counts (no funnel history, that's
Kalpona's `analytics` module), settings with cache invalidation, the
payments ledger's manual approve/reject path (reusing billing's own
entitlement grant so a manually-approved bank-transfer payment and a
webhook-confirmed gateway payment end up in exactly the same state), and
user verify/suspend with a Redis token purge. Every mutation here writes
an audit row in the same transaction, per the A0 contract.
"""

import uuid
from datetime import UTC, datetime

import redis.asyncio as redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit_log
from app.core.exceptions import ProblemDetailException
from app.core.settings_cache import invalidate_platform_settings_cache
from app.models.application import Application, ApplicationStatus
from app.models.brand_profile import BrandProfile
from app.models.campaign import Campaign, CampaignStatus
from app.models.payment import Payment, PaymentStatus
from app.models.profile import Profile
from app.models.review import Review
from app.models.settings import PlatformSettings
from app.models.user import User, UserRole, UserStatus
from app.modules.admin.schemas import AdminPaymentRead, AdminSettingsUpdate, AdminUserRead
from app.modules.auth.tokens import revoke_all_user_sessions
from app.modules.billing.service import apply_entitlement


async def get_overview(db: AsyncSession) -> dict:
    total_users = await db.scalar(select(func.count()).select_from(User)) or 0
    total_creators = (
        await db.scalar(select(func.count()).where(User.role == UserRole.CREATOR).select_from(User))
        or 0
    )
    total_brands = (
        await db.scalar(select(func.count()).where(User.role == UserRole.BRAND).select_from(User))
        or 0
    )
    total_campaigns = await db.scalar(select(func.count()).select_from(Campaign)) or 0
    open_campaigns = (
        await db.scalar(
            select(func.count()).where(Campaign.status == CampaignStatus.OPEN).select_from(Campaign)
        )
        or 0
    )
    total_pitches = await db.scalar(select(func.count()).select_from(Application)) or 0
    accepted_pitches = (
        await db.scalar(
            select(func.count())
            .where(Application.status == ApplicationStatus.ACCEPTED)
            .select_from(Application)
        )
        or 0
    )
    total_reviews = await db.scalar(select(func.count()).select_from(Review)) or 0
    confirmed_payments_bdt = (
        await db.scalar(
            select(func.coalesce(func.sum(Payment.amount_bdt), 0)).where(
                Payment.status == PaymentStatus.CONFIRMED
            )
        )
        or 0
    )

    return {
        "total_users": total_users,
        "total_creators": total_creators,
        "total_brands": total_brands,
        "total_campaigns": total_campaigns,
        "open_campaigns": open_campaigns,
        "total_pitches": total_pitches,
        "accepted_pitches": accepted_pitches,
        "total_reviews": total_reviews,
        "confirmed_payments_bdt": int(confirmed_payments_bdt),
    }


async def get_settings(db: AsyncSession) -> PlatformSettings:
    row = await db.get(PlatformSettings, 1)
    if row is None:
        raise ProblemDetailException(
            status_code=500,
            title="Internal Server Error",
            detail="platform_settings singleton row is missing.",
        )
    return row


async def update_settings(
    db: AsyncSession,
    redis_client: redis.Redis,
    admin: User,
    *,
    data: AdminSettingsUpdate,
    ip_address: str | None,
) -> PlatformSettings:
    row = await get_settings(db)
    updates = data.model_dump(exclude_unset=True)
    diff = {field: {"old": getattr(row, field), "new": value} for field, value in updates.items()}

    for field, value in updates.items():
        setattr(row, field, value)

    await invalidate_platform_settings_cache(redis_client)
    await write_audit_log(
        db,
        actor_id=admin.id,
        action="admin.settings.update",
        entity_type="platform_settings",
        entity_id=None,
        diff=diff,
        ip_address=ip_address,
    )
    await db.flush()
    return row


async def list_payments(
    db: AsyncSession, *, status: PaymentStatus | None, page: int, page_size: int
) -> tuple[list[AdminPaymentRead], int]:
    base = select(Payment, User.email).join(User, User.id == Payment.user_id)
    if status is not None:
        base = base.where(Payment.status == status)

    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = (
        await db.execute(
            base.order_by(Payment.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    return [
        AdminPaymentRead(
            id=payment.id,
            user_id=payment.user_id,
            user_email=email,
            kind=payment.kind.value,
            plan_code=payment.plan_code,
            amount_bdt=payment.amount_bdt,
            gateway_provider=payment.gateway_provider,
            status=payment.status,
            created_at=payment.created_at,
            confirmed_at=payment.confirmed_at,
        )
        for payment, email in rows
    ], total


async def _to_admin_payment_read(db: AsyncSession, payment: Payment) -> AdminPaymentRead:
    user = await db.get(User, payment.user_id)
    return AdminPaymentRead(
        id=payment.id,
        user_id=payment.user_id,
        user_email=user.email if user else "",
        kind=payment.kind.value,
        plan_code=payment.plan_code,
        amount_bdt=payment.amount_bdt,
        gateway_provider=payment.gateway_provider,
        status=payment.status,
        created_at=payment.created_at,
        confirmed_at=payment.confirmed_at,
    )


async def approve_payment(
    db: AsyncSession, admin: User, *, payment_id: uuid.UUID, ip_address: str | None
) -> AdminPaymentRead:
    payment = await db.scalar(select(Payment).where(Payment.id == payment_id).with_for_update())
    if payment is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Payment not found."
        )
    if payment.status != PaymentStatus.PENDING:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail=f"Payment is already {payment.status.value.lower()}.",
        )

    payment.status = PaymentStatus.CONFIRMED
    payment.confirmed_at = datetime.now(UTC)
    payment.reviewed_by = admin.id
    await apply_entitlement(db, payment)

    await write_audit_log(
        db,
        actor_id=admin.id,
        action="admin.payment.approve",
        entity_type="payment",
        entity_id=payment.id,
        diff={"status": {"old": "PENDING", "new": "CONFIRMED"}},
        ip_address=ip_address,
    )
    await db.flush()
    return await _to_admin_payment_read(db, payment)


async def reject_payment(
    db: AsyncSession, admin: User, *, payment_id: uuid.UUID, ip_address: str | None
) -> AdminPaymentRead:
    payment = await db.scalar(select(Payment).where(Payment.id == payment_id).with_for_update())
    if payment is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Payment not found."
        )
    if payment.status != PaymentStatus.PENDING:
        raise ProblemDetailException(
            status_code=409,
            title="Conflict",
            detail=f"Payment is already {payment.status.value.lower()}.",
        )

    payment.status = PaymentStatus.REJECTED
    payment.reviewed_by = admin.id

    await write_audit_log(
        db,
        actor_id=admin.id,
        action="admin.payment.reject",
        entity_type="payment",
        entity_id=payment.id,
        diff={"status": {"old": "PENDING", "new": "REJECTED"}},
        ip_address=ip_address,
    )
    await db.flush()
    return await _to_admin_payment_read(db, payment)


async def _to_admin_user_read(db: AsyncSession, user: User) -> AdminUserRead:
    display_name: str | None = None
    is_verified = False
    if user.role == UserRole.CREATOR:
        profile = await db.get(Profile, user.id)
        if profile is not None:
            display_name = profile.display_name
            is_verified = profile.is_verified
    elif user.role == UserRole.BRAND:
        brand_profile = await db.get(BrandProfile, user.id)
        if brand_profile is not None:
            display_name = brand_profile.brand_name
            is_verified = brand_profile.is_verified

    return AdminUserRead(
        id=user.id,
        email=user.email,
        role=user.role,
        status=user.status,
        email_verified_at=user.email_verified_at,
        display_name=display_name,
        is_verified=is_verified,
        created_at=user.created_at,
    )


async def list_users(
    db: AsyncSession, *, role: UserRole | None, page: int, page_size: int
) -> tuple[list[AdminUserRead], int]:
    base = select(User)
    if role is not None:
        base = base.where(User.role == role)

    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = await db.scalars(
        base.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    return [await _to_admin_user_read(db, user) for user in rows.all()], total


async def verify_user(
    db: AsyncSession, admin: User, *, user_id: uuid.UUID, ip_address: str | None
) -> AdminUserRead:
    user = await db.get(User, user_id)
    if user is None:
        raise ProblemDetailException(status_code=404, title="Not Found", detail="User not found.")

    if user.role == UserRole.CREATOR:
        profile = await db.get(Profile, user.id)
        if profile is None:
            raise ProblemDetailException(
                status_code=404, title="Not Found", detail="Profile not found."
            )
        profile.is_verified = True
    elif user.role == UserRole.BRAND:
        brand_profile = await db.get(BrandProfile, user.id)
        if brand_profile is None:
            raise ProblemDetailException(
                status_code=404, title="Not Found", detail="Brand profile not found."
            )
        brand_profile.is_verified = True
    else:
        raise ProblemDetailException(
            status_code=422, title="Validation Error", detail="Admin accounts cannot be verified."
        )

    await write_audit_log(
        db,
        actor_id=admin.id,
        action="admin.user.verify",
        entity_type="user",
        entity_id=user.id,
        ip_address=ip_address,
    )
    await db.flush()
    return await _to_admin_user_read(db, user)


async def suspend_user(
    db: AsyncSession,
    redis_client: redis.Redis,
    admin: User,
    *,
    user_id: uuid.UUID,
    ip_address: str | None,
) -> AdminUserRead:
    user = await db.get(User, user_id)
    if user is None:
        raise ProblemDetailException(status_code=404, title="Not Found", detail="User not found.")
    if user.id == admin.id:
        raise ProblemDetailException(
            status_code=422, title="Validation Error", detail="You cannot suspend your own account."
        )

    user.status = UserStatus.SUSPENDED
    await revoke_all_user_sessions(redis_client, user_id=str(user.id))

    await write_audit_log(
        db,
        actor_id=admin.id,
        action="admin.user.suspend",
        entity_type="user",
        entity_id=user.id,
        ip_address=ip_address,
    )
    await db.flush()
    return await _to_admin_user_read(db, user)


async def reactivate_user(
    db: AsyncSession, admin: User, *, user_id: uuid.UUID, ip_address: str | None
) -> AdminUserRead:
    user = await db.get(User, user_id)
    if user is None:
        raise ProblemDetailException(status_code=404, title="Not Found", detail="User not found.")

    user.status = UserStatus.ACTIVE
    await write_audit_log(
        db,
        actor_id=admin.id,
        action="admin.user.reactivate",
        entity_type="user",
        entity_id=user.id,
        ip_address=ip_address,
    )
    await db.flush()
    return await _to_admin_user_read(db, user)
