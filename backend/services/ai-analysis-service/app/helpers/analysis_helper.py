"""Shared helpers for comparison and gap-analysis routes."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy.orm.attributes import flag_modified
from vora_shared import messages as msg
from vora_shared.data_format import utcnow
from vora_shared.database import session_scope
from vora_shared.deployment_package import is_package_locked_for_review
from vora_shared.framework_access import assignment_subscription_error
from vora_shared.ids import new_id
from vora_shared.models import (
    DeploymentFramework,
    FrameworkAssignment,
    PackageComparison,
    PackageGapAnalysis,
)
from vora_shared.responses import error, not_found

logger = logging.getLogger(__name__)


def iso_now(dt: datetime | None = None) -> str:
    return (dt or utcnow()).isoformat()


async def validate_package_and_assignment(
    deployment_framework_id: str,
    package_version: str,
    log_prefix: str,
) -> tuple[str | None, dict[str, Any] | None, Any | None]:
    """Validate DeploymentFramework, package version lock state, and FrameworkAssignment subscription."""
    async with session_scope() as session:
        df = await session.get(DeploymentFramework, deployment_framework_id)
        if not df:
            logger.error("[%s] Deployment Framework not found: %s", log_prefix, deployment_framework_id)
            return None, None, not_found(f"Deployment Framework not found: {deployment_framework_id}")

        package_info = next(
            (pkg for pkg in (df.packages or []) if pkg.get("packageVersion") == package_version),
            None,
        )
        if not package_info:
            return None, None, not_found(f"Package version not found: {package_version}")
        if is_package_locked_for_review(package_info):
            return None, None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_LOCKED_FOR_REVIEW"], 403)

        framework_assignment_id = df.assignedFrameworkId

    async with session_scope() as session:
        fa = await session.get(FrameworkAssignment, framework_assignment_id)
        if not fa:
            logger.error("[%s] Framework Assignment not found: %s", log_prefix, framework_assignment_id)
            return None, None, not_found(f"Framework Assignment not found: {framework_assignment_id}")
        if assignment_subscription_error(fa):
            return None, None, error("Framework subscription is not active for analysis writes.", 409)

    return framework_assignment_id, package_info, None


async def upsert_comparison_record(
    deployment_framework_id: str,
    framework_assignment_id: str | None,
    package_version: str,
) -> str:
    comparison_id: str | None = None
    async with session_scope() as session:
        df = await session.get(DeploymentFramework, deployment_framework_id)
        for pkg in (df.packages or []) if df else []:
            if pkg.get("packageVersion") == package_version:
                comparison_id = pkg.get("comparison")
                break

        payload = {
            "status": "processing",
            "message": "Comparison in progress",
            "timestamp": iso_now(),
            "deployment_framework_id": deployment_framework_id,
            "framework_assignment_id": framework_assignment_id,
            "package_version": package_version,
        }

        if comparison_id:
            comparison = await session.get(PackageComparison, comparison_id)
            if comparison:
                comparison.deploymentFrameworkId = deployment_framework_id
                comparison.comparison.update(payload)
                flag_modified(comparison, "comparison")
            else:
                comparison_id = None

        if not comparison_id:
            comparison = PackageComparison(
                id=new_id(),
                deploymentFrameworkId=deployment_framework_id,
                fileHashes=[],
                comparison=payload,
            )
            session.add(comparison)
            await session.flush()
            comparison_id = comparison.id

        await session.commit()
    return comparison_id


async def upsert_gap_record(
    gap_id: str | None,
    deployment_framework_id: str,
    framework_assignment_id: str | None,
    package_version: str,
) -> str:
    payload = {
        "status": "processing",
        "message": "Gap analysis in progress",
        "timestamp": iso_now(),
        "deployment_framework_id": deployment_framework_id,
        "framework_assignment_id": framework_assignment_id,
        "package_version": package_version,
    }
    async with session_scope() as session:
        gap_analysis = await session.get(PackageGapAnalysis, gap_id) if gap_id else None
        if gap_analysis:
            gap_analysis.deploymentFrameworkId = deployment_framework_id
            gap_analysis.gapAnalysis.update(payload)
            flag_modified(gap_analysis, "gapAnalysis")
        else:
            gap_analysis = PackageGapAnalysis(
                id=new_id(),
                deploymentFrameworkId=deployment_framework_id,
                fileHashes=[],
                gapAnalysis=payload,
            )
            session.add(gap_analysis)
        await session.flush()
        await session.commit()
        return gap_analysis.id


async def unlink_package_reference(
    session,
    df_id: str | None,
    field_name: str,
    target_id: str,
) -> None:
    if not df_id:
        return
    df = await session.get(DeploymentFramework, str(df_id))
    if not df:
        return
    packages = list(df.packages or [])
    updated = False
    for i, pkg in enumerate(packages):
        if isinstance(pkg, dict) and pkg.get(field_name) == target_id:
            pkg = dict(pkg)
            pkg[field_name] = None
            packages[i] = pkg
            updated = True
    if updated:
        df.packages = packages
        flag_modified(df, "packages")
        session.add(df)


def filter_gap_results_by_status(gap_results: list[dict], implementation_status: str | None) -> list[dict]:
    if not implementation_status:
        return gap_results
    status_lower = implementation_status.strip().lower()
    filtered_results = []
    for match in gap_results:
        filtered_dp_matches = [
            dp
            for dp in match.get("dp_matches", [])
            if (dp.get("implementation_status") or "").lower() == status_lower
        ]
        if filtered_dp_matches:
            match_copy = match.copy()
            match_copy["dp_matches"] = filtered_dp_matches
            filtered_results.append(match_copy)
    return filtered_results
