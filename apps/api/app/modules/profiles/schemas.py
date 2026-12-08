"""`/profiles/me` request/response shapes (A3) — role-dispatched between
the creator-shaped `Profile` and `BrandProfile` (ADR 007)."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.profile import MembershipTier, PlatformEnum


class CreatorProfileRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    email: str
    role: str = "CREATOR"
    display_name: str
    handle: str
    niche: str
    platform: PlatformEnum
    followers_count: int
    rate_or_budget_bdt: int
    bio: str | None
    portfolio_url: str | None
    past_work: str | None
    is_verified: bool
    city: str | None
    engagement_rate: Decimal | None
    avatar_url: str | None
    membership_tier: MembershipTier
    membership_expires_at: datetime | None
    featured_until: datetime | None
    avg_rating: Decimal
    review_count: int


class CreatorProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    handle: str | None = Field(default=None, min_length=2, max_length=80)
    niche: str | None = Field(default=None, min_length=1, max_length=60)
    platform: PlatformEnum | None = None
    followers_count: int | None = Field(default=None, ge=0)
    rate_or_budget_bdt: int | None = Field(default=None, ge=0)
    bio: str | None = None
    portfolio_url: str | None = Field(default=None, max_length=500)
    past_work: str | None = None
    city: str | None = Field(default=None, max_length=80)
    engagement_rate: Decimal | None = Field(default=None, ge=0, le=100)
    avatar_url: str | None = Field(default=None, max_length=500)


class BrandProfileRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    email: str
    role: str = "BRAND"
    brand_name: str
    industry: str
    website_url: str | None
    budget_min_bdt: int
    budget_max_bdt: int
    bio: str | None
    past_campaigns: list | dict | None
    logo_url: str | None
    is_verified: bool
    membership_tier: MembershipTier
    membership_expires_at: datetime | None
    featured_until: datetime | None
    avg_rating: Decimal
    review_count: int


class BrandProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    brand_name: str | None = Field(default=None, min_length=1, max_length=120)
    industry: str | None = Field(default=None, min_length=1, max_length=60)
    website_url: str | None = Field(default=None, max_length=500)
    budget_min_bdt: int | None = Field(default=None, ge=0)
    budget_max_bdt: int | None = Field(default=None, ge=0)
    bio: str | None = None
    past_campaigns: list | dict | None = None
    logo_url: str | None = Field(default=None, max_length=500)
