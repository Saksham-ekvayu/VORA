"""Port of deployment-framework-service-main/src/services/data-formatter.service.js.

Nested JSONB refs are plain string ids. Callers pass pre-fetched maps
(str(id) -> document). Use `hydrate_maps()` to build these maps in bulk.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared import data_format
from vora_shared import messages as msg
from vora_shared.framework_access import assignment_subscription_status
from vora_shared.models import (
    DeploymentFramework,
    DeploymentPackageMerge,
    DocumentExtraction,
    FrameworkAssignment,
    FrameworkPackageDocument,
    PackageComparison,
    PackageGapAnalysis,
    PackageVersion,
    User,
)
from vora_shared.models.document_extraction import AiExtractionInfo
from vora_shared.models.framework_assignment_membership import FrameworkAssignmentMembership

from app.helpers.deployment_framework_helpers import coerce_packages


@dataclass
class _HydrationRefs:
    user_ids: set[str] = field(default_factory=set)
    extraction_ids: set[str] = field(default_factory=set)
    comparison_ids: set[str] = field(default_factory=set)
    gap_ids: set[str] = field(default_factory=set)
    merge_ids: set[str] = field(default_factory=set)
    assigned_framework_ids: set[str] = field(default_factory=set)


def _collect_package_refs(pkg: Any, refs: _HydrationRefs) -> None:
    if getattr(pkg, "uploadedBy", None):
        refs.user_ids.add(str(pkg.uploadedBy))
    if getattr(pkg, "expertReview", None) and pkg.expertReview.assignedExpert:
        refs.user_ids.add(str(pkg.expertReview.assignedExpert))
    if getattr(pkg, "comparison", None):
        refs.comparison_ids.add(str(pkg.comparison))
    if getattr(pkg, "gapAnalysis", None):
        refs.gap_ids.add(str(pkg.gapAnalysis))
    if getattr(pkg, "mergeDocument", None):
        refs.merge_ids.add(str(pkg.mergeDocument))
    for doc in pkg.documents or []:
        if getattr(doc, "aiExtraction", None):
            refs.extraction_ids.add(str(doc.aiExtraction))
        if getattr(doc, "uploadedBy", None):
            refs.user_ids.add(str(doc.uploadedBy))


def _collect_framework_refs(fw: Any, refs: _HydrationRefs) -> None:
    if fw.uploadedBy:
        refs.user_ids.add(str(fw.uploadedBy))
    if fw.assignedFrameworkId:
        refs.assigned_framework_ids.add(str(fw.assignedFrameworkId))
    for pkg in coerce_packages(fw.packages):
        _collect_package_refs(pkg, refs)


async def _fetch_by_ids(session: AsyncSession, model: Any, item_ids: set[str]) -> dict[str, Any]:
    if not item_ids:
        return {}
    records: list[Any] = list(
        (await session.execute(select(model).where(model.id.in_(list(item_ids))))).scalars().all()
    )
    return {str(record.id): record for record in records}


async def _fetch_assignment_maps(
    session: AsyncSession,
    refs: _HydrationRefs,
) -> tuple[dict[str, Any], dict[str, str]]:
    assignments = await _fetch_by_ids(session, FrameworkAssignment, refs.assigned_framework_ids)
    for assignment in assignments.values():
        refs.user_ids.update(
            str(event["by"])
            for event in (assignment.assignmentHistory or [])
            if isinstance(event, dict) and event.get("by")
        )

    expert_memberships: dict[str, str] = {}
    if refs.assigned_framework_ids:
        membership_result = await session.execute(
            select(FrameworkAssignmentMembership).where(
                FrameworkAssignmentMembership.assignmentId.in_(list(refs.assigned_framework_ids)),
                FrameworkAssignmentMembership.membershipType == "primary_expert",
                FrameworkAssignmentMembership.status == "active",
            )
        )
        memberships: Sequence[FrameworkAssignmentMembership] = membership_result.scalars().all()
        for membership in memberships:
            expert_memberships[str(membership.assignmentId)] = str(membership.userId)
            refs.user_ids.add(str(membership.userId))
    return assignments, expert_memberships


async def hydrate_maps(
    session: AsyncSession, frameworks: list[DeploymentFramework]
) -> dict[str, dict[str, Any]]:
    """Batch-fetches every referenced User/DocumentExtraction/Comparison/Gap/Merge
    document for a list of frameworks and returns id-keyed lookup maps."""

    refs = _HydrationRefs()
    for fw in frameworks:
        _collect_framework_refs(fw, refs)

    assigned_frameworks, expert_memberships = await _fetch_assignment_maps(session, refs)
    users = await _fetch_by_ids(session, User, refs.user_ids)
    extractions = await _fetch_by_ids(session, DocumentExtraction, refs.extraction_ids)
    comparisons = await _fetch_by_ids(session, PackageComparison, refs.comparison_ids)
    gaps = await _fetch_by_ids(session, PackageGapAnalysis, refs.gap_ids)
    merges = await _fetch_by_ids(session, DeploymentPackageMerge, refs.merge_ids)

    return {
        "users": users,
        "extractions": extractions,
        "comparisons": comparisons,
        "gaps": gaps,
        "merges": merges,
        "assignedFrameworks": assigned_frameworks,
        "expertMemberships": expert_memberships,
    }


def format_uploaded_by(framework: Any, users: dict[str, User]) -> dict[str, Any]:
    user = users.get(str(framework.uploadedBy)) if framework.uploadedBy else None
    return data_format.format_user_ref(user, framework.uploadedBy)


def format_expert_review(expert_review: Any | None, users: dict[str, User]) -> dict[str, Any] | None:
    if not expert_review:
        return None
    expert = users.get(str(expert_review.assignedExpert)) if expert_review.assignedExpert else None
    return {
        "status": expert_review.status,
        "assignedExpert": data_format.format_optional_user_ref(expert, expert_review.assignedExpert),
        "requestedAt": expert_review.requestedAt,
        "reviewedAt": expert_review.reviewedAt,
        "comments": expert_review.comments,
    }


def _as_ai(raw: Any) -> AiExtractionInfo | None:
    if not raw:
        return None
    if isinstance(raw, AiExtractionInfo):
        return raw
    if isinstance(raw, dict):
        return AiExtractionInfo.model_validate(raw)
    return None


def format_document(
    doc: FrameworkPackageDocument | dict,
    extractions: dict[str, DocumentExtraction],
    users: dict[str, User],
    exclude_details: bool = False,
) -> dict[str, Any] | None:
    if not doc:
        return None
    if isinstance(doc, dict):
        doc = FrameworkPackageDocument.model_validate(doc)
    extraction = extractions.get(str(doc.aiExtraction)) if doc.aiExtraction else None
    uploader_id = str(doc.uploadedBy) if doc.uploadedBy else None
    uploader = users.get(uploader_id) if uploader_id else None
    ai = _as_ai(extraction.aiExtraction) if extraction else None

    ai_extraction = None
    if ai:
        ai_details = {} if exclude_details else {"statusHistory": ai.statusHistory, "controls": ai.controls}
        ai_extraction = {
            "status": ai.status,
            "timestamp": ai.timestamp,
            "message": ai.message,
            **ai_details,
        }

    return {
        "fileId": str(doc.fileId) if doc and getattr(doc, "fileId", None) else None,
        "fileUrl": doc.fileUrl,
        "fileHash": doc.fileHash,
        "originalFileName": doc.originalFileName,
        "fileSize": doc.fileSize,
        "fileType": doc.fileType,
        "fileVersion": doc.fileVersion,
        "aiExtraction": ai_extraction,
        "replicated": doc.replicated,
        "uploadedAt": doc.uploadedAt,
        "uploadedBy": _format_document_uploader(uploader, uploader_id),
    }


def _format_document_uploader(user: User | None, user_id: str | None) -> dict[str, Any] | None:
    if not user_id:
        return None
    return {
        "id": str(user.id) if user else user_id,
        "name": user.name if user else None,
        "email": user.email if user else None,
        "avatar": user.avatar if user else None,
    }


def _get(blob: Any, key: str, default: Any = None) -> Any:
    if blob is None:
        return default
    if isinstance(blob, dict):
        return blob.get(key, default)
    return getattr(blob, key, default)


def _format_gap_analysis(gap_data: Any, exclude_details: bool) -> dict[str, Any]:
    if gap_data:
        gap_results = _get(gap_data, "deployment_gap_results") or []
        total_points = 0
        reviewed_points = 0
        for match in gap_results:
            dp_matches = _get(match, "dp_matches") or []
            total_points += len(dp_matches)
            reviewed_points += sum(1 for p in dp_matches if (_get(p, "reviewComment") or "").strip())

        return {
            "status": _get(gap_data, "status"),
            "message": _get(gap_data, "message"),
            "timestamp": _get(gap_data, "timestamp"),
            "total_points": total_points,
            "reviewed_points": reviewed_points,
            **({} if exclude_details else {"deployment_gap_results": gap_results}),
        }
    return {
        "status": "pending",
        "message": None,
        "timestamp": None,
        "total_points": 0,
        "reviewed_points": 0,
        **({} if exclude_details else {"deployment_gap_results": []}),
    }


def _format_comparison(comp_data: Any, exclude_details: bool) -> dict[str, Any]:
    if comp_data:
        comp_results = _get(comp_data, "comparison_result") or []
        total_controls = 0
        reviewed_controls = 0
        for section in comp_results:
            controls = _get(section, "controls") or []
            total_controls += len(controls)
            reviewed_controls += sum(1 for c in controls if (_get(c, "reviewComment") or "").strip())

        return {
            "status": _get(comp_data, "status"),
            "message": _get(comp_data, "message"),
            "timestamp": _get(comp_data, "timestamp"),
            "comparison_time_seconds": _get(comp_data, "comparison_time_seconds"),
            "total_controls": total_controls,
            "reviewed_controls": reviewed_controls,
            **({} if exclude_details else {"comparison_result": comp_results}),
        }
    return {
        "status": "pending",
        "message": None,
        "timestamp": None,
        "comparison_time_seconds": None,
        "total_controls": 0,
        "reviewed_controls": 0,
        **({} if exclude_details else {"comparison_result": []}),
    }


def _format_merge_document(merge_data: Any, merge: Any, exclude_details: bool) -> dict[str, Any]:
    if not merge:
        details = {}  # type: ignore
        if not exclude_details:
            details["controls_data"] = []
            details["sourceDocuments"] = []

        return {
            "status": "pending",
            "message": msg.DEPLOYMENT_FRAMEWORK_MESSAGES["MERGE_PENDING"],
            "timestamp": None,
            **details,
        }

    details = {}
    if not exclude_details:
        source_docs = []
        if hasattr(merge, "mergeHistory") and merge.mergeHistory:
            source_docs = merge.mergeHistory
        details["controls_data"] = _get(merge_data, "controls_data") or [] if merge_data else []
        details["sourceDocuments"] = source_docs

    status = getattr(merge, "status", "pending")
    if status == "merged":
        message = msg.DEPLOYMENT_FRAMEWORK_MESSAGES["MERGE_COMPLETED_SUCCESS"]
    else:
        message = f"Merge {status}"
    updated_at = getattr(merge, "updatedAt", None)
    timestamp = updated_at.isoformat() if updated_at else None

    return {
        "status": status,
        "message": message,
        "timestamp": timestamp,
        **details,
    }


def format_package(
    pkg: PackageVersion | dict, maps: dict[str, dict[str, Any]], exclude_details: bool = False
) -> dict[str, Any] | None:
    if not pkg:
        return None
    if isinstance(pkg, dict):
        pkg = PackageVersion.model_validate(pkg)

    extractions = maps.get("extractions", {})
    users = maps.get("users", {})
    comparison = maps.get("comparisons", {}).get(str(pkg.comparison)) if pkg.comparison else None
    gap = maps.get("gaps", {}).get(str(pkg.gapAnalysis)) if pkg.gapAnalysis else None
    merge = maps.get("merges", {}).get(str(pkg.mergeDocument)) if pkg.mergeDocument else None

    comp_data = comparison.comparison if comparison else None
    gap_data = gap.gapAnalysis if gap else None

    if merge:
        merge_data = merge.controls or {}
    else:
        merge_data = None

    return {
        "packageVersion": pkg.packageVersion,
        "uploadedBy": (
            data_format.format_user_ref(
                users.get(str(pkg.uploadedBy)),
                str(pkg.uploadedBy),
            )
            if pkg.uploadedBy
            else None
        ),
        "type": pkg.type,
        "trigger": pkg.trigger,
        "status": pkg.status,
        "documents": [
            format_document(doc, extractions, users, exclude_details) for doc in (pkg.documents or [])
        ],
        "gapAnalysis": _format_gap_analysis(gap_data, exclude_details),
        "comparison": _format_comparison(comp_data, exclude_details),
        "mergeDocument": _format_merge_document(merge_data, merge, exclude_details),
        "expertReview": format_expert_review(pkg.expertReview, users),
        "createdAt": pkg.createdAt,
        "updatedAt": pkg.updatedAt,
    }


def _format_assignment_history(assignment: Any, users: dict[str, User]) -> list[dict[str, Any]]:
    history = []
    for event in assignment.assignmentHistory or []:
        if not isinstance(event, dict):
            continue
        actor_id = str(event["by"]) if event.get("by") else None
        actor = users.get(actor_id) if actor_id else None
        history.append(
            {
                "action": event.get("action"),
                "by": data_format.format_user_ref(actor, actor_id),
                "date": event.get("date"),
                "details": event.get("details", {}),
            }
        )
    return history


def _format_assigned_framework(
    assignment: Any, users: dict[str, User], expert_user_id: str | None = None
) -> dict[str, Any]:
    if not assignment:
        return {}

    expert = users.get(expert_user_id) if expert_user_id else None
    effective_subscription_status = assignment_subscription_status(assignment)
    return {
        "id": str(assignment.id) if getattr(assignment, "id", None) else None,
        "frameworkName": assignment.frameworkName,
        "frameworkCode": assignment.frameworkCode,
        "frameworkVersion": assignment.frameworkVersion,
        "status": assignment.status,
        "subscriptionStartsAt": assignment.subscriptionStartsAt,
        "subscriptionEndsAt": assignment.subscriptionEndsAt,
        "subscriptionStatus": assignment.subscriptionStatus,
        "effectiveSubscriptionStatus": effective_subscription_status,
        "isSubscriptionExpired": effective_subscription_status == "expired",
        "primaryExpert": (
            data_format.format_user_ref(expert, expert_user_id) if expert or expert_user_id else None
        ),
        "finalization": {"isFinalized": bool((assignment.finalization or {}).get("isFinalized"))},
        "assignmentHistory": _format_assignment_history(assignment, users),
    }


def format_deployment_framework(
    framework: Any, maps: dict[str, dict[str, Any]], exclude_details: bool = False
) -> dict[str, Any]:
    packages = coerce_packages(framework.packages)
    formatted_packages = [format_package(pkg, maps, exclude_details) for pkg in packages]
    formatted_packages.reverse()

    assigned_id = str(framework.assignedFrameworkId) if framework.assignedFrameworkId else None
    assigned_framework = maps.get("assignedFrameworks", {}).get(assigned_id) if assigned_id else None
    expert_user_id = maps.get("expertMemberships", {}).get(assigned_id) if assigned_id else None
    assigned_framework_dict = _format_assigned_framework(
        assigned_framework, maps.get("users", {}), expert_user_id=expert_user_id
    )

    return {
        "id": str(framework.id) if framework and getattr(framework, "id", None) else None,
        "tenantId": str(framework.tenantId) if framework and getattr(framework, "tenantId", None) else None,
        "frameworkName": framework.frameworkName,
        "frameworkId": (
            str(framework.frameworkId) if framework and getattr(framework, "frameworkId", None) else None
        ),
        "assignedFrameworkId": (
            str(framework.assignedFrameworkId)
            if framework and getattr(framework, "assignedFrameworkId", None)
            else None
        ),
        "frameworkCode": framework.frameworkCode,
        "frameworkVersion": framework.frameworkVersion,
        "currentPackageVersion": framework.currentPackageVersion,
        "packages": formatted_packages,
        "uploadedBy": format_uploaded_by(framework, maps.get("users", {})),
        "assignedFramework": assigned_framework_dict,
        "createdAt": framework.createdAt,
        "updatedAt": framework.updatedAt,
    }


def _derive_ai_status(statuses: list[str]) -> str:
    status = "pending"
    if "failed" in statuses:
        status = "failed"
    elif "processing" in statuses:
        status = "processing"
    elif "uploaded" in statuses:
        status = "uploaded"
    elif statuses and all(s == "extracted" for s in statuses):
        status = "extracted"
    elif "extracted" in statuses:
        status = "processing"
    return status


def _derive_ai_timestamp(resolved: list[Any]) -> Any:
    timestamps = []
    for e in resolved:
        ai = _as_ai(e.aiExtraction)
        if ai and ai.timestamp:
            timestamps.append(ai.timestamp)
    return max(timestamps) if timestamps else None


def derive_package_ai_extraction(
    current_package: PackageVersion | None, extractions: dict[str, DocumentExtraction]
) -> dict[str, Any] | None:
    docs = (current_package.documents if current_package else None) or []
    if not docs:
        return None

    resolved = [
        extractions[str(doc.aiExtraction)]
        for doc in docs
        if doc.aiExtraction and str(doc.aiExtraction) in extractions
    ]
    if not resolved:
        return None

    statuses = []
    for e in resolved:
        ai = _as_ai(e.aiExtraction)
        if ai and ai.status:
            statuses.append(str(ai.status).lower())

    status = _derive_ai_status(statuses)

    timestamp = _derive_ai_timestamp(resolved)

    return {"status": status, "timestamp": timestamp}


def _count_document_types(package: Any) -> tuple[int, list[str]]:
    if not package or not package.documents:
        return 0, []

    type_counts: dict[str, int] = {}
    for doc in package.documents:
        t = doc.fileType or "unknown"
        type_counts[t] = type_counts.get(t, 0) + 1

    return len(package.documents), [f"{count} {t}" for t, count in type_counts.items()]


def format_deployment_framework_list_item(framework: Any, maps: dict[str, dict[str, Any]]) -> dict[str, Any]:
    packages = coerce_packages(framework.packages)
    current_package = next(
        (p for p in packages if p.packageVersion == framework.currentPackageVersion),
        packages[0] if packages else None,
    )

    doc_count, doc_types = _count_document_types(current_package)

    return {
        "id": str(framework.id) if framework and getattr(framework, "id", None) else None,
        "tenantId": str(framework.tenantId) if framework and getattr(framework, "tenantId", None) else None,
        "frameworkName": framework.frameworkName,
        "frameworkId": (
            str(framework.frameworkId) if framework and getattr(framework, "frameworkId", None) else None
        ),
        "frameworkCode": framework.frameworkCode,
        "frameworkVersion": framework.frameworkVersion,
        "currentPackageVersion": framework.currentPackageVersion,
        "document": {
            "count": doc_count,
            "types": doc_types,
        },
        "package": {
            "type": current_package.type if current_package else None,
            "trigger": current_package.trigger if current_package else None,
            "status": current_package.status if current_package else None,
            "packageCount": len(packages),
        },
        "requestReview": format_expert_review(
            current_package.expertReview if current_package else None, maps.get("users", {})
        ),
        "aiExtraction": derive_package_ai_extraction(current_package, maps.get("extractions", {})),
        "uploadedBy": format_uploaded_by(framework, maps.get("users", {})),
        "createdAt": framework.createdAt,
    }
