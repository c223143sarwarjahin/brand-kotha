"""004_payment_plan_code

Revision ID: d8de10112c08
Revises: fcfb93b57d30
Create Date: 2026-12-07 22:40:00.000000

A7: `payments.plan_code`, nullable with no backfill — `PaymentKind` alone
can't distinguish a creator monthly membership from a brand premium one
(both are `MEMBERSHIP`), so the checkout/webhook flow needs this to know
which tier or boost duration to grant. No existing row predates this.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d8de10112c08"
down_revision: str | None = "fcfb93b57d30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("plan_code", sa.String(length=40), nullable=True))


def downgrade() -> None:
    op.drop_column("payments", "plan_code")
