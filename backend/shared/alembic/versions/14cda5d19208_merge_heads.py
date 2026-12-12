"""merge heads

Revision ID: 14cda5d19208
Revises: 24f6a1e4468c, 720b156c4e44
Create Date: 2026-09-25 15:55:11.400911

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "14cda5d19208"
down_revision: str | Sequence[str] | None = ("24f6a1e4468c", "720b156c4e44")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""


def downgrade() -> None:
    """Downgrade schema."""
