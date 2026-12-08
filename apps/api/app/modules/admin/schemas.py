"""`/admin/*` request/response shapes (A8)."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.payment import PaymentStatus
from app.models.user import UserRole, UserStatus


class OverviewRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_users: int
    total_creators: int
    total_brands: int
    total_campaigns: int
    open_campaigns: int
    total_pitches: int
    accepted_pitches: int
    total_reviews: int
    confirmed_payments_bdt: int


class AdminSettingsRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    charge_enabled: bool
    commission_pct: Decimal
    lead_fee_bdt: int
    creator_membership_bdt: int
    brand_membership_bdt: int
    brand_premium_bdt: int
    profile_boost_bdt: int
    campaign_boost_bdt: int
    sponsored_banner_bdt: int
    verified_badge_bdt: int


class AdminSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    charge_enabled: bool | None = None
    commission_pct: Decimal | None = Field(default=None, ge=0, le=100)
    lead_fee_bdt: int | None = Field(default=None, ge=0)
    creator_membership_bdt: int | None = Field(default=None, ge=0)
    brand_membership_bdt: int | None = Field(default=None, ge=0)
    brand_premium_bdt: int | None = Field(default=None, ge=0)
    profile_boost_bdt: int | None = Field(default=None, ge=0)
    campaign_boost_bdt: int | None = Field(default=None, ge=0)
    sponsored_banner_bdt: int | None = Field(default=None, ge=0)
    verified_badge_bdt: int | None = Field(default=None, ge=0)


class AdminPaymentRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    user_id: uuid.UUID
    user_email: str
    kind: str
    plan_code: str | None
    amount_bdt: int
    gateway_provider: str
    status: PaymentStatus
    created_at: datetime
    confirmed_at: datetime | None


class AdminPaymentListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AdminPaymentRead]
    total: int
    page: int
    page_size: int


class AdminUserRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    email: str
    role: UserRole
    status: UserStatus
    email_verified_at: datetime | None
    display_name: str | None
    is_verified: bool
    created_at: datetime


class AdminUserListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AdminUserRead]
    total: int
    page: int
    page_size: int
