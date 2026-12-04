import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDv7PKMixin


class DisputeStatus(str, enum.Enum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class Dispute(Base, UUIDv7PKMixin, TimestampMixin):
    """Owned end to end by the `moderation` module (Akash) — A1 only lands
    the table so it exists the moment migration 002 applies; the 2-revision
    escalation workflow (`applications.revision_count` capped at 2, then a
    422 pointing here) is built in A5."""

    __tablename__ = "disputes"

    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False
    )
    raised_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    # Snapshot of the revision history (revision_notes, revision_count,
    # deliverable_status) at the moment the dispute was raised, so later
    # admin review isn't reading state that has since moved on.
    context_snapshot: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[DisputeStatus] = mapped_column(
        Enum(DisputeStatus, native_enum=False, create_constraint=True, length=50),
        default=DisputeStatus.OPEN,
        nullable=False,
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("idx_disputes_application_id", "application_id"),
        Index("idx_disputes_status_created", "status", "created_at"),
    )
