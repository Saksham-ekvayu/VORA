"""9f5f3e455bed_add_framework_type_col_in_framework

Revision ID: 4716b20601da
Revises: 806073d9ec3a
Create Date: 2026-10-16 14:53:55.345236

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4716b20601da"
down_revision: str | Sequence[str] | None = "806073d9ec3a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "frameworks",
        sa.Column(
            "frameworkType",
            sa.String(),
            nullable=False,
            server_default="industry",
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("frameworks", "frameworkType")
