"""add packageVersion to deployment_documents

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-11-26
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f2a3b4c5d6e7"
down_revision: str | Sequence[str] | None = "e1f2a3b4c5d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "deployment_documents",
        sa.Column("packageVersion", sa.String(), nullable=True),
    )
    op.execute(
        "UPDATE deployment_documents SET \"packageVersion\" = document->>'fileVersion' "
        "WHERE \"packageVersion\" IS NULL AND document ? 'fileVersion'"
    )


def downgrade() -> None:
    op.drop_column("deployment_documents", "packageVersion")
