"""002_prototype_alignment

Revision ID: c0a78a9244e4
Revises: 001_initial_schema
Create Date: 2026-12-04 15:32:06.648838

Expand/contract policy for this and every future migration (TRD §15's
zero-downtime claim is only true if this is followed): add a column
nullable first, backfill it, then enforce NOT NULL in a *later*
migration — unless the new column carries a `server_default`, in which
case Postgres 11+ applies it as a metadata-only change and a single step
is safe. Never rename a column or table in place; add the new one,
backfill, drop the old one in a later migration. Every NOT NULL column
added below carries a `server_default` for exactly this reason.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c0a78a9244e4"
down_revision: str | None = "001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # pg_trgm backs the GIN trigram indexes below (fuzzy creator/brand/
    # campaign search, A3). Created here rather than relying on
    # docker/postgres/init-extensions.sql, which does not run in CI
    # service containers or on Neon — so those indexes would fail
    # everywhere but one laptop.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # -------------------------------------------------------------------
    # New tables
    # -------------------------------------------------------------------
    op.create_table(
        "analytics_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_analytics_events_type_created", "analytics_events", ["event_type", "created_at"]
    )
    op.create_index(
        "idx_analytics_events_actor_created", "analytics_events", ["actor_id", "created_at"]
    )

    op.create_table(
        "brand_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("brand_name", sa.String(length=120), nullable=False),
        sa.Column("industry", sa.String(length=60), nullable=False),
        sa.Column("website_url", sa.String(length=500), nullable=True),
        sa.Column("budget_min_bdt", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("budget_max_bdt", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("past_campaigns", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("logo_url", sa.String(length=500), nullable=True),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("membership_tier", sa.String(length=50), nullable=False, server_default="FREE"),
        sa.Column("membership_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("featured_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "avg_rating", sa.Numeric(precision=3, scale=2), nullable=False, server_default="0.00"
        ),
        sa.Column("review_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("budget_min_bdt >= 0", name="check_positive_budget_min"),
        sa.CheckConstraint("budget_max_bdt >= budget_min_bdt", name="check_budget_max_gte_min"),
        sa.ForeignKeyConstraint(["id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_check_constraint(
        "membershiptier",
        "brand_profiles",
        "membership_tier IN ('FREE', 'CREATOR_MONTHLY', 'BRAND_MONTHLY', 'BRAND_PREMIUM')",
    )
    op.create_index(
        "idx_brand_profiles_name_trgm",
        "brand_profiles",
        ["brand_name"],
        postgresql_using="gin",
        postgresql_ops={"brand_name": "gin_trgm_ops"},
    )

    op.create_table(
        "shortlists",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("brand_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("creator_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["brand_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["creator_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("brand_id", "creator_id", name="uq_shortlists_brand_creator"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_shortlists_brand_id", "shortlists", ["brand_id"])

    op.create_table(
        "user_blocks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("blocker_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("blocked_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("blocker_id <> blocked_id", name="check_no_self_block"),
        sa.ForeignKeyConstraint(["blocker_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["blocked_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("blocker_id", "blocked_id", name="uq_user_blocks_pair"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "disputes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("raised_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("context_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="OPEN"),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("resolved_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["raised_by_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_check_constraint(
        "disputestatus", "disputes", "status IN ('OPEN', 'RESOLVED', 'DISMISSED')"
    )
    op.create_index("idx_disputes_application_id", "disputes", ["application_id"])
    op.create_index("idx_disputes_status_created", "disputes", ["status", "created_at"])

    # -------------------------------------------------------------------
    # applications
    # -------------------------------------------------------------------
    op.add_column("applications", sa.Column("screening_answer", sa.Text(), nullable=True))
    op.add_column("applications", sa.Column("proof_url", sa.String(length=500), nullable=True))
    op.add_column(
        "applications",
        sa.Column(
            "deliverable_status",
            sa.String(length=50),
            nullable=False,
            server_default="IN_PROGRESS",
        ),
    )
    op.add_column(
        "applications",
        sa.Column("revision_notes", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.create_check_constraint(
        "deliverablestatus",
        "applications",
        "deliverable_status IN ('IN_PROGRESS', 'SUBMITTED', 'REVISION_REQUESTED', 'APPROVED')",
    )
    # Repair the 001 drift: applications.status was a bare VARCHAR with no
    # CHECK, while the model has always declared Enum(native_enum=False).
    op.create_check_constraint(
        "applicationstatus",
        "applications",
        "status IN ('PENDING', 'ACCEPTED', 'DECLINED', 'WITHDRAWN')",
    )

    # -------------------------------------------------------------------
    # audit_logs — drift repair: no standalone actor_id index existed.
    # -------------------------------------------------------------------
    op.create_index("idx_audit_logs_actor_id", "audit_logs", ["actor_id"])

    # -------------------------------------------------------------------
    # campaigns
    # -------------------------------------------------------------------
    op.add_column("campaigns", sa.Column("deadline", sa.Date(), nullable=True))
    op.add_column("campaigns", sa.Column("content_format", sa.String(length=60), nullable=True))
    op.add_column("campaigns", sa.Column("objective", sa.Text(), nullable=True))
    op.add_column(
        "campaigns", sa.Column("dos", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )
    op.add_column(
        "campaigns", sa.Column("donts", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )
    op.add_column(
        "campaigns",
        sa.Column("reference_links", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("campaigns", sa.Column("screening_question", sa.Text(), nullable=True))
    op.create_check_constraint(
        "campaigntype", "campaigns", "campaign_type IN ('PAID_PROMO', 'PR_BARTER', 'UGC')"
    )
    op.create_check_constraint(
        "campaignstatus",
        "campaigns",
        "status IN ('OPEN', 'PAUSED', 'CLOSED', 'COMPLETED')",
    )
    op.create_check_constraint(
        "platformenum_campaigns",
        "campaigns",
        "platform IN ('INSTAGRAM', 'FACEBOOK', 'YOUTUBE', 'TIKTOK')",
    )
    # idx_campaigns_search drift repair: featured_until DESC NULLS LAST
    # was missing — exactly the term the featured-pinning query needs.
    op.drop_index("idx_campaigns_search", table_name="campaigns")
    op.create_index(
        "idx_campaigns_search",
        "campaigns",
        [
            "status",
            "category",
            "platform",
            sa.literal_column("featured_until DESC NULLS LAST"),
            sa.literal_column("budget_bdt DESC"),
        ],
    )
    op.create_index(
        "idx_campaigns_title_trgm",
        "campaigns",
        ["title"],
        postgresql_using="gin",
        postgresql_ops={"title": "gin_trgm_ops"},
    )

    # -------------------------------------------------------------------
    # messages — drift repair: sender_id/created_at had no index.
    # -------------------------------------------------------------------
    op.create_index("ix_messages_sender_id", "messages", ["sender_id"])
    op.create_index("ix_messages_created_at", "messages", ["created_at"])

    # -------------------------------------------------------------------
    # payments
    # -------------------------------------------------------------------
    op.add_column(
        "payments",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_check_constraint(
        "paymentkind",
        "payments",
        "kind IN ('MEMBERSHIP', 'BOOST_PROFILE', 'BOOST_CAMPAIGN', 'SPONSORED_BANNER', "
        "'VERIFIED_BADGE', 'LEAD_FEE', 'DEAL_COMMISSION')",
    )
    op.create_check_constraint(
        "paymentstatus",
        "payments",
        "status IN ('PENDING', 'CONFIRMED', 'REJECTED', 'REFUNDED')",
    )
    # idx_payments_user_status drift repair: created_at had no DESC —
    # a user's payment history should paginate newest-first.
    op.drop_index("idx_payments_user_status", table_name="payments")
    op.create_index(
        "idx_payments_user_status",
        "payments",
        ["user_id", "status", sa.literal_column("created_at DESC")],
    )

    # -------------------------------------------------------------------
    # platform_settings — the remaining PRD §7.3 monetization line items.
    # -------------------------------------------------------------------
    op.add_column(
        "platform_settings",
        sa.Column("profile_boost_bdt", sa.Integer(), nullable=False, server_default="199"),
    )
    op.add_column(
        "platform_settings",
        sa.Column("campaign_boost_bdt", sa.Integer(), nullable=False, server_default="499"),
    )
    op.add_column(
        "platform_settings",
        sa.Column("sponsored_banner_bdt", sa.Integer(), nullable=False, server_default="1499"),
    )
    op.add_column(
        "platform_settings",
        sa.Column("verified_badge_bdt", sa.Integer(), nullable=False, server_default="499"),
    )

    # -------------------------------------------------------------------
    # profiles
    # -------------------------------------------------------------------
    op.add_column("profiles", sa.Column("city", sa.String(length=80), nullable=True))
    op.add_column(
        "profiles",
        sa.Column("engagement_rate", sa.Numeric(precision=5, scale=2), nullable=True),
    )
    op.add_column("profiles", sa.Column("avatar_url", sa.String(length=500), nullable=True))
    # TRD §3's "profile completion within 24h of registration" KPI was
    # unmeasurable without these — 001 never gave `profiles` timestamps.
    op.add_column(
        "profiles",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.add_column(
        "profiles",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_check_constraint(
        "membershiptier_profiles",
        "profiles",
        "membership_tier IN ('FREE', 'CREATOR_MONTHLY', 'BRAND_MONTHLY', 'BRAND_PREMIUM')",
    )
    op.create_check_constraint(
        "platformenum_profiles",
        "profiles",
        "platform IN ('INSTAGRAM', 'FACEBOOK', 'YOUTUBE', 'TIKTOK')",
    )
    op.create_index(
        "idx_profiles_display_name_trgm",
        "profiles",
        ["display_name"],
        postgresql_using="gin",
        postgresql_ops={"display_name": "gin_trgm_ops"},
    )
    op.create_index(
        "idx_profiles_handle_trgm",
        "profiles",
        ["handle"],
        postgresql_using="gin",
        postgresql_ops={"handle": "gin_trgm_ops"},
    )

    # -------------------------------------------------------------------
    # reviews — drift repair: no standalone indexes on the FK columns.
    # -------------------------------------------------------------------
    op.add_column(
        "reviews",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_reviews_application_id", "reviews", ["application_id"])
    op.create_index("ix_reviews_from_user_id", "reviews", ["from_user_id"])
    op.create_index("ix_reviews_to_user_id", "reviews", ["to_user_id"])

    # -------------------------------------------------------------------
    # users — drift repair: role/status were bare VARCHAR with no CHECK.
    # -------------------------------------------------------------------
    op.create_check_constraint("userrole", "users", "role IN ('CREATOR', 'BRAND', 'ADMIN')")
    op.create_check_constraint(
        "userstatus",
        "users",
        "status IN ('ACTIVE', 'SUSPENDED', 'PENDING_VERIFICATION')",
    )


def downgrade() -> None:
    op.drop_constraint("userstatus", "users", type_="check")
    op.drop_constraint("userrole", "users", type_="check")

    op.drop_index("ix_reviews_to_user_id", table_name="reviews")
    op.drop_index("ix_reviews_from_user_id", table_name="reviews")
    op.drop_index("ix_reviews_application_id", table_name="reviews")
    op.drop_column("reviews", "updated_at")

    op.drop_index(
        "idx_profiles_handle_trgm",
        table_name="profiles",
        postgresql_using="gin",
        postgresql_ops={"handle": "gin_trgm_ops"},
    )
    op.drop_index(
        "idx_profiles_display_name_trgm",
        table_name="profiles",
        postgresql_using="gin",
        postgresql_ops={"display_name": "gin_trgm_ops"},
    )
    op.drop_constraint("platformenum_profiles", "profiles", type_="check")
    op.drop_constraint("membershiptier_profiles", "profiles", type_="check")
    op.drop_column("profiles", "updated_at")
    op.drop_column("profiles", "created_at")
    op.drop_column("profiles", "avatar_url")
    op.drop_column("profiles", "engagement_rate")
    op.drop_column("profiles", "city")

    op.drop_column("platform_settings", "verified_badge_bdt")
    op.drop_column("platform_settings", "sponsored_banner_bdt")
    op.drop_column("platform_settings", "campaign_boost_bdt")
    op.drop_column("platform_settings", "profile_boost_bdt")

    op.drop_index("idx_payments_user_status", table_name="payments")
    op.create_index("idx_payments_user_status", "payments", ["user_id", "status", "created_at"])
    op.drop_constraint("paymentstatus", "payments", type_="check")
    op.drop_constraint("paymentkind", "payments", type_="check")
    op.drop_column("payments", "updated_at")

    op.drop_index("ix_messages_created_at", table_name="messages")
    op.drop_index("ix_messages_sender_id", table_name="messages")

    op.drop_index(
        "idx_campaigns_title_trgm",
        table_name="campaigns",
        postgresql_using="gin",
        postgresql_ops={"title": "gin_trgm_ops"},
    )
    op.drop_index("idx_campaigns_search", table_name="campaigns")
    op.create_index(
        "idx_campaigns_search",
        "campaigns",
        ["status", "category", "platform", sa.literal_column("budget_bdt DESC")],
    )
    op.drop_constraint("platformenum_campaigns", "campaigns", type_="check")
    op.drop_constraint("campaignstatus", "campaigns", type_="check")
    op.drop_constraint("campaigntype", "campaigns", type_="check")
    op.drop_column("campaigns", "screening_question")
    op.drop_column("campaigns", "reference_links")
    op.drop_column("campaigns", "donts")
    op.drop_column("campaigns", "dos")
    op.drop_column("campaigns", "objective")
    op.drop_column("campaigns", "content_format")
    op.drop_column("campaigns", "deadline")

    op.drop_index("idx_audit_logs_actor_id", table_name="audit_logs")

    op.drop_constraint("applicationstatus", "applications", type_="check")
    op.drop_constraint("deliverablestatus", "applications", type_="check")
    op.drop_column("applications", "revision_notes")
    op.drop_column("applications", "deliverable_status")
    op.drop_column("applications", "proof_url")
    op.drop_column("applications", "screening_answer")

    op.drop_index("idx_disputes_status_created", table_name="disputes")
    op.drop_index("idx_disputes_application_id", table_name="disputes")
    op.drop_table("disputes")

    op.drop_table("user_blocks")

    op.drop_index("idx_shortlists_brand_id", table_name="shortlists")
    op.drop_table("shortlists")

    op.drop_index(
        "idx_brand_profiles_name_trgm",
        table_name="brand_profiles",
        postgresql_using="gin",
        postgresql_ops={"brand_name": "gin_trgm_ops"},
    )
    op.drop_table("brand_profiles")

    op.drop_index("idx_analytics_events_actor_created", table_name="analytics_events")
    op.drop_index("idx_analytics_events_type_created", table_name="analytics_events")
    op.drop_table("analytics_events")
