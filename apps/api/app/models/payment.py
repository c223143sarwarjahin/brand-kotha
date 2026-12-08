import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDv7PKMixin


class PaymentKind(str, enum.Enum):
    MEMBERSHIP = "MEMBERSHIP"
    BOOST_PROFILE = "BOOST_PROFILE"
    BOOST_CAMPAIGN = "BOOST_CAMPAIGN"
    SPONSORED_BANNER = "SPONSORED_BANNER"
    VERIFIED_BADGE = "VERIFIED_BADGE"
    LEAD_FEE = "LEAD_FEE"
    DEAL_COMMISSION = "DEAL_COMMISSION"


class PaymentStatus(str, enum.Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    REFUNDED = "REFUNDED"


class Payment(Base, UUIDv7PKMixin, TimestampMixin):
    __tablename__ = "payments"

    # index=True dropped — user_id is already the leading column of
    # idx_payments_user_status below.
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[PaymentKind] = mapped_column(
        Enum(PaymentKind, native_enum=False, create_constraint=True, length=50), nullable=False
    )
    item_target_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    amount_bdt: Mapped[int] = mapped_column(Integer, nullable=False)
    gateway_provider: Mapped[str] = mapped_column(String(40), nullable=False)
    gateway_trx_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # unique=True/index=True dropped in favor of the explicit named
    # UniqueConstraint below, matching 001_initial_schema's
    # "uq_payment_idempotency_key" rather than minting a second index.
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    # A7 addition — `kind` alone can't tell a creator monthly membership
    # apart from a brand premium one (both are PaymentKind.MEMBERSHIP), so
    # the webhook handler needs this to know which tier/duration to grant.
    plan_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    raw_webhook_payload: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, native_enum=False, create_constraint=True, length=50),
        default=PaymentStatus.PENDING,
        nullable=False,
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("gateway_provider", "gateway_trx_id", name="uq_gateway_provider_trx_id"),
        UniqueConstraint("idempotency_key", name="uq_payment_idempotency_key"),
        # DESC: a user's payment history paginates newest-first. created_at
        # is inherited from TimestampMixin, so it isn't a bare name here.
        Index("idx_payments_user_status", "user_id", "status", text("created_at DESC")),
    )
