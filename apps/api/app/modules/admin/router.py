"""`/admin/*` endpoints (A8) — every route requires `UserRole.ADMIN`."""

import uuid

import redis.asyncio as redis
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.database import get_db
from app.core.redis import get_redis
from app.models.payment import PaymentStatus
from app.models.user import User, UserRole
from app.modules.admin import service
from app.modules.admin.schemas import (
    AdminPaymentListResponse,
    AdminPaymentRead,
    AdminSettingsRead,
    AdminSettingsUpdate,
    AdminUserListResponse,
    AdminUserRead,
    OverviewRead,
)

router = APIRouter(prefix="/admin", tags=["Admin"])

_require_admin = require_role(UserRole.ADMIN)


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/overview", response_model=OverviewRead)
async def overview(
    _admin: User = Depends(_require_admin), db: AsyncSession = Depends(get_db)
) -> OverviewRead:
    data = await service.get_overview(db)
    return OverviewRead(**data)


@router.get("/settings", response_model=AdminSettingsRead)
async def get_settings(
    _admin: User = Depends(_require_admin), db: AsyncSession = Depends(get_db)
) -> AdminSettingsRead:
    row = await service.get_settings(db)
    return AdminSettingsRead.model_validate(row)


@router.patch("/settings", response_model=AdminSettingsRead)
async def update_settings(
    body: AdminSettingsUpdate,
    request: Request,
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
) -> AdminSettingsRead:
    row = await service.update_settings(
        db, redis_client, admin, data=body, ip_address=_client_ip(request)
    )
    await db.commit()
    return AdminSettingsRead.model_validate(row)


@router.get("/payments", response_model=AdminPaymentListResponse)
async def list_payments(
    status: PaymentStatus | None = None,
    page: int = 1,
    page_size: int = 20,
    _admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
) -> AdminPaymentListResponse:
    items, total = await service.list_payments(db, status=status, page=page, page_size=page_size)
    return AdminPaymentListResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("/payments/{payment_id}/approve", response_model=AdminPaymentRead)
async def approve_payment(
    payment_id: uuid.UUID,
    request: Request,
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
) -> AdminPaymentRead:
    result = await service.approve_payment(
        db, admin, payment_id=payment_id, ip_address=_client_ip(request)
    )
    await db.commit()
    return result


@router.post("/payments/{payment_id}/reject", response_model=AdminPaymentRead)
async def reject_payment(
    payment_id: uuid.UUID,
    request: Request,
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
) -> AdminPaymentRead:
    result = await service.reject_payment(
        db, admin, payment_id=payment_id, ip_address=_client_ip(request)
    )
    await db.commit()
    return result


@router.get("/users", response_model=AdminUserListResponse)
async def list_users(
    role: UserRole | None = None,
    page: int = 1,
    page_size: int = 20,
    _admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
) -> AdminUserListResponse:
    items, total = await service.list_users(db, role=role, page=page, page_size=page_size)
    return AdminUserListResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("/users/{user_id}/verify", response_model=AdminUserRead)
async def verify_user(
    user_id: uuid.UUID,
    request: Request,
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
) -> AdminUserRead:
    result = await service.verify_user(db, admin, user_id=user_id, ip_address=_client_ip(request))
    await db.commit()
    return result


@router.post("/users/{user_id}/suspend", response_model=AdminUserRead)
async def suspend_user(
    user_id: uuid.UUID,
    request: Request,
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
) -> AdminUserRead:
    result = await service.suspend_user(
        db, redis_client, admin, user_id=user_id, ip_address=_client_ip(request)
    )
    await db.commit()
    return result


@router.post("/users/{user_id}/reactivate", response_model=AdminUserRead)
async def reactivate_user(
    user_id: uuid.UUID,
    request: Request,
    admin: User = Depends(_require_admin),
    db: AsyncSession = Depends(get_db),
) -> AdminUserRead:
    result = await service.reactivate_user(
        db, admin, user_id=user_id, ip_address=_client_ip(request)
    )
    await db.commit()
    return result
