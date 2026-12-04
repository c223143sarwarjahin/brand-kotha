import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin
from app.models.profile import MembershipTier


class BrandProfile(Base, TimestampMixin):
    """ADR 007: brands get their own table, separate from creator-shaped
    `profiles` — `profiles` keeps its NOT NULL guarantees (niche, platform,
    followers_count, ...) intact instead of taking placeholder values for
    brands, which have none of those attributes."""

    __tablename__ = "brand_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    brand_name: Mapped[str] = mapped_column(String(120), nullable=False)
    industry: Mapped[str] = mapped_column(String(60), nullable=False)
    website_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    budget_min_bdt: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    budget_max_bdt: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    past_campaigns: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Monetization fields — mirrors creator Profile's shape so the
    # billing engine (A7) can treat both the same way.
    membership_tier: Mapped[MembershipTier] = mapped_column(
        Enum(MembershipTier, native_enum=False, create_constraint=True, length=50),
        default=MembershipTier.FREE,
        nullable=False,
    )
    membership_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    featured_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Review aggregates
    avg_rating: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), default=Decimal("0.00"), nullable=False
    )
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    user = relationship("User", back_populates="brand_profile")

    __table_args__ = (
        CheckConstraint("budget_min_bdt >= 0", name="check_positive_budget_min"),
        CheckConstraint("budget_max_bdt >= budget_min_bdt", name="check_budget_max_gte_min"),
        Index(
            "idx_brand_profiles_name_trgm",
            "brand_name",
            postgresql_using="gin",
            postgresql_ops={"brand_name": "gin_trgm_ops"},
        ),
    )
