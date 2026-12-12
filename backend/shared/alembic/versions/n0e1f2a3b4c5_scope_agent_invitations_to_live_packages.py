"""link evidence collector invitations to a live framework package

Revision ID: n0e1f2a3b4c5
Revises: m9d0e1f2a3b4
Create Date: 2026-12-04 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "n0e1f2a3b4c5"
down_revision: str | Sequence[str] | None = "m9d0e1f2a3b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("endpoint_invitations", sa.Column("mergeId", sa.String(length=24), nullable=True))
    op.create_index(
        "ix_endpoint_invitations_merge",
        "endpoint_invitations",
        ["mergeId", "sent_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_endpoint_invitations_merge", table_name="endpoint_invitations")
    op.drop_column("endpoint_invitations", "mergeId")
