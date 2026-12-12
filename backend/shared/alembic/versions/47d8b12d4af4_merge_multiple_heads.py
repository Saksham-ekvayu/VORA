"""merge multiple heads

Revision ID: 47d8b12d4af4
Revises: fb8cda2b3736, n0e1f2a3b4c5
Create Date: 2026-12-07 12:52:23.563990

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "47d8b12d4af4"
down_revision: str | Sequence[str] | None = ("fb8cda2b3736", "n0e1f2a3b4c5")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
