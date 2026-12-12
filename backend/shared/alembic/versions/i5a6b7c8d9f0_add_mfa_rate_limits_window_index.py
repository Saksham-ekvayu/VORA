"""add index on mfa_rate_limits.windowStart for bounded cleanup

Revision ID: i5a6b7c8d9f0
Revises: h4a5b6c7d8e9
Create Date: 2026-11-27
"""

from collections.abc import Sequence

from alembic import op

revision: str = "i5a6b7c8d9f0"
down_revision: str | Sequence[str] | None = "h4a5b6c7d8e9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_mfa_rate_limits_window_start", "mfa_rate_limits", ["windowStart"])


def downgrade() -> None:
    op.drop_index("ix_mfa_rate_limits_window_start", table_name="mfa_rate_limits")
