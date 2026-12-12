"""`notifications` table — owning service: notification-service."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, Index, String, Text, and_, column, table
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.database import Base
from vora_shared.ids import new_id

_NOTIFICATIONS_TABLE = table("notifications", column("dedupeKey"))


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_recipient_created", "recipientUserId", "createdAt"),
        Index("ix_notifications_recipient_read_created", "recipientUserId", "readAt", "createdAt"),
        Index(
            "uq_notifications_recipient_dedupe",
            "recipientUserId",
            "dedupeKey",
            unique=True,
            postgresql_where=_NOTIFICATIONS_TABLE.c.dedupeKey.is_not(None),
            sqlite_where=and_(_NOTIFICATIONS_TABLE.c.dedupeKey.is_not(None)),
        ),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    tenantId: Mapped[str | None] = mapped_column(String, nullable=True)
    recipientUserId: Mapped[str] = mapped_column(String(24), nullable=False)
    eventType: Mapped[str] = mapped_column(String(100), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    targetPath: Mapped[str | None] = mapped_column(Text, nullable=True)
    dedupeKey: Mapped[str | None] = mapped_column(String(200), nullable=True)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    readAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
