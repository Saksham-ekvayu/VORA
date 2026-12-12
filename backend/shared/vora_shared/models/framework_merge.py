"""`framework_merges` table — stores merged controls for a framework.

When multiple files are merged, the canonical merged controls are stored here.
Each framework can have multiple merges (one per unique set of file combinations).
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, Index, String, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.database import Base
from vora_shared.ids import new_id

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class FrameworkMerge(Base):
    """Stores merged controls for a framework (canonical)."""

    __tablename__ = "framework_merges"
    __table_args__ = (Index("ix_framework_merges_created", "createdAt"),)

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    mergeHashes: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    controls: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


async def find_merge_by_hashes(session: Any, file_hashes: list[str]) -> FrameworkMerge | None:
    """Find a canonical FrameworkMerge matching the exact set of file hashes."""
    if not file_hashes:
        return None
    sorted_hashes = sorted(set(file_hashes))

    # 1. Exact match on sorted_hashes
    try:
        stmt = (
            select(FrameworkMerge)
            .where(FrameworkMerge.mergeHashes == sorted_hashes)
            .order_by(FrameworkMerge.createdAt.desc())
        )
        merge = (await session.execute(stmt)).scalars().first()
        if merge and (merge.controls or {}).get("status") == "merged":
            return merge
    except SQLAlchemyError as exc:
        logger.debug("[MERGE-LOOKUP] Exact match query error: %s", exc)

    # 2. JSONB containment match for records where hashes were stored in different order
    try:
        stmt = (
            select(FrameworkMerge)
            .where(
                FrameworkMerge.mergeHashes.contains(sorted_hashes),
                func.jsonb_array_length(FrameworkMerge.mergeHashes) == len(sorted_hashes),
            )
            .order_by(FrameworkMerge.createdAt.desc())
        )
        merge = (await session.execute(stmt)).scalars().first()
        if merge and (merge.controls or {}).get("status") == "merged":
            return merge
    except SQLAlchemyError as exc:
        logger.debug("[MERGE-LOOKUP] JSONB containment query error: %s", exc)

    return None
