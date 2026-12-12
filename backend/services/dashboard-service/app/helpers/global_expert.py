"""Helpers for global-expert dashboard analytics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from vora_shared.data_format import utcnow
from vora_shared.models import FrameworkAccess, FrameworkCategory, User
from vora_shared.models.framework import Framework

from app.helpers.common import to_aware_utc


@dataclass(frozen=True)
class GlobalExpertDashboardSources:
    frameworks: list[Framework]
    access_records: list[FrameworkAccess]
    total_categories: int
    users_by_id: dict


async def build_global_expert_dashboard_data(
    session, user_id: str, start_date: str | None, end_date: str | None
) -> dict:
    sources = await _load_global_expert_dashboard_sources(session, user_id, start_date, end_date)
    total_uploads = len(sources.frameworks)
    approved_uploads = sum(1 for framework in sources.frameworks if approval_status(framework) == "approved")
    approval_progress = round((approved_uploads / total_uploads) * 100) if total_uploads else 0
    return {
        "stats": {
            "totalCategories": sources.total_categories,
            "totalUploads": total_uploads,
            "approvedUploads": approved_uploads,
            "approvalProgress": approval_progress,
        },
        "uploadTrend": generate_upload_trend(sources.frameworks, start_date, end_date),
        "accessStatus": build_access_status_counts(sources.access_records),
        "recentUploads": format_recent_uploads(sources.frameworks, sources.users_by_id),
        "approvedFrameworks": format_approved_frameworks(sources.frameworks, sources.users_by_id),
    }


async def _load_global_expert_dashboard_sources(
    session, user_id: str, start_date: str | None, end_date: str | None
) -> GlobalExpertDashboardSources:
    framework_statement = apply_iso_date_filter(
        select(Framework).where(Framework.uploadedBy == user_id), Framework, start_date, end_date
    )
    frameworks = list((await session.execute(framework_statement)).scalars().all())
    access_statement = apply_iso_date_filter(
        select(FrameworkAccess).where(FrameworkAccess.expertId == user_id),
        FrameworkAccess,
        start_date,
        end_date,
    )
    access_records = list((await session.execute(access_statement)).scalars().all())
    total_categories = (
        await session.execute(select(func.count()).select_from(FrameworkCategory))
    ).scalar_one()

    user_ids = {framework.uploadedBy for framework in frameworks}
    for framework in frameworks:
        if approver_id := approval_by(framework):
            user_ids.add(approver_id)
    users_by_id = {}
    if user_ids:
        users = (await session.execute(select(User).where(User.id.in_(list(user_ids))))).scalars().all()
        users_by_id = {user.id: user for user in users}
    return GlobalExpertDashboardSources(frameworks, access_records, total_categories, users_by_id)


MONTH_NAMES = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]


def _get_approval_field(fw: Framework, field: str) -> str | None:
    """Get a field from the approval object safely."""
    approval = fw.approval or {}
    if isinstance(approval, dict):
        return approval.get(field)
    return getattr(approval, field, None)


def approval_status(fw: Framework) -> str | None:
    return _get_approval_field(fw, "status")


def approval_by(fw: Framework) -> str | None:
    return _get_approval_field(fw, "by")


def approval_date(fw: Framework):
    return _get_approval_field(fw, "date")


def apply_iso_date_filter(stmt, model, start_date: str | None, end_date: str | None):
    if start_date:
        stmt = stmt.where(model.createdAt >= datetime.fromisoformat(start_date))
    if end_date:
        stmt = stmt.where(model.createdAt <= datetime.fromisoformat(end_date))
    return stmt


def _title_case(value: str | None) -> str:
    if not value:
        return "Pending"
    return value[0].upper() + value[1:].lower()


def _fmt_date(value) -> str:
    if not value:
        return ""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return value
    if not hasattr(value, "strftime"):
        return str(value)
    return f"{MONTH_NAMES[value.month - 1]} {value.day}, {value.year}"


def _subtract_months(d: datetime, months: int) -> datetime:
    total = d.year * 12 + (d.month - 1) - months
    year, month = divmod(total, 12)
    return datetime(year, month + 1, 1, tzinfo=UTC)


def _add_month(d: datetime) -> datetime:
    if d.month == 12:
        return datetime(d.year + 1, 1, 1, tzinfo=UTC)
    return datetime(d.year, d.month + 1, 1, tzinfo=UTC)


def _aware(dt: datetime) -> datetime:
    aware = to_aware_utc(dt)
    assert aware is not None
    return aware


def _daily_upload_trend(frameworks: list[Framework], trend_start_aware: datetime, delta: int) -> list[dict]:
    result = []
    start_day = trend_start_aware.date()
    for i in range(delta + 1):
        current_day = start_day + timedelta(days=i)
        uploads = sum(1 for fw in frameworks if fw.createdAt and _aware(fw.createdAt).date() == current_day)
        result.append({"month": current_day.strftime("%Y-%m-%d"), "uploads": uploads})
    return result


def _build_month_range(trend_start_aware: datetime, trend_end_aware: datetime) -> list[datetime]:
    start_month = datetime(trend_start_aware.year, trend_start_aware.month, 1, tzinfo=UTC)
    end_month = datetime(trend_end_aware.year, trend_end_aware.month, 1, tzinfo=UTC)
    months = []
    cursor = start_month
    while cursor <= end_month:
        months.append(cursor)
        cursor = _add_month(cursor)
    return months


def _monthly_upload_trend(
    frameworks: list[Framework], trend_start_aware: datetime, trend_end_aware: datetime
) -> list[dict]:
    months = _build_month_range(trend_start_aware, trend_end_aware)
    include_year = len(months) > 12
    result = []
    for month_date in months:
        month_start = datetime(month_date.year, month_date.month, 1, tzinfo=UTC)
        month_end = _add_month(month_start)
        uploads = sum(
            1 for fw in frameworks if fw.createdAt and month_start <= _aware(fw.createdAt) < month_end
        )
        month_name = MONTH_NAMES[month_date.month - 1]
        label = f"{month_name} {month_date.year}" if include_year else month_name
        result.append({"month": label, "uploads": uploads})
    return result


def generate_upload_trend(
    frameworks: list[Framework], start_date: str | None, end_date: str | None
) -> list[dict]:
    normalized_end = end_date.replace("Z", "+00:00") if end_date else None
    normalized_start = start_date.replace("Z", "+00:00") if start_date else None

    trend_end = datetime.fromisoformat(normalized_end) if normalized_end else utcnow().replace(tzinfo=None)
    trend_start = (
        datetime.fromisoformat(normalized_start) if normalized_start else _subtract_months(trend_end, 5)
    )

    trend_start_aware = _aware(trend_start)
    trend_end_aware = _aware(trend_end)
    delta = (trend_end_aware.date() - trend_start_aware.date()).days

    if delta <= 31:
        return _daily_upload_trend(frameworks, trend_start_aware, delta)
    return _monthly_upload_trend(frameworks, trend_start_aware, trend_end_aware)


def build_access_status_counts(access_records: list) -> dict:
    counts = {"approved": 0, "pending": 0, "rejected": 0, "revoked": 0}
    for record in access_records:
        status = record.status or "pending"
        if status in counts:
            counts[status] += 1
    return counts


def format_recent_uploads(frameworks: list[Framework], users_by_id: dict) -> list[dict]:
    sorted_fw = sorted(
        frameworks,
        key=lambda f: f.createdAt or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    )[:5]
    return [
        {
            "id": str(fw.id) if fw and getattr(fw, "id", None) else None,
            "frameworkName": fw.frameworkName,
            "frameworkCode": fw.frameworkCode or "",
            "frameworkVersion": fw.frameworkVersion or "",
            "uploadedBy": (
                users_by_id.get(fw.uploadedBy).name if users_by_id.get(fw.uploadedBy) else "Unknown"  # type: ignore
            ),
            "date": _fmt_date(fw.createdAt),
            "status": _title_case(approval_status(fw)),
        }
        for fw in sorted_fw
    ]


def _get_approval_sort_key(f: Framework):
    date_val = approval_date(f) or f.updatedAt
    if isinstance(date_val, str):
        try:
            date_val = datetime.fromisoformat(date_val)
        except ValueError:
            date_val = datetime.min.replace(tzinfo=UTC)
    if date_val is None:
        date_val = datetime.min.replace(tzinfo=UTC)
    if getattr(date_val, "tzinfo", None) is None:
        date_val = date_val.replace(tzinfo=UTC)
    return date_val


def _get_approver_name(fw: Framework, users_by_id: dict) -> str:
    approver_id = approval_by(fw)
    if approver_id and users_by_id.get(approver_id):
        return users_by_id[approver_id].name
    return "Unknown"


def format_approved_frameworks(frameworks: list[Framework], users_by_id: dict) -> list[dict]:
    """Format the 5 most recently approved frameworks for the dashboard."""
    approved = [fw for fw in frameworks if approval_status(fw) == "approved"]
    approved.sort(key=_get_approval_sort_key, reverse=True)
    return [
        {
            "id": str(fw.id) if fw and getattr(fw, "id", None) else None,
            "frameworkName": fw.frameworkName,
            "frameworkCode": fw.frameworkCode or "",
            "frameworkVersion": fw.frameworkVersion or "",
            "approvedBy": _get_approver_name(fw, users_by_id),
            "date": _fmt_date(approval_date(fw) or fw.updatedAt),
            "status": "Approved",
        }
        for fw in approved[:5]
    ]
