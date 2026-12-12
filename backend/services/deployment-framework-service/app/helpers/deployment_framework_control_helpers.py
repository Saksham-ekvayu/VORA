"""Control, deployment-point, and package-status helpers for deployment frameworks."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import messages as msg
from vora_shared.deployment_package import is_package_locked_for_review
from vora_shared.framework_access import assignment_subscription_status
from vora_shared.messages import FRAMEWORK_MESSAGES
from vora_shared.models import DeploymentPackageMerge, DocumentExtraction
from vora_shared.responses import error
from vora_shared.roles import ROLE_ORG_EXPERT

from app.helpers.deployment_framework_helpers import coerce_packages

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeploymentPointPathUpdate:
    section_id: str | None
    control_id: str
    point_id: str
    path: str | None
    source: str | None


def blob_get(blob: Any, key: str, default: Any = None) -> Any:
    if blob is None:
        return default
    if isinstance(blob, dict):
        return blob.get(key, default)
    return getattr(blob, key, default)


def package_edit_error(
    target_package: Any,
) -> JSONResponse | None:
    if is_package_locked_for_review(target_package):
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_LOCKED_FOR_REVIEW"], 403)
    return None


def get_list_response_message(
    user_role: str,
    has_data: bool,
    search: str | None,
    ai_extraction_status: str | None,
    request_review_status: str | None,
) -> str:
    if has_data:
        return msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DEPLOYMENT_FRAMEWORKS_RETRIEVED"]
    if search or ai_extraction_status or request_review_status:
        return msg.DEPLOYMENT_FRAMEWORK_MESSAGES["NO_FRAMEWORKS_MATCH_CRITERIA"]
    return (
        msg.DEPLOYMENT_FRAMEWORK_MESSAGES["NO_FRAMEWORKS_FOR_REVIEW"]
        if user_role == ROLE_ORG_EXPERT
        else msg.DEPLOYMENT_FRAMEWORK_MESSAGES["NO_USER_FRAMEWORKS"]
    )


def get_live_package(framework: Any) -> Any | None:
    packages = coerce_packages(framework.packages)
    return next((p for p in packages if p.status == "live"), None)


def format_client_control(
    fw: Any,
    live_package: Any,
    merge: Any | None,
    assignment: Any | None = None,
) -> dict[str, Any]:
    controls_data = blob_get(merge.controls if merge else None, "controls_data") or []
    effective_sub_status = assignment_subscription_status(assignment) if assignment else "active"
    merge_id = (
        str(merge.id)
        if merge and getattr(merge, "id", None)
        else getattr(live_package, "mergeDocument", None)
    )
    return {
        "frameworkId": str(fw.id) if fw and getattr(fw, "id", None) else None,
        "assignedFrameworkId": (
            str(fw.assignedFrameworkId) if getattr(fw, "assignedFrameworkId", None) else None
        ),
        "frameworkName": fw.frameworkName,
        "frameworkVersion": fw.frameworkVersion,
        "packageVersion": live_package.packageVersion,
        "mergeId": str(merge_id) if merge_id else None,
        "status": getattr(assignment, "status", "assigned") if assignment else "assigned",
        "subscriptionStartsAt": getattr(assignment, "subscriptionStartsAt", None) if assignment else None,
        "subscriptionEndsAt": getattr(assignment, "subscriptionEndsAt", None) if assignment else None,
        "subscriptionStatus": getattr(assignment, "subscriptionStatus", "active") if assignment else "active",
        "effectiveSubscriptionStatus": effective_sub_status,
        "isSubscriptionExpired": effective_sub_status == "expired",
        "controls": controls_data or [],
    }


def _find_target_dp(section: dict[str, Any], control_id: str, point_id: str) -> dict[str, Any] | None:
    for control in section.get("controls") or []:
        if control.get("id") != control_id:
            continue
        for dp in control.get("deployment_points") or []:
            if dp.get("id") == point_id:
                return dp
    return None


def update_deployment_point_path(
    controls_data: list[Any],
    update: DeploymentPointPathUpdate,
) -> bool:
    for section in controls_data:
        if update.section_id and section.get("id") != update.section_id:
            continue
        dp = _find_target_dp(section, update.control_id, update.point_id)
        if not dp:
            continue
        dp["path"] = update.path
        if update.source is not None:
            dp["source"] = update.source
        return True
    return False


def bulk_update_deployment_point_paths(
    controls_data: list[Any],
    path_value: str,
    source_value: str,
) -> int:
    updated_count = 0
    for section in controls_data:
        for control in section.get("controls") or []:
            for dp in control.get("deployment_points") or []:
                dp["path"] = path_value
                dp["source"] = source_value
                updated_count += 1
    return updated_count


def validate_report_statuses(found_package: Any, maps: dict[str, Any]) -> JSONResponse | None:
    merge = maps["merges"].get(str(found_package.mergeDocument)) if found_package.mergeDocument else None
    comparison = maps["comparisons"].get(str(found_package.comparison)) if found_package.comparison else None
    gap = maps["gaps"].get(str(found_package.gapAnalysis)) if found_package.gapAnalysis else None

    merge_status = getattr(merge, "status", "pending") if merge else "pending"
    comparison_status = blob_get(comparison.comparison if comparison else None, "status") or "pending"
    gap_status = blob_get(gap.gapAnalysis if gap else None, "status") or "pending"

    if merge_status != "merged":
        return error(FRAMEWORK_MESSAGES["MERGE_DOCUMENT_NOT_COMPLETED"], 400)
    if comparison_status != "completed":
        return error(FRAMEWORK_MESSAGES["COMPARISON_NOT_COMPLETED"], 400)
    if gap_status != "completed":
        return error(FRAMEWORK_MESSAGES["GAP_ANALYSIS_NOT_COMPLETED"], 400)
    return None


async def approve_deployment_points(session: Any, merge_document_id: str) -> None:
    package_merge = (
        await session.execute(
            select(DeploymentPackageMerge).where(DeploymentPackageMerge.id == str(merge_document_id))
        )
    ).scalar_one_or_none()

    if not package_merge:
        return

    merge_data = dict(package_merge.controls or {})
    controls_data = list(merge_data.get("controls_data") or [])
    for section in controls_data:
        for control in section.get("controls") or []:
            for dp in control.get("deployment_points") or []:
                dp["status"] = "approved"

    merge_data["controls_data"] = controls_data
    package_merge.controls = merge_data
    flag_modified(package_merge, "controls")


def _control_matches(control: Any, assigned_control_id: str, deployment_control_id: str) -> bool:
    c_assigned = blob_get(control, "assigned_framework_control_id")
    c_deploy = blob_get(control, "deployment_framework_control_id")
    return c_assigned == assigned_control_id and (c_deploy or "") == (deployment_control_id or "")


def update_comparison_review_remark(
    results: list[Any], assigned_control_id: str, deployment_control_id: str, comment: str | None
) -> bool:
    for section in results:
        for control in blob_get(section, "controls") or []:
            if not _control_matches(control, assigned_control_id, deployment_control_id):
                continue
            if isinstance(control, dict):
                control["reviewComment"] = comment or ""
            else:
                control.reviewComment = comment or ""
            return True
    return False


def format_deployment_points(
    raw_points: list[dict[str, Any]], max_dp_offset: int = 0
) -> list[dict[str, Any]]:
    """Format and standardize deployment points with IDs and defaults."""
    formatted_points = []
    max_dp = max_dp_offset

    for p in raw_points:
        dp_id = p.get("id")
        if not dp_id:
            max_dp += 1
            dp_id = f"DP-{str(max_dp).zfill(3)}"

        formatted_points.append(
            {
                "id": dp_id,
                "name": p.get("name", ""),
                "path": p.get("path", ""),
                "remark": p.get("remark", ""),
                "source": p.get("source", ""),
                "status": p.get("status", "pending"),
                "weightage": (float(p.get("weightage", 10.0)) if p.get("weightage") is not None else 10.0),
            }
        )

    return formatted_points


def get_max_dp_number(points: list[dict[str, Any]]) -> int:
    """Extract maximum DP number from existing deployment points."""
    max_dp = 0
    for p in points:
        dp_id = p.get("id", "")
        if dp_id and str(dp_id).startswith("DP-"):
            try:
                num = int(str(dp_id).split("-")[1])
                max_dp = max(max_dp, num)
            except (ValueError, IndexError):
                pass
    return max_dp


async def get_document_and_extraction(
    session: Any, file_id: str, found_package: Any
) -> tuple[Any, Any] | None:
    """Retrieve extraction data with validation. Returns (extraction, ai_data) or None."""
    docs = found_package.documents or []
    doc = next((d for d in docs if str(d.fileId) == str(file_id)), None)

    if not doc:
        return None

    if not doc.aiExtraction:
        return (None, None)

    extraction = await session.get(DocumentExtraction, str(doc.aiExtraction))
    if not extraction or not extraction.aiExtraction:
        return (None, None)

    return (extraction, extraction.aiExtraction)


def find_control_in_sections(sections: list[dict[str, Any]], control_id: str) -> dict[str, Any] | None:
    """Find control in nested sections structure. Returns the control or None."""
    for section in sections:
        controls = section.get("controls", [])
        for ctrl in controls:
            if ctrl.get("id") == control_id or ctrl.get("_uiKey") == control_id:
                return ctrl
    return None


def find_and_remove_control(sections: list[dict[str, Any]], control_id: str) -> bool:
    """Find and remove control from sections. Returns True if removed."""
    for section in sections:
        controls = section.get("controls", [])
        for idx, ctrl in enumerate(controls):
            if ctrl.get("id") == control_id or ctrl.get("_uiKey") == control_id:
                controls.pop(idx)
                return True
    return False


def generate_control_id(section_id: str, existing_controls: list[dict[str, Any]]) -> str:
    """Generate a new control ID based on section and existing controls."""
    max_num = 0
    for ctrl in existing_controls:
        ctrl_id = ctrl.get("id", "")
        if ctrl_id and ctrl_id.startswith(f"{section_id}."):
            try:
                num = int(ctrl_id.replace(f"{section_id}.", ""))
                max_num = max(max_num, num)
            except ValueError:
                pass
    return f"{section_id}.{max_num + 1}"


def get_or_create_section(
    controls_data: list[dict[str, Any]], section_id: str | None
) -> tuple[dict[str, Any], str]:
    """Get or create target section. Returns (section, section_id)."""
    if section_id:
        target_section = next((s for s in controls_data if s.get("id") == section_id), None)
        if target_section:
            return (target_section, section_id)

    if len(controls_data) > 0:
        return (controls_data[0], controls_data[0].get("id"))  # type: ignore

    # Create default section if none exists  # type: ignore
    new_section = {"id": "S.1", "name": "Custom Controls", "controls": []}
    controls_data.append(new_section)
    return (new_section, "S.1")
