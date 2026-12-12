"""add subscription period to framework assignments

Revision ID: 92c4a8d1e7b3
Revises: 175574daaf26
Create Date: 2026-11-23
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "92c4a8d1e7b3"
down_revision: str | Sequence[str] | None = "175574daaf26"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "framework_assignments", sa.Column("subscriptionStartsAt", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "framework_assignments", sa.Column("subscriptionEndsAt", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "framework_assignments",
        sa.Column("subscriptionStatus", sa.String(), server_default="active", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("framework_assignments", "subscriptionStatus")
    op.drop_column("framework_assignments", "subscriptionEndsAt")
    op.drop_column("framework_assignments", "subscriptionStartsAt")
