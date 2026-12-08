import uuid
from datetime import UTC, datetime

import uuid6
from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )


class UUIDv7PKMixin:
    # uuid6.uuid7() (A1): a real time-ordered PK, so inserts stay roughly
    # sequential on the primary key's B-tree instead of the random-UUIDv4
    # write amplification this replaces. uuid6.UUID subclasses uuid.UUID,
    # so it's a drop-in default for the same column type.
    # No `index=True` — a primary key already carries its own unique
    # index; a second one on the same column was pure duplication.
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid6.uuid7,
    )
