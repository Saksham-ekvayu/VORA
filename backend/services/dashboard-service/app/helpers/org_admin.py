"""Helpers for org-admin dashboard analytics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import or_, select
from vora_shared.data_format import get_attr_or_key as _get
from vora_shared.data_format import utcnow
from vora_shared.models import (
    DeploymentFramework,
    DeploymentPackageMerge,
    FrameworkAssignment,
    PackageComparison,
    PackageGapAnalysis,
    User,
)

from app.helpers.common import apply_date_filters
from app.helpers.superadmin import (
    filter_array_by_date,
    format_recent_users,
    generate_chart_labels,
    get_chart_values,
    populate_chart_data,
)


@dataclass(frozen=True)
class OrganizationDashboardRecords:
    users: list[User]
    deployment_frameworks: list[DeploymentFramework]
    assignments: list[FrameworkAssignment]
    package_merges: dict[str, DeploymentPackageMerge]


async def load_organization_dashboard_records(
    session, tenant_id: str, user: User, start_date: datetime | None, end_date: datetime | None
) -> OrganizationDashboardRecords:
    user_statement = select(User).where(User.tenantId == tenant_id, User.id != user.id)
    user_statement = apply_date_filters(user_statement, User, start_date, end_date)
    users = list((await session.execute(user_statement)).scalars().all())

    framework_statement = select(DeploymentFramework).where(DeploymentFramework.tenantId == tenant_id)
    framework_statement = apply_date_filters(framework_statement, DeploymentFramework, start_date, end_date)
    deployment_frameworks = list((await session.execute(framework_statement)).scalars().all())

    organization_id = getattr(user, "organizationId", None)
    assignment_statement = select(FrameworkAssignment).where(
        or_(
            FrameworkAssignment.tenantId == tenant_id,
            (
                FrameworkAssignment.organizationId == str(organization_id or "")
                if organization_id
                else FrameworkAssignment.tenantId == tenant_id
            ),
        )
    )
    assignment_statement = apply_date_filters(assignment_statement, FrameworkAssignment, start_date, end_date)
    assignments = list((await session.execute(assignment_statement)).scalars().all())
    package_merges = await _load_org_admin_package_merges(session, deployment_frameworks)
    return OrganizationDashboardRecords(users, deployment_frameworks, assignments, package_merges)


async def _load_org_admin_package_merges(
    session, deployment_frameworks: list[DeploymentFramework]
) -> dict[str, DeploymentPackageMerge]:
    merge_ids, comparison_ids, gap_ids = _collect_package_analysis_ids(deployment_frameworks)
    _, _, package_merges = await fetch_package_analyses(session, merge_ids, comparison_ids, gap_ids)
    return {str(merge.id): merge for merge in package_merges}


def _collect_package_analysis_ids(
    deployment_frameworks: list[DeploymentFramework],
) -> tuple[list[str], list[str], list[str]]:
    merge_ids = []
    comparison_ids = []
    gap_ids = []
    for framework in deployment_frameworks:
        for package in framework.packages or []:
            if merge_id := _get(package, "mergeDocument"):
                merge_ids.append(str(merge_id))
            if comparison_id := _get(package, "comparison"):
                comparison_ids.append(str(comparison_id))
            if gap_id := _get(package, "gapAnalysis"):
                gap_ids.append(str(gap_id))
    return merge_ids, comparison_ids, gap_ids


def build_organization_dashboard_response(
    records: OrganizationDashboardRecords,
    start_date: datetime | None,
    end_date: datetime | None,
) -> dict[str, Any]:
    users = records.users
    deployment_frameworks = records.deployment_frameworks
    active_assignments = [assignment for assignment in records.assignments if assignment.status == "assigned"]
    user_stats = process_user_stats(users)
    progress = process_assignments_and_progress(
        active_assignments, deployment_frameworks, records.package_merges
    )
    controls_configured = progress["controlsConfigured"]
    controls_total = progress["controlsTotal"]

    chart_end_date = end_date or utcnow().replace(tzinfo=None)
    chart_start_date = start_date or (chart_end_date - timedelta(days=29))
    chart_labels = generate_chart_labels(chart_start_date, chart_end_date)
    recent_users = filter_array_by_date(users, chart_start_date, chart_end_date)
    chart_data = populate_chart_data(recent_users, chart_labels)
    return {
        "stats": {
            "totalProfiles": user_stats["totalProfiles"],
            "deploymentFrameworks": len(deployment_frameworks),
            "assignedFrameworks": len(active_assignments),
            "controlsConfigured": controls_configured,
            "controlsTotal": controls_total,
        },
        "charts": {
            "userCreation": {
                "labels": chart_labels,
                "total": get_chart_values(chart_labels, chart_data["totalData"]),
            }
        },
        "recentCreatedUsers": format_recent_users(users),
        "setupProgress": {
            "configured": controls_configured,
            "total": controls_total,
            "percentage": round((controls_configured / controls_total) * 100) if controls_total > 0 else 0,
        },
        "setupProgressByFramework": progress["setupProgressByFramework"],
        "deployedFrameworks": progress["deployedFrameworks"],
        "assignedFrameworks": progress["assignedFrameworksList"],
    }


def _get_history_event(assignment, action: str) -> dict | None:
    history = getattr(assignment, "assignmentHistory", []) or []
    for event in reversed(history):
        if event.get("action") == action:
            return event
    return None


def get_time_ago(date_value: datetime | None) -> str:
    if not date_value:
        return ""
    if isinstance(date_value, str):
        try:
            date_value = datetime.fromisoformat(date_value)
        except ValueError:
            return ""
    now = utcnow()
    if date_value.tzinfo is None:
        date_value = date_value.replace(tzinfo=UTC)
    diff = now - date_value
    diff_days = diff.days
    diff_hours = diff.seconds // 3600
    diff_mins = diff.seconds // 60

    if diff_days > 1:
        return f"{diff_days} days ago"
    if diff_days == 1:
        return "Yesterday"
    if diff_hours > 0:
        return f"{diff_hours} hours ago"
    if diff_mins > 0:
        return f"{diff_mins} minutes ago"
    return "Just now"


def process_user_stats(users: list[User]) -> dict[str, Any]:
    role_counts: dict[str, int] = {}
    for u in users:
        role = u.role or "Unknown"
        role_counts[role] = role_counts.get(role, 0) + 1
    return {
        "totalProfiles": len(users),
        "profilesByRole": [{"role": role, "count": count} for role, count in role_counts.items()],
    }


def _count_deployment_points(controls_data: list) -> tuple[int, int]:
    """Count total and configured deployment points from controls data."""
    total = 0
    configured = 0

    all_deployment_points = [
        dp
        for section in (controls_data or [])
        for control in (_get(section, "controls") or [])
        for dp in (_get(control, "deployment_points") or [])
    ]

    for dp in all_deployment_points:
        total += 1
        if (_get(dp, "path") or "").strip():
            configured += 1

    return total, configured


def _calculate_single_framework_progress(
    df: DeploymentFramework,
    package_merges: dict[str, DeploymentPackageMerge],
) -> tuple[int, int]:
    """Calculate progress for a single deployment framework."""
    live_package = next((p for p in (df.packages or []) if _get(p, "status") == "live"), None)
    merge_doc_id = _get(live_package, "mergeDocument") if live_package else None
    pm = package_merges.get(str(merge_doc_id)) if merge_doc_id else None

    merge_controls = _get(pm, "controls") if pm else None
    controls_data = _get(merge_controls, "controls_data") if merge_controls else []

    return _count_deployment_points(controls_data)


def _calculate_framework_progress(
    deployment_frameworks: list[DeploymentFramework],
    package_merges: dict[str, DeploymentPackageMerge],
    assignment,
) -> tuple[int, int, int, dict]:
    """Calculate progress for a single framework assignment."""
    fw_configured = 0
    fw_total = 0

    dfs_for_assignment = [
        d
        for d in deployment_frameworks
        if d.assignedFrameworkId and str(d.assignedFrameworkId) == str(assignment.id)
    ]

    for df in dfs_for_assignment:
        total, configured = _calculate_single_framework_progress(df, package_merges)
        fw_total += total
        fw_configured += configured

    percentage = round((fw_configured / fw_total) * 100) if fw_total > 0 else 0

    progress_data = {
        "id": str(assignment.id) if assignment and getattr(assignment, "id", None) else None,
        "frameworkName": assignment.frameworkName or assignment.frameworkCode,
        "frameworkVersion": assignment.frameworkVersion,
        "frameworkCode": assignment.frameworkCode,
        "configured": fw_configured,
        "total": fw_total,
        "percentage": percentage,
    }
    return fw_configured, fw_total, percentage, progress_data


def _get_deployed_framework_info(
    deployment_frameworks: list[DeploymentFramework],
    assignment,
) -> dict | None:
    """Get deployment info for a framework assignment."""
    df = next(
        (
            d
            for d in deployment_frameworks
            if d.assignedFrameworkId and str(d.assignedFrameworkId) == str(assignment.id)
        ),
        None,
    )
    deployed_on = None
    if df and df.packages:
        live_package = next((p for p in df.packages if _get(p, "status") == "live"), None)
        if live_package:
            deployed_on = _get(live_package, "updatedAt") or _get(live_package, "createdAt")

    assign_event = _get_history_event(assignment, "assigned") or {}
    return {
        "name": assignment.frameworkName,
        "version": assignment.frameworkVersion,
        "count": 1,
        "assignedOn": assign_event.get("date") or assignment.createdAt,
        "deployedOn": deployed_on,
    }


def process_assignments_and_progress(
    active_assignments: list[FrameworkAssignment],
    deployment_frameworks: list[DeploymentFramework],
    package_merges: dict[str, DeploymentPackageMerge],
) -> dict[str, Any]:
    controls_configured = 0
    controls_total = 0
    setup_progress_by_framework = []
    deployed_frameworks = []
    assigned_frameworks_list = []

    for assignment in active_assignments:
        fw_configured, fw_total, _, progress_data = _calculate_framework_progress(
            deployment_frameworks, package_merges, assignment
        )
        controls_configured += fw_configured
        controls_total += fw_total
        setup_progress_by_framework.append(progress_data)

        deployed_info = _get_deployed_framework_info(deployment_frameworks, assignment)
        if deployed_info:
            deployed_frameworks.append(deployed_info)

        finalization = assignment.finalization or {}
        assigned_frameworks_list.append(
            {
                "id": (str(assignment.id) if assignment and getattr(assignment, "id", None) else None),
                "code": assignment.frameworkCode,
                "name": assignment.frameworkName,
                "version": assignment.frameworkVersion,
                "assignmentStatus": assignment.status,
                "finalizationStatus": ("finalized" if _get(finalization, "isFinalized") else "pending"),
                "assignedAt": assignment.createdAt,
            }
        )

    assigned_frameworks_list.sort(
        key=lambda a: a["assignedAt"] or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    )

    return {
        "controlsConfigured": controls_configured,
        "controlsTotal": controls_total,
        "setupProgressByFramework": setup_progress_by_framework,
        "deployedFrameworks": deployed_frameworks,
        "assignedFrameworksList": assigned_frameworks_list[:10],
    }


async def fetch_package_analyses(session, merge_ids: list, comparison_ids: list, gap_ids: list) -> tuple:
    """Fetch package comparisons, gap analyses, and merges."""
    comparisons = []
    gap_analyses = []
    merges = []

    if gap_ids:
        gap_analyses = list(
            (await session.execute(select(PackageGapAnalysis).where(PackageGapAnalysis.id.in_(gap_ids))))
            .scalars()
            .all()
        )

    if comparison_ids:
        comparisons = list(
            (await session.execute(select(PackageComparison).where(PackageComparison.id.in_(comparison_ids))))
            .scalars()
            .all()
        )

    if merge_ids:
        merges = list(
            (
                await session.execute(
                    select(DeploymentPackageMerge).where(DeploymentPackageMerge.id.in_(merge_ids))
                )
            )
            .scalars()
            .all()
        )
    return comparisons, gap_analyses, merges
