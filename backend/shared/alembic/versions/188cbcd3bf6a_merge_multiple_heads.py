"""merge multiple heads

Revision ID: 188cbcd3bf6a
Revises: a7d0faf5b0c5
Create Date: 2026-09-25 16:54:13.534733

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "188cbcd3bf6a"
down_revision: str | Sequence[str] | None = "a7d0faf5b0c5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""


def downgrade() -> None:
    """Downgrade schema."""
