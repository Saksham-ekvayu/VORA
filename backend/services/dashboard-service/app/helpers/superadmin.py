"""Refactored helpers"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from vora_shared.database import session_scope
from vora_shared.models import (
    DeploymentFramework,
    Framework,
    FrameworkAccess,
    FrameworkAssignment,
    FrameworkCategory,
    Organization,
    User,
)
from vora_shared.roles import (
    ROLE_GLOBAL_EXPERT,
    ROLE_ORG_ADMIN,
    ROLE_SUPERADMIN,
)

from app.helpers.common import apply_date_filters, to_aware_utc


async def build_admin_dashboard_data(
    user_id: str, start_date: datetime | None, end_date: datetime | None
) -> dict[str, Any]:
    async with session_scope() as session:
        user_statement = select(User).where(User.id != user_id)
        user_statement = apply_date_filters(user_statement, User, start_date, end_date)
        users = list((await session.execute(user_statement)).scalars().all())

        organization_statement = apply_date_filters(select(Organization), Organization, start_date, end_date)
        organizations = list((await session.execute(organization_statement)).scalars().all())

    model_counts = await get_model_counts(start_date, end_date)
    stats = {
        "totalUsers": len(users),
        "totalOrganizations": model_counts["totalOrganizations"],
        "totalFrameworks": model_counts["totalFrameworks"],
        "totalDeploymentFrameworks": model_counts["totalDeploymentFrameworks"],
        "totalFrameworkCategories": model_counts["totalFrameworkCategories"],
        "totalApprovedFrameworkAccess": model_counts["totalApprovedFrameworkAccess"],
        "totalAssignedFrameworks": model_counts["totalAssignedFrameworks"],
        "usersByRole": calculate_role_stats(users),
    }

    chart_end_date = end_date or utcnow().replace(tzinfo=None)
    chart_start_date = start_date or (chart_end_date - timedelta(days=29))
    chart_labels = generate_chart_labels(chart_start_date, chart_end_date)
    chart_users = filter_array_by_date(users, chart_start_date, chart_end_date)
    chart_data = populate_chart_data(chart_users, chart_labels)
    return build_response_data(
        stats,
        chart_labels,
        chart_data,
        format_recent_users(users),
        organizations,
    )


def utcnow() -> datetime:
    return datetime.now(UTC)


def filter_array_by_date(
    data: list[Any], start_date: datetime | None, end_date: datetime | None
) -> list[Any]:
    if not start_date and not end_date:
        return data

    start = to_aware_utc(start_date)
    end = to_aware_utc(end_date)

    def in_range(item: Any) -> bool:
        item_date = item.createdAt
        if item_date is None:
            return False  # type: ignore
        item_date = to_aware_utc(item_date)
        if start and item_date < start:  # type: ignore
            return False
        return not (end and item_date > end)  # type: ignore

    return [item for item in data if in_range(item)]


async def _count_model(model: type, start_date: datetime | None, end_date: datetime | None, **extra) -> int:
    async with session_scope() as session:
        stmt = select(func.count()).select_from(model)
        stmt = apply_date_filters(stmt, model, start_date, end_date)
        for key, value in extra.items():
            stmt = stmt.where(getattr(model, key) == value)
        return (await session.execute(stmt)).scalar_one()


async def get_model_counts(start_date: datetime | None, end_date: datetime | None) -> dict[str, int]:
    (
        total_frameworks,
        total_deployment_frameworks,
        total_framework_categories,
        total_approved_framework_access,
        total_assigned_frameworks,
        total_organizations,
    ) = await asyncio.gather(
        _count_model(Framework, start_date, end_date),
        _count_model(DeploymentFramework, start_date, end_date),
        _count_model(FrameworkCategory, start_date, end_date),
        _count_model(FrameworkAccess, start_date, end_date, status="approved"),
        _count_model(FrameworkAssignment, start_date, end_date, status="assigned"),
        _count_model(Organization, start_date, end_date),
    )

    return {
        "totalFrameworks": total_frameworks,
        "totalDeploymentFrameworks": total_deployment_frameworks,
        "totalFrameworkCategories": total_framework_categories,
        "totalApprovedFrameworkAccess": total_approved_framework_access,
        "totalAssignedFrameworks": total_assigned_frameworks,
        "totalOrganizations": total_organizations,
    }


def calculate_role_stats(all_users: list[User]) -> dict[str, int]:

    role_stats: dict[str, int] = {
        ROLE_SUPERADMIN: 0,
        ROLE_ORG_ADMIN: 0,
        ROLE_GLOBAL_EXPERT: 0,
        "user": 0,
    }
    for user in all_users:
        role_stats[user.role] = role_stats.get(user.role, 0) + 1
    return role_stats


def format_recent_users(all_users: list[User]) -> list[dict[str, Any]]:
    sorted_by_date = sorted(
        all_users,
        key=lambda u: u.createdAt or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    )
    return [
        {
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "avatar": user.avatar,
            "createdAt": user.createdAt,
        }
        for user in sorted_by_date[:5]
    ]


def generate_chart_labels(start_date: datetime | None = None, end_date: datetime | None = None) -> list[str]:
    end = end_date or utcnow()
    start = start_date or (end - timedelta(days=29))

    start_aware = to_aware_utc(start)
    end_aware = to_aware_utc(end)

    if not start_aware or not end_aware:
        return []

    delta = (end_aware.date() - start_aware.date()).days
    if delta < 0:
        return []

    return [(start_aware + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(delta + 1)]


def initialize_chart_data(chart_labels: list[str]) -> dict[str, int]:
    return dict.fromkeys(chart_labels, 0)


def populate_chart_data(recent_users: list[User], chart_labels: list[str]) -> dict[str, dict[str, int]]:
    total_data = initialize_chart_data(chart_labels)

    label_set = set(chart_labels)
    for user in recent_users:
        if not user.createdAt:  # type: ignore
            continue
        date_label = to_aware_utc(user.createdAt).strftime("%Y-%m-%d")  # type: ignore
        if date_label not in label_set:
            continue
        total_data[date_label] += 1

    return {
        "totalData": total_data,
    }


def get_chart_values(chart_labels: list[str], data: dict[str, int]) -> list[int]:
    return [data[label] for label in chart_labels]


def build_response_data(
    stats: dict[str, Any],
    chart_labels: list[str],
    chart_data: dict[str, dict[str, int]],
    recent_created_users: list[dict[str, Any]],
    organizations: list[Organization],
) -> dict[str, Any]:
    return {
        "stats": stats,
        "charts": {
            "userCreation": {
                "labels": chart_labels,
                "total": get_chart_values(chart_labels, chart_data["totalData"]),
            }
        },
        "recentCreatedUsers": recent_created_users,
        "organizations": [
            {
                "id": str(c.id),
                "tenantId": str(c.tenantId) if c and getattr(c, "tenantId", None) else None,
                "name": c.name,
                "email": c.email,
                "phone": c.phone,
                "secondaryPhone": c.secondaryPhone,
                "isActive": c.isActive,
                "createdAt": c.createdAt,
                "avatar": c.avatar,
            }
            for c in organizations
        ],
    }
