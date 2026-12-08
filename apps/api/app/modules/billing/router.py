"""`/billing/*` endpoints (A7)."""

import redis.asyncio as redis
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_role
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import ProblemDetailException
from app.core.redis import get_redis
from app.models.user import User, UserRole
from app.modules.billing import service
from app.modules.billing.schemas import (
    CheckoutRequest,
    CheckoutResponse,
    PaymentListResponse,
    PaymentRead,
    PlanListResponse,
)

router = APIRouter(prefix="/billing", tags=["Billing"])

_require_creator_or_brand = require_role(UserRole.CREATOR, UserRole.BRAND)


@router.get("/plans", response_model=PlanListResponse)
async def list_plans(
    current_user: User = Depends(_require_creator_or_brand),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
) -> PlanListResponse:
    charge_enabled, items = await service.list_plans_for_user(db, redis_client, current_user)
    return PlanListResponse(charge_enabled=charge_enabled, items=items)


@router.post("/checkout", response_model=CheckoutResponse, status_code=201)
async def checkout(
    body: CheckoutRequest,
    request: Request,
    current_user: User = Depends(_require_creator_or_brand),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
) -> CheckoutResponse:
    idempotency_key = request.headers.get("Idempotency-Key")
    if not idempotency_key:
        raise ProblemDetailException(
            status_code=422,
            title="Validation Error",
            detail="An Idempotency-Key header is required for checkout.",
        )

    payment, redirect_url = await service.create_checkout_session(
        db,
        redis_client,
        current_user,
        data=body,
        idempotency_key=idempotency_key,
        success_url=f"{settings.FRONTEND_URL}/billing/success",
        fail_url=f"{settings.FRONTEND_URL}/billing/fail",
    )
    await db.commit()

    return CheckoutResponse(
        payment_id=payment.id,
        redirect_url=redirect_url,
        gateway_trx_id=payment.gateway_trx_id or "",
    )


@router.post("/webhook/{provider}", status_code=200)
async def webhook(provider: str, request: Request, db: AsyncSession = Depends(get_db)) -> dict:
    body = await request.body()
    await service.process_webhook(db, provider=provider, headers=dict(request.headers), body=body)
    await db.commit()
    return {"received": True}


@router.get("/history", response_model=PaymentListResponse)
async def billing_history(
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaymentListResponse:
    rows, total = await service.list_payment_history(
        db, current_user, page=page, page_size=page_size
    )
    return PaymentListResponse(
        items=[PaymentRead.model_validate(p) for p in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
