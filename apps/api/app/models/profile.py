import enum
import uuid
from datetime import datetime
from decimal import Decimal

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
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class PlatformEnum(str, enum.Enum):
    INSTAGRAM = "INSTAGRAM"
    FACEBOOK = "FACEBOOK"
    YOUTUBE = "YOUTUBE"
    TIKTOK = "TIKTOK"


class MembershipTier(str, enum.Enum):
    FREE = "FREE"
    CREATOR_MONTHLY = "CREATOR_MONTHLY"
    BRAND_MONTHLY = "BRAND_MONTHLY"
    BRAND_PREMIUM = "BRAND_PREMIUM"


class Profile(Base, TimestampMixin):
    __tablename__ = "profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    # unique=True/index=True dropped — 001_initial_schema already created
    # the named "uq_profiles_handle" constraint; see UniqueConstraint below.
    handle: Mapped[str] = mapped_column(String(80), nullable=False)
    niche: Mapped[str] = mapped_column(String(60), nullable=False)
    platform: Mapped[PlatformEnum] = mapped_column(
        Enum(PlatformEnum, native_enum=False, create_constraint=True, length=50), nullable=False
    )
    followers_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rate_or_budget_bdt: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    portfolio_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    past_work: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # A1 additions
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    engagement_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Monetization fields
    membership_tier: Mapped[MembershipTier] = mapped_column(
        Enum(MembershipTier, native_enum=False, create_constraint=True, length=50),
        default=MembershipTier.FREE,
        nullable=False,
    )
    membership_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    featured_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Review Aggregates
    avg_rating: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), default=Decimal("0.00"), nullable=False
    )
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    user = relationship("User", back_populates="profile")

    __table_args__ = (
        UniqueConstraint("handle", name="uq_profiles_handle"),
        CheckConstraint("followers_count >= 0", name="check_positive_followers"),
        CheckConstraint("rate_or_budget_bdt >= 0", name="check_positive_rate"),
        Index(
            "idx_profiles_discovery",
            "niche",
            "platform",
            "rate_or_budget_bdt",
            followers_count.desc(),
        ),
        # GIN trigram indexes (A1) back pg_trgm fuzzy `q` search in
        # `GET /creators` (A3) on both the display name and the handle.
        Index(
            "idx_profiles_display_name_trgm",
            "display_name",
            postgresql_using="gin",
            postgresql_ops={"display_name": "gin_trgm_ops"},
        ),
        Index(
            "idx_profiles_handle_trgm",
            "handle",
            postgresql_using="gin",
            postgresql_ops={"handle": "gin_trgm_ops"},
        ),
    )
