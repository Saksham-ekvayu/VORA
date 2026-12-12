"""Create persistent in-app notifications.

Revision ID: c7a6f1d2e903
Revises: b7d91e5a4c20
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c7a6f1d2e903"
down_revision: str | Sequence[str] | None = "b7d91e5a4c20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", sa.String(length=24), nullable=False),
        sa.Column("tenantId", sa.String(), nullable=True),
        sa.Column("recipientUserId", sa.String(length=24), nullable=False),
        sa.Column("eventType", sa.String(length=100), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("targetPath", sa.Text(), nullable=True),
        sa.Column("createdAt", sa.DateTime(timezone=True), nullable=False),
        sa.Column("readAt", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_notifications_recipient_created",
        "notifications",
        ["recipientUserId", "createdAt"],
    )
    op.create_index(
        "ix_notifications_recipient_read_created",
        "notifications",
        ["recipientUserId", "readAt", "createdAt"],
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_recipient_read_created", table_name="notifications")
    op.drop_index("ix_notifications_recipient_created", table_name="notifications")
    op.drop_table("notifications")
