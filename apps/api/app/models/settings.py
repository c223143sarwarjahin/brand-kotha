import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import UUIDv7PKMixin


class PlatformSettings(Base):
    __tablename__ = "platform_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    charge_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    commission_pct: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), default=Decimal("10.00"), nullable=False
    )
    lead_fee_bdt: Mapped[int] = mapped_column(Integer, default=199, nullable=False)
    creator_membership_bdt: Mapped[int] = mapped_column(Integer, default=299, nullable=False)
    brand_membership_bdt: Mapped[int] = mapped_column(Integer, default=999, nullable=False)
    brand_premium_bdt: Mapped[int] = mapped_column(Integer, default=2499, nullable=False)
    # A1 additions — the remaining monetization line items from PRD §7.3
    # that the owner settings screen (B4) needs a price for.
    profile_boost_bdt: Mapped[int] = mapped_column(Integer, default=199, nullable=False)
    campaign_boost_bdt: Mapped[int] = mapped_column(Integer, default=499, nullable=False)
    sponsored_banner_bdt: Mapped[int] = mapped_column(Integer, default=1499, nullable=False)
    verified_badge_bdt: Mapped[int] = mapped_column(Integer, default=499, nullable=False)
    payment_instructions: Mapped[Any | None] = mapped_column(JSONB, nullable=True)

    __table_args__ = (CheckConstraint("id = 1", name="check_singleton_platform_settings"),)


class AuditLog(Base, UUIDv7PKMixin):
    __tablename__ = "audit_logs"

    # No TimestampMixin / updated_at here, deliberately: an audit row is
    # append-only and immutable. Inheriting TimestampMixin's `updated_at`
    # (with its `onupdate`) made the "immutable" claim false — this is
    # A1's drift repair for that (see M17 in IMPLEMENTATION_PLAN_REVIEW.md).
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    diff_json: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)

    __table_args__ = (
        Index("idx_audit_logs_created_actor", "created_at", "actor_id"),
        Index("idx_audit_logs_actor_id", "actor_id"),
    )
