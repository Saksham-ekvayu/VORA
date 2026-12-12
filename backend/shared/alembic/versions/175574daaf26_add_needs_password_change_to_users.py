"""add_needs_password_change_to_users

Revision ID: 175574daaf26
Revises: 1c8ad97f54ae
Create Date: 2026-11-19 12:40:16.514305

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "175574daaf26"
down_revision: str | Sequence[str] | None = "1c8ad97f54ae"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "users",
        sa.Column("needsPasswordChange", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("users", "needsPasswordChange")
