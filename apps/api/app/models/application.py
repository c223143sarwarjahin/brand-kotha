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
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDv7PKMixin


class ApplicationStatus(str, enum.Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    DECLINED = "DECLINED"
    WITHDRAWN = "WITHDRAWN"


class DeliverableStatus(str, enum.Enum):
    IN_PROGRESS = "IN_PROGRESS"
    SUBMITTED = "SUBMITTED"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    APPROVED = "APPROVED"


class Application(Base, UUIDv7PKMixin, TimestampMixin):
    __tablename__ = "applications"

    # index=True dropped on both FKs — each is already the leading column
    # of a composite index below (idx_apps_campaign_status /
    # idx_apps_creator), so a standalone single-column index was pure
    # duplication of the same leading-column lookup.
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("campaigns.id", ondelete="CASCADE"),
        nullable=False,
    )
    creator_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    proposed_rate_bdt: Mapped[int] = mapped_column(Integer, nullable=False)
    pitch_message: Mapped[str] = mapped_column(Text, nullable=False)
    match_score: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    match_breakdown: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[ApplicationStatus] = mapped_column(
        Enum(ApplicationStatus, native_enum=False, create_constraint=True, length=50),
        default=ApplicationStatus.PENDING,
        nullable=False,
    )
    deliverable_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    revision_count: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)

    # A1 additions
    screening_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    proof_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    deliverable_status: Mapped[DeliverableStatus] = mapped_column(
        Enum(DeliverableStatus, native_enum=False, create_constraint=True, length=50),
        default=DeliverableStatus.IN_PROGRESS,
        nullable=False,
    )
    revision_notes: Mapped[Any | None] = mapped_column(JSONB, nullable=True)

    # A5 addition — set once, the moment a pitch is accepted (A4). Needed
    # because `updated_at` (TimestampMixin) moves on every later touch
    # (deliverable submission included), so it can't anchor ADR 005's
    # "7 days since acceptance" review-eligibility fallback by itself.
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    campaign = relationship("Campaign", back_populates="applications")
    creator = relationship("User", back_populates="applications")
    reviews = relationship("Review", back_populates="application", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("campaign_id", "creator_id", name="uq_campaign_creator_single_pitch"),
        Index("idx_apps_campaign_status", "campaign_id", "status"),
        # DESC: pitch lists paginate newest-first. created_at is inherited
        # from TimestampMixin, so it isn't a bare name in this class body
        # — reference it as a column-name expression instead.
        Index("idx_apps_creator", "creator_id", text("created_at DESC")),
    )
