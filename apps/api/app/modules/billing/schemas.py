"""`/billing/*` request/response shapes (A7)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.payment import PaymentKind, PaymentStatus


class PlanRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_code: str
    label: str
    kind: PaymentKind
    amount_bdt: int
    duration_days: int | None


class PlanListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    charge_enabled: bool
    items: list[PlanRead]


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_code: str
    target_campaign_id: uuid.UUID | None = None


class CheckoutResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_id: uuid.UUID
    redirect_url: str
    gateway_trx_id: str


class PaymentRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    kind: PaymentKind
    plan_code: str | None
    amount_bdt: int
    gateway_provider: str
    gateway_trx_id: str | None
    status: PaymentStatus
    confirmed_at: datetime | None
    created_at: datetime


class PaymentListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PaymentRead]
    total: int
    page: int
    page_size: int
