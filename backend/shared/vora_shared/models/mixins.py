"""Shared SQLAlchemy column mixins preserving exact column names, types, and defaults."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.data_format import utcnow


class SoftDeleteTimestampMixin:
    """Common soft-delete audit columns and UTC created/updated timestamps."""

    isDeleted: Mapped[bool] = mapped_column(  # NOSONAR
        Boolean, nullable=False, default=False, server_default=false(), index=False
    )
    deletedAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # NOSONAR
    deletedBy: Mapped[str | None] = mapped_column(String(24), nullable=True)  # NOSONAR
    deletionReason: Mapped[str | None] = mapped_column(Text, nullable=True)  # NOSONAR
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)  # NOSONAR
    updatedAt: Mapped[datetime] = mapped_column(  # NOSONAR
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
