"""Refactored helpers"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Select

FULLY_IMPLEMENTED = "fully implemented"

IMPLEMENTED = "implemented"

COMPLIANT = "compliant"

PASSED = "passed"


def to_naive_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value


def to_aware_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def apply_date_filters(
    stmt: Select,
    model: type,
    start_date: datetime | None,
    end_date: datetime | None,
) -> Select:
    start = to_aware_utc(start_date)  # type: ignore
    end = to_aware_utc(end_date)
    created_at = model.createdAt  # type: ignore
    if start is not None:
        stmt = stmt.where(created_at >= start)
    if end is not None:
        stmt = stmt.where(created_at <= end)
    return stmt
