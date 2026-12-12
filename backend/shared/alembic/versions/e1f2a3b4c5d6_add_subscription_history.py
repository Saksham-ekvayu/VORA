"""add subscription history to framework assignments

Revision ID: e1f2a3b4c5d6
Revises: c7a4e6f1082b
Create Date: 2026-11-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "e1f2a3b4c5d6"
down_revision: str | Sequence[str] | None = "c7a4e6f1082b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "framework_assignments",
        sa.Column("subscriptionHistory", JSONB(), nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    op.drop_column("framework_assignments", "subscriptionHistory")
