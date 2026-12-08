import uuid

from sqlalchemy import ForeignKey, Index, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDv7PKMixin


class Shortlist(Base, UUIDv7PKMixin, TimestampMixin):
    """Owned end to end by the `shortlists` module (Akash) — a brand
    bookmarking a creator. A1 only lands the table; `POST/DELETE
    /shortlists/creators/{id}` and `GET /shortlists` are built later."""

    __tablename__ = "shortlists"

    brand_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    creator_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("brand_id", "creator_id", name="uq_shortlists_brand_creator"),
        Index("idx_shortlists_brand_id", "brand_id"),
    )
