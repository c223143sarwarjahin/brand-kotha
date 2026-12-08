import enum
import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDv7PKMixin
from app.models.profile import PlatformEnum


class CampaignType(str, enum.Enum):
    PAID_PROMO = "PAID_PROMO"
    PR_BARTER = "PR_BARTER"
    UGC = "UGC"


class CampaignStatus(str, enum.Enum):
    OPEN = "OPEN"
    PAUSED = "PAUSED"
    CLOSED = "CLOSED"
    COMPLETED = "COMPLETED"


class Campaign(Base, UUIDv7PKMixin, TimestampMixin):
    __tablename__ = "campaigns"

    # unique=True/index=True dropped — see "idx_campaigns_brand_id" below,
    # named to match 001_initial_schema rather than letting SQLAlchemy
    # mint a second, differently-named index for the same column.
    brand_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    platform: Mapped[PlatformEnum] = mapped_column(
        Enum(PlatformEnum, native_enum=False, create_constraint=True, length=50), nullable=False
    )
    budget_bdt: Mapped[int] = mapped_column(Integer, nullable=False)
    deliverables: Mapped[Any] = mapped_column(JSONB, nullable=False, default=list)
    campaign_type: Mapped[CampaignType] = mapped_column(
        Enum(CampaignType, native_enum=False, create_constraint=True, length=50),
        default=CampaignType.PAID_PROMO,
        nullable=False,
    )
    status: Mapped[CampaignStatus] = mapped_column(
        Enum(CampaignStatus, native_enum=False, create_constraint=True, length=50),
        default=CampaignStatus.OPEN,
        nullable=False,
    )
    featured_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # A1 additions — the rich brief fields the prototype's post-campaign
    # builder collects (A4 reads them back verbatim on the brief detail screen).
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    content_format: Mapped[str | None] = mapped_column(String(60), nullable=True)
    objective: Mapped[str | None] = mapped_column(Text, nullable=True)
    dos: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    donts: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    # Named reference_links, not `references` — a reserved SQL word that
    # is a foot-gun in raw SQL, pg_dump output, and BI tooling.
    reference_links: Mapped[Any | None] = mapped_column(JSONB, nullable=True)
    screening_question: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    brand = relationship("User", back_populates="campaigns")
    applications = relationship(
        "Application", back_populates="campaign", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("budget_bdt >= 0", name="check_positive_budget"),
        Index("idx_campaigns_brand_id", "brand_id"),
        # featured_until DESC NULLS LAST is the term the featured-pinning
        # query needs — it was missing from the original index.
        Index(
            "idx_campaigns_search",
            "status",
            "category",
            "platform",
            featured_until.desc().nulls_last(),
            budget_bdt.desc(),
        ),
        Index(
            "idx_campaigns_title_trgm",
            "title",
            postgresql_using="gin",
            postgresql_ops={"title": "gin_trgm_ops"},
        ),
    )
