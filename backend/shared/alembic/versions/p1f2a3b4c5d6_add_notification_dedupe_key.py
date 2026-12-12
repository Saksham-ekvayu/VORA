"""add_notification_dedupe_key

Revision ID: p1f2a3b4c5d6
Revises: fc8a403ef8f1
Create Date: 2026-12-08 10:50:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "p1f2a3b4c5d6"
down_revision: str | Sequence[str] | None = "fc8a403ef8f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add optional dedupeKey column and partial unique index on notifications."""
    op.add_column("notifications", sa.Column("dedupeKey", sa.String(length=200), nullable=True))
    notifications_table = sa.table("notifications", sa.column("dedupeKey"))
    op.create_index(
        "uq_notifications_recipient_dedupe",
        "notifications",
        ["recipientUserId", "dedupeKey"],
        unique=True,
        postgresql_where=notifications_table.c.dedupeKey.is_not(None),
        sqlite_where=sa.and_(notifications_table.c.dedupeKey.is_not(None)),
    )


def downgrade() -> None:
    """Drop partial unique index and dedupeKey column from notifications."""
    op.drop_index("uq_notifications_recipient_dedupe", table_name="notifications")
    op.drop_column("notifications", "dedupeKey")
