import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, Index, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import UUIDv7PKMixin


class AnalyticsEvent(Base, UUIDv7PKMixin):
    """Owned end to end by the `analytics` module (Kalpona). Written
    fire-and-forget off the request path (A3) — `search.executed` must
    never add a synchronous insert to the hottest read endpoint against a
    p95 < 150 ms budget. PRD §10's ten funnel events (`user.registered`,
    `profile.completed`, `campaign.published`, `search.executed`,
    `pitch.submitted`, `pitch.accepted`, `pitch.declined`,
    `chat.message_sent`, `review.submitted`, `payment.webhook_confirmed`)
    all land here as `event_type`."""

    __tablename__ = "analytics_events"

    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    # Nullable: some events (e.g. anonymous search) have no authenticated actor.
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    payload: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    __table_args__ = (
        Index("idx_analytics_events_type_created", "event_type", "created_at"),
        Index("idx_analytics_events_actor_created", "actor_id", "created_at"),
    )
