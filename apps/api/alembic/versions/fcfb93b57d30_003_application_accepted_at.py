"""003_application_accepted_at

Revision ID: fcfb93b57d30
Revises: c0a78a9244e4
Create Date: 2026-12-07 22:15:45.209217

A5: `applications.accepted_at`, nullable with no backfill needed — every
existing row predates the accept-workflow column entirely, and `NULL`
there simply means "never went through `PATCH /pitches/{id}/status`",
which is already true for every row that currently exists.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "fcfb93b57d30"
down_revision: str | None = "c0a78a9244e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "applications", sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("applications", "accepted_at")
