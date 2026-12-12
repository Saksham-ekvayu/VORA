"""Org-expert dashboard analytics helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, text
from vora_shared.framework_access import assignment_subscription_status
from vora_shared.models import (
    DeploymentFramework,
    DeploymentPackageMerge,
    Framework,
    FrameworkAssignment,
    FrameworkAssignmentMembership,
    PackageGapAnalysis,
    User,
)

from app.helpers.common import COMPLIANT, FULLY_IMPLEMENTED, IMPLEMENTED, PASSED


@dataclass(frozen=True)
class ExpertReviewContext:
    user_id: str
    uploader: Any
    gap_analyses_by_id: dict
    merges_by_id: dict
    metrics: dict[str, int]
    start_date: str | None
    end_date: str | None


async def build_internal_expert_dashboard_data(session, user, start_date: str | None, end_date: str | None):
    statement = select(DeploymentFramework).where(
        text("packages @> CAST(:match AS jsonb)").bindparams(
            match=f'[{{"expertReview": {{"assignedExpert": "{user.id}"}}}}]'
        )
    )
    frameworks = list((await session.execute(statement)).scalars().all())
    review_requests, metrics = await _collect_expert_review_requests(
        session, frameworks, user, start_date, end_date
    )
    assignments, frameworks_by_id, auditors_by_id = await fetch_expert_assignments(
        session, str(user.id), getattr(user, "tenantId", None)
    )
    assignment_counts, assigned_frameworks = build_expert_assignment_summary(
        assignments, frameworks_by_id, auditors_by_id, start_date, end_date
    )
    metrics.update(assignment_counts)
    return {
        "metrics": metrics,
        "assignedFrameworks": assigned_frameworks,
        "reviewRequests": sorted(
            review_requests, key=lambda request: str(request.get("requestedAt", "")), reverse=True
        )[:10],
    }


async def _collect_expert_review_requests(session, frameworks, user, start_date, end_date):
    review_requests = []
    metrics = {
        "requested": 0,
        "approved": 0,
        "returned": 0,
        "assigned": 0,
        "pendingFinalization": 0,
        "finalized": 0,
        "pendingReviews": 0,
    }
    users_by_id = await fetch_related_entities(session, frameworks)
    gap_ids, merge_ids = extract_package_ids(frameworks, str(user.id))
    merges_by_id, gas_by_id = await fetch_gap_and_merge_data(session, gap_ids, merge_ids)
    for framework in frameworks:
        context = ExpertReviewContext(
            user_id=str(user.id),
            uploader=users_by_id.get(str(framework.uploadedBy)),
            gap_analyses_by_id=gas_by_id,
            merges_by_id=merges_by_id,
            metrics=metrics,
            start_date=start_date,
            end_date=end_date,
        )
        review_requests.extend(_review_requests_for_framework(framework, context))
    return review_requests, metrics


def _review_requests_for_framework(framework, context: ExpertReviewContext):
    requests = []
    for package in framework.packages:
        request = process_package(package, framework, context)
        if request:
            if str(request.get("reviewStatus", "")).lower() in ("requested", "pending"):
                context.metrics["pendingReviews"] += 1
            requests.append(request)
    return requests


def calculate_package_health(ga_results: list[Any]) -> int:
    """Calculate the health percentage based on gap analysis results."""
    if not ga_results:
        return 0

    total_dps = 0
    impl_dps = 0

    for match in ga_results:
        dp_matches = (
            match.get("dp_matches", []) if isinstance(match, dict) else getattr(match, "dp_matches", [])
        )
        for dp_match in dp_matches:
            total_dps += 1
            status = str(
                dp_match.get("implementation_status", "")
                if isinstance(dp_match, dict)
                else getattr(dp_match, "implementation_status", "")
            ).lower()
            if status in [IMPLEMENTED, COMPLIANT, PASSED, FULLY_IMPLEMENTED]:
                impl_dps += 1

    return round((impl_dps / total_dps) * 100) if total_dps > 0 else 0


def extract_metrics_and_status(status: str) -> str | None:
    status_lower = status.lower()
    if status_lower == "approved":
        return "approved"
    if status_lower in ["rejected", "returned"]:
        return "returned"
    return None


def _build_uploader_info(uploader) -> dict[str, str]:
    if not uploader:
        return {"id": "", "name": "Unknown", "email": "", "avatar": ""}
    return {
        "id": str(uploader.id),
        "name": uploader.name,
        "email": uploader.email,
        "avatar": uploader.avatar,
    }


def _compute_package_health(pkg: dict, gas_by_id: dict, merges_by_id: dict) -> int:
    ga_id = pkg.get("gapAnalysis")
    merge_id = pkg.get("mergeDocument")
    if not (ga_id and merge_id and ga_id in gas_by_id and merge_id in merges_by_id):
        return 0
    ga_doc = gas_by_id[ga_id]
    ga_results = ga_doc.gapAnalysis.get("deployment_gap_results", []) if ga_doc.gapAnalysis else []
    return calculate_package_health(ga_results)


def _is_within_date_range(req_at: Any, start_date: str | None, end_date: str | None) -> bool:
    if start_date and str(req_at) < start_date:
        return False
    return not (end_date and str(req_at) > end_date)


def process_package(pkg, df, context: ExpertReviewContext):
    if not isinstance(pkg, dict):
        return None
    expert_review = pkg.get("expertReview", {})
    if expert_review.get("assignedExpert") != str(context.user_id):
        return None

    req_at = expert_review.get("requestedAt") or pkg.get("createdAt")
    if not _is_within_date_range(req_at, context.start_date, context.end_date):
        return None

    status = expert_review.get("status", "pending")
    metric_key = extract_metrics_and_status(status)
    if metric_key is not None:
        context.metrics[metric_key] += 1
    context.metrics["requested"] += 1

    return {
        "id": str(df.id),
        "frameworkName": df.frameworkName,
        "frameworkVersion": df.frameworkVersion,
        "packageVersion": pkg.get("packageVersion", "1.0.0"),
        "packageStatus": pkg.get("status", "pending"),
        "reviewStatus": status,
        "requestedBy": _build_uploader_info(context.uploader),
        "requestedAt": req_at,
        "health": _compute_package_health(pkg, context.gap_analyses_by_id, context.merges_by_id),
    }


def extract_package_ids(dfs, user_id: str) -> tuple[set, set]:
    ga_ids = set()
    merge_ids = set()
    valid_pkgs = (pkg for df in dfs for pkg in df.packages if isinstance(pkg, dict))

    for pkg in valid_pkgs:
        if pkg.get("expertReview", {}).get("assignedExpert") != user_id:
            continue
        if ga_id := pkg.get("gapAnalysis"):
            ga_ids.add(ga_id)
        if merge_id := pkg.get("mergeDocument"):
            merge_ids.add(merge_id)

    return ga_ids, merge_ids


async def fetch_related_entities(session, dfs) -> dict:
    user_ids = {df.uploadedBy for df in dfs}
    if not user_ids:
        return {}
    users = (await session.execute(select(User).where(User.id.in_(list(user_ids))))).scalars().all()
    return {str(u.id): u for u in users}


async def fetch_gap_and_merge_data(session, ga_ids: set, merge_ids: set) -> tuple[dict, dict]:
    merges = []
    if merge_ids:
        merges = (
            (
                await session.execute(
                    select(DeploymentPackageMerge).where(DeploymentPackageMerge.id.in_(list(merge_ids)))
                )
            )
            .scalars()
            .all()
        )

    gas = []
    if ga_ids:
        gas = (
            (await session.execute(select(PackageGapAnalysis).where(PackageGapAnalysis.id.in_(list(ga_ids)))))
            .scalars()
            .all()
        )

    return {str(m.id): m for m in merges}, {str(g.id): g for g in gas}


async def fetch_expert_assignments(session, user_id: str, tenant_id: str | None):
    """Fetch active primary_expert assignments and related frameworks/auditors."""
    membership_stmt = select(FrameworkAssignmentMembership.assignmentId).where(
        FrameworkAssignmentMembership.userId == str(user_id),
        FrameworkAssignmentMembership.membershipType == "primary_expert",
        FrameworkAssignmentMembership.status == "active",
    )
    if tenant_id:
        membership_stmt = membership_stmt.where(FrameworkAssignmentMembership.tenantId == str(tenant_id))

    assignment_ids = list((await session.execute(membership_stmt)).scalars().all())
    if not assignment_ids:
        return [], {}, {}

    assignments = list(
        (
            await session.execute(
                select(FrameworkAssignment).where(
                    FrameworkAssignment.id.in_(assignment_ids),
                    FrameworkAssignment.isDeleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    if not assignments:
        return [], {}, {}

    fw_ids = {str(a.frameworkId) for a in assignments if a.frameworkId}
    auditor_ids = {str(a.assignedAuditorId) for a in assignments if a.assignedAuditorId}

    frameworks_by_id = {}
    if fw_ids:
        frameworks = (
            (await session.execute(select(Framework).where(Framework.id.in_(list(fw_ids))))).scalars().all()
        )
        frameworks_by_id = {str(f.id): f for f in frameworks}

    auditors_by_id = {}
    if auditor_ids:
        auditors = (await session.execute(select(User).where(User.id.in_(list(auditor_ids))))).scalars().all()
        auditors_by_id = {str(u.id): u for u in auditors}

    return assignments, frameworks_by_id, auditors_by_id


def _extract_finalization_state(finalization: Any) -> tuple[bool, str]:
    if not isinstance(finalization, dict):
        return False, "in_assessment"
    is_finalized = bool(finalization.get("isFinalized"))
    approval_status = str(
        finalization.get("approvalStatus") or ("approved" if is_finalized else "in_assessment")
    )
    return is_finalized, approval_status


def serialize_expert_assignment(assignment, framework, auditor) -> dict[str, Any]:
    """Serialize a framework assignment for the Org Expert dashboard."""
    is_finalized, approval_status = _extract_finalization_state(getattr(assignment, "finalization", None))
    if is_finalized:
        assessment_stage = "finalized"
    elif approval_status == "pending_expert_approval":
        assessment_stage = "pending_expert_approval"
    else:
        assessment_stage = "in_assessment"

    assigned_at = getattr(assignment, "assignedAt", None) or getattr(assignment, "createdAt", None)
    return {
        "id": str(assignment.id),
        "frameworkId": str(assignment.frameworkId),
        "frameworkName": framework.frameworkName if framework else "Framework",
        "frameworkVersion": framework.frameworkVersion if framework else "",
        "frameworkCode": framework.frameworkCode if framework else "",
        "status": assignment.status,
        "subscriptionStatus": assignment_subscription_status(assignment),
        "subscriptionEndsAt": getattr(assignment, "subscriptionEndsAt", None),
        "isFinalized": is_finalized,
        "approvalStatus": approval_status,
        "assessmentStage": assessment_stage,
        "assignedAuditor": _build_uploader_info(auditor) if auditor else None,
        "assignedAt": assigned_at,
    }


def build_expert_assignment_summary(
    assignments: list[Any],
    frameworks_by_id: dict[str, Any],
    auditors_by_id: dict[str, Any],
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[dict[str, int], list[dict[str, Any]]]:
    """Compute assignment/finalisation counts and prioritized assignment list."""
    counts = {"assigned": 0, "pendingFinalization": 0, "finalized": 0}
    items: list[dict[str, Any]] = []

    for assignment in assignments:
        assigned_at = getattr(assignment, "assignedAt", None) or getattr(assignment, "createdAt", None)
        if not _is_within_date_range(assigned_at, start_date, end_date):
            continue

        framework = frameworks_by_id.get(str(assignment.frameworkId))
        auditor = auditors_by_id.get(str(getattr(assignment, "assignedAuditorId", "") or ""))
        serialized = serialize_expert_assignment(assignment, framework, auditor)
        counts["assigned"] += 1
        if serialized["assessmentStage"] == "pending_expert_approval":
            counts["pendingFinalization"] += 1
        elif serialized["isFinalized"]:
            counts["finalized"] += 1
        items.append(serialized)

    pending_first = [i for i in items if i["assessmentStage"] == "pending_expert_approval"]
    others = [i for i in items if i["assessmentStage"] != "pending_expert_approval"]
    pending_first.sort(key=lambda i: str(i.get("assignedAt") or ""), reverse=True)
    others.sort(key=lambda i: str(i.get("assignedAt") or ""), reverse=True)
    return counts, (pending_first + others)[:10]
