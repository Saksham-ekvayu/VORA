"""add mfa pending secret expiry and mfa_rate_limits table

Revision ID: h4a5b6c7d8e9
Revises: g3a4b5c6d7e8
Create Date: 2026-11-27
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "h4a5b6c7d8e9"
down_revision: str | Sequence[str] | None = "g3a4b5c6d7e8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("mfaPendingSecretExpiresAt", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "mfa_rate_limits",
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("windowStart", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updatedAt", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("mfa_rate_limits")
    op.drop_column("users", "mfaPendingSecretExpiresAt")
