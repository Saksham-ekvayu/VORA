"""Port of deployment-framework-service-main/src/helpers/framework-assignment.helper.js."""

from datetime import datetime
from typing import Any

from sqlalchemy import or_, select
from vora_shared import data_format
from vora_shared.data_format import utcnow as _utcnow
from vora_shared.framework_access import assignment_subscription_filter, assignment_subscription_status
from vora_shared.models import FrameworkAssignment, Organization
from vora_shared.models.deployment_framework import PackageVersion
from vora_shared.models.framework_assignment import (
    AssignmentControl,
    AssignmentDeploymentPoint,
    AssignmentFinalization,
    AssignmentSection,
)
from vora_shared.models.user import User
from vora_shared.responses import error
from vora_shared.roles import (
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_IT_ADMIN,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
)


def now() -> datetime:
    return _utcnow()


def framework_helper_documents(documents: list[Any] | None) -> list[dict[str, Any]]:
    return [item if isinstance(item, dict) else item.model_dump(mode="json") for item in (documents or [])]


def invalid_weightage_controls(sections: list[Any]) -> list[dict[str, Any]]:
    invalid = []
    for section in sections or []:
        if not isinstance(section, dict):
            continue
        for control in section.get("controls", []):
            value = control.get("customization", {}).get("weightage", {}).get("organization_weightage")
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not 1 <= value <= 10:
                invalid.append(
                    {
                        "section": section.get("name"),
                        "control": control.get("name"),
                        "controlId": control.get("id"),
                        "organization_weightage": value,
                    }
                )
    return invalid


def not_found(resource: str = "Resource"):
    return error(f"{resource} not found", 404)


async def hydrate_user_refs(
    session, assignments: list[FrameworkAssignment], memberships: dict | None = None
) -> dict[str, User]:
    user_ids = _assignment_user_ids(assignments)
    for membership in (memberships or {}).values():
        if membership.userId:
            user_ids.add(str(membership.userId))
    if not user_ids:
        return {}
    users = (await session.execute(select(User).where(User.id.in_(list(user_ids))))).scalars().all()
    return {str(user.id): user for user in users}


_EVENT_DETAIL_USER_KEYS = (
    "previousAuditorId",
    "newAuditorId",
    "previousExpertId",
    "newExpertId",
    "previousItAdminId",
    "newItAdminId",
    "previousOrgFrameworkSpecialistId",
    "newOrgFrameworkSpecialistId",
)


def _extract_assignment_event_user_ids(history: list[Any] | None) -> set[str]:
    ids: set[str] = set()
    for event in history or []:
        if not isinstance(event, dict):
            continue
        if event.get("by"):
            ids.add(str(event["by"]))
        details = event.get("details")
        if not isinstance(details, dict):
            continue
        ids.update(str(details[key]) for key in _EVENT_DETAIL_USER_KEYS if details.get(key))
    return ids


def _assignment_user_ids(assignments: list[FrameworkAssignment]) -> set[str]:
    ids = set()
    for assignment in assignments:
        finalization = as_finalization(assignment.finalization) if assignment.finalization else None
        if finalization and finalization.finalizedBy:
            ids.add(str(finalization.finalizedBy))
        if assignment.uploadedBy:
            ids.add(str(assignment.uploadedBy))
        if assignment.assignedAuditorId:
            ids.add(str(assignment.assignedAuditorId))
        ids.update(_extract_assignment_event_user_ids(assignment.assignmentHistory))
    return ids


async def hydrate_organizations(session, assignments: list[FrameworkAssignment]) -> dict[str, Organization]:
    organization_ids = {str(item.organizationId) for item in assignments if item.organizationId}
    if not organization_ids:
        return {}
    records = (
        (await session.execute(select(Organization).where(Organization.id.in_(list(organization_ids)))))
        .scalars()
        .all()
    )
    return {str(organization.id): organization for organization in records}


def transform_assignment(
    doc: FrameworkAssignment, organizations: dict, users: dict, memberships: dict | None = None
) -> dict[str, Any]:
    organization = organizations.get(str(doc.organizationId)) if doc.organizationId else None
    finalization = as_finalization(doc.finalization)
    finalized_by = users.get(str(finalization.finalizedBy)) if finalization.finalizedBy else None
    formatted = format_assignment_response(doc, organization, finalized_by)
    formatted["assignmentHistory"] = format_assignment_history(doc.assignmentHistory or [], users)
    memberships = memberships or {}
    auditor_membership = memberships.get((str(doc.id), "primary_auditor"))
    expert_membership = memberships.get((str(doc.id), "primary_expert"))
    it_admin_membership = memberships.get((str(doc.id), "primary_it_admin"))
    org_framework_specialist_membership = memberships.get((str(doc.id), "primary_specialist"))
    if auditor_membership:
        auditor_ref = data_format.format_optional_user_ref(
            users.get(str(auditor_membership.userId)), auditor_membership.userId
        )
    else:
        auditor_ref = resolve_fallback_auditor_ref(users, doc.assignedAuditorId)
    
    # Use role-based keys consistently
    formatted[ROLE_ORG_AUDITOR] = auditor_ref
    formatted[ROLE_ORG_EXPERT] = (
        data_format.format_optional_user_ref(
            users.get(str(expert_membership.userId)), expert_membership.userId
        )
        if expert_membership
        else None
    )
    formatted[ROLE_ORG_IT_ADMIN] = (
        data_format.format_optional_user_ref(
            users.get(str(it_admin_membership.userId)), it_admin_membership.userId
        )
        if it_admin_membership
        else None
    )
    formatted[ROLE_ORG_FRAMEWORK_SPECIALIST] = (
        data_format.format_optional_user_ref(
            users.get(str(org_framework_specialist_membership.userId)),
            org_framework_specialist_membership.userId,
        )
        if org_framework_specialist_membership
        else None
    )
    
    # Also include membership objects with original keys for backward compatibility
    formatted["primaryAuditorMembership"] = format_membership(auditor_membership)
    formatted["primaryExpertMembership"] = format_membership(expert_membership)
    formatted["primaryItAdminMembership"] = format_membership(it_admin_membership)
    formatted["primaryOrgFrameworkSpecialistMembership"] = format_membership(
        org_framework_specialist_membership
    )
    return formatted


def format_membership(membership):
    if not membership:
        return None
    return {
        "id": str(membership.id),
        "userId": str(membership.userId),
        "membershipType": membership.membershipType,
        "status": membership.status,
        "effectiveFrom": membership.effectiveFrom,
        "effectiveUntil": membership.effectiveUntil,
        "reason": membership.reason,
    }


def revoke_live_deployment_packages(deployment_frameworks: list[Any]) -> None:

    for deployment in deployment_frameworks:
        updated_packages, changed = _revoke_live_packages(deployment.packages or [])
        if changed:
            deployment.packages = updated_packages
            deployment.updatedAt = now()


def _revoke_live_packages(packages: list[Any]) -> tuple[list[dict[str, Any]], bool]:
    updated = []
    changed = False
    for item in packages:
        package = PackageVersion.model_validate(item) if isinstance(item, dict) else item
        if getattr(package, "status", None) == "live":
            package.status = "revoked"
            package.type = "archived"
            package.updatedAt = now()
            changed = True
        updated.append(package.model_dump(mode="json", by_alias=True, exclude_none=True))
    return updated, changed


def as_finalization(raw: Any) -> AssignmentFinalization:
    if isinstance(raw, AssignmentFinalization):
        return raw
    return AssignmentFinalization.model_validate(raw or {})


def format_organization(organization: Any | None) -> dict[str, Any] | None:
    if not organization:
        return None
    is_populated = hasattr(organization, "name")
    if is_populated:
        return {
            "id": str(organization.id) if organization and getattr(organization, "id", None) else None,
            "tenantId": getattr(organization, "tenantId", None),
            "name": getattr(organization, "name", None),
            "email": getattr(organization, "email", None),
            "phone": getattr(organization, "phone", None),
            "isActive": getattr(organization, "isActive", None),
            "avatar": getattr(organization, "avatar", None),
        }
    return {
        "id": organization,
        "tenantId": None,
        "name": None,
        "email": None,
        "phone": None,
        "isActive": None,
        "avatar": None,
    }


def resolve_fallback_auditor_ref(users: dict, assigned_auditor_id: Any) -> dict[str, Any] | None:
    user = users.get(str(assigned_auditor_id)) if assigned_auditor_id else None
    return data_format.format_optional_user_ref(user, assigned_auditor_id)


def _format_event_details(details: dict, users_dict: dict[str, User]) -> dict[str, Any]:
    formatted_details = dict(details)
    field_mappings = [
        ("previousAuditorId", "previousAuditor"),
        ("newAuditorId", "newAuditor"),
        ("previousExpertId", "previousExpert"),
        ("newExpertId", "newExpert"),
        ("previousItAdminId", "previousItAdmin"),
        ("newItAdminId", "newItAdmin"),
        ("previousOrgFrameworkSpecialistId", "previousOrgFrameworkSpecialist"),
        ("newOrgFrameworkSpecialistId", "newOrgFrameworkSpecialist"),
    ]
    for id_key, target_key in field_mappings:
        val = formatted_details.get(id_key)
        if val:
            formatted_details[target_key] = data_format.format_user_ref(users_dict.get(str(val)), str(val))
    return formatted_details


def format_assignment_history(history: list[Any] | None, users_dict: dict[str, User]) -> list[dict[str, Any]]:
    if not history:
        return []
    formatted = []
    for evt in history:
        if isinstance(evt, dict):
            by_id = str(evt.get("by")) if evt.get("by") else None
            user_ref = users_dict.get(by_id) if by_id else None
            details = _format_event_details(dict(evt.get("details") or {}), users_dict)
            formatted.append(
                {
                    "action": evt.get("action"),
                    "by": data_format.format_optional_user_ref(user_ref, by_id),
                    "date": evt.get("date"),
                    "details": details,
                }
            )
    return formatted


def format_deployment_point(dp: AssignmentDeploymentPoint) -> dict[str, Any]:
    return {
        "id": str(dp.id) if dp and getattr(dp, "id", None) else None,
        "name": dp.name,
        "status": dp.status,
        "path": dp.path or "",
        "weightage": {
            "framework_weightage": dp.weightage.framework_weightage if dp.weightage else 0,
            "organization_weightage": dp.weightage.organization_weightage if dp.weightage else 0,
        },
        "score": dp.score or 0,
        "remark": dp.remark or "",
    }


def format_control(control: AssignmentControl) -> dict[str, Any]:
    return {
        "id": str(control.id) if control and getattr(control, "id", None) else None,
        "name": control.name,
        "description": control.description or "",
        "deployment_points": [format_deployment_point(dp) for dp in (control.deployment_points or [])],
        "customization": _format_control_customization(control.customization),
    }


def _format_control_customization(customization):
    if not customization:
        return None
    return {
        "source": customization.source or "system",
        "addedBy": customization.addedBy,
        "addedAt": customization.addedAt,
        "updatedAt": customization.updatedAt,
        "is_applicable": customization.is_applicable if customization.is_applicable is not None else True,
        "weightage": _format_control_weightage(customization.weightage),
    }


def _format_control_weightage(weightage):
    return {
        "framework_weightage": weightage.framework_weightage if weightage else 0,
        "organization_weightage": weightage.organization_weightage if weightage else 0,
    }


def format_section(section: AssignmentSection) -> dict[str, Any]:
    return {
        "id": str(section.id) if section and getattr(section, "id", None) else None,
        "name": section.name,
        "controls": [format_control(c) for c in (section.controls or [])],
    }


def format_assignment_response(
    doc: Any,
    organization: Any | None,
    finalized_by_user: User | None,
) -> dict[str, Any]:
    fin = as_finalization(doc.finalization)
    return {
        "id": str(doc.id) if doc and getattr(doc, "id", None) else None,
        "tenantId": str(doc.tenantId) if doc and getattr(doc, "tenantId", None) else None,
        "frameworkId": str(doc.frameworkId) if doc and getattr(doc, "frameworkId", None) else None,
        "frameworkCode": doc.frameworkCode,
        "frameworkName": doc.frameworkName,
        "frameworkVersion": doc.frameworkVersion,
        "frameworkCategoryId": (
            str(doc.frameworkCategoryId) if doc and getattr(doc, "frameworkCategoryId", None) else None
        ),
        "organization": format_organization(organization),
        "status": doc.status,
        "subscriptionStartsAt": doc.subscriptionStartsAt,
        "subscriptionEndsAt": doc.subscriptionEndsAt,
        "subscriptionStatus": assignment_subscription_status(doc),
        "subscriptionHistory": getattr(doc, "subscriptionHistory", []),
        "assignmentHistory": getattr(doc, "assignmentHistory", []),
        "finalization": {
            "isFinalized": fin.isFinalized if fin else False,
            "approvalStatus": fin.approvalStatus if fin else "not_submitted",
            "submittedBy": fin.submittedBy if fin else None,
            "submittedAt": fin.submittedAt if fin else None,
            "finalizedBy": data_format.format_optional_user_ref(
                finalized_by_user, fin.finalizedBy if fin else None
            ),
            "finalizedAt": fin.finalizedAt if fin else None,
        },
        "assignedAt": doc.createdAt,
    }


def format_assignment_detail_response(
    doc: Any,
    organization: Any | None,
    uploaded_by_user: User | None,
    finalized_by_user: User | None,
) -> dict[str, Any]:
    fin = as_finalization(doc.finalization)
    return _format_assignment_detail_payload(doc, organization, uploaded_by_user, finalized_by_user, fin)


def _format_assignment_detail_payload(doc, organization, uploaded_by_user, finalized_by_user, fin):
    return {
        "id": str(doc.id) if doc and getattr(doc, "id", None) else None,
        "tenantId": str(doc.tenantId) if doc and getattr(doc, "tenantId", None) else None,
        "frameworkId": str(doc.frameworkId) if doc and getattr(doc, "frameworkId", None) else None,
        "frameworkCode": doc.frameworkCode,
        "frameworkName": doc.frameworkName,
        "frameworkVersion": doc.frameworkVersion,
        "sections": doc.sections or [],
        "documents": doc.documents or [],
        "organization": format_organization(organization),
        "uploadedBy": data_format.format_optional_user_ref(
            uploaded_by_user, getattr(doc, "uploadedBy", None)
        ),
        "status": doc.status,
        "subscriptionStartsAt": doc.subscriptionStartsAt,
        "subscriptionEndsAt": doc.subscriptionEndsAt,
        "subscriptionStatus": assignment_subscription_status(doc),
        "subscriptionHistory": getattr(doc, "subscriptionHistory", []),
        "assignmentHistory": getattr(doc, "assignmentHistory", []),
        "finalization": {
            "isFinalized": fin.isFinalized if fin else False,
            "approvalStatus": fin.approvalStatus if fin else "not_submitted",
            "submittedBy": fin.submittedBy if fin else None,
            "submittedAt": fin.submittedAt if fin else None,
            "finalizedBy": data_format.format_optional_user_ref(
                finalized_by_user, fin.finalizedBy if fin else None
            ),
            "finalizedAt": fin.finalizedAt if fin else None,
        },
        "createdAt": doc.createdAt,
        "updatedAt": doc.updatedAt,
    }


def resolve_status_label(assignment_status: str | None, finalization_status: str | None) -> str:
    if assignment_status == "revoked":
        return "Revoked"
    if finalization_status == "finalized":
        return "Finalized"
    if finalization_status == "pending":
        return "Pending"
    return "Assigned"


def build_assignment_base_filters(
    tenant_id: str | None,
    assignment_status: str | None,
    finalization_status: str | None,
    subscription_status: str | None = None,
) -> dict[str, Any]:
    """Returns SQLAlchemy filter clauses (not Mongo dict filters)."""
    filters = [FrameworkAssignment.tenantId == tenant_id] if tenant_id else []
    status_error = _append_assignment_status(filters, assignment_status, FrameworkAssignment)
    if status_error:
        return status_error
    finalization_error = _append_finalization_status(filters, finalization_status, FrameworkAssignment, or_)
    if finalization_error:
        return finalization_error
    subscription_error = _append_subscription_status(filters, subscription_status, FrameworkAssignment)
    return subscription_error or {"filters": filters}


def _append_subscription_status(filters, status, assignment_model):
    if not status:
        return None
    valid_statuses = ("active", "expired", "scheduled", "revoked", "incomplete")
    if status not in valid_statuses:
        return {"invalidField": "subscriptionStatus"}

    filters.append(assignment_subscription_filter(assignment_model, status, _utcnow()))
    return None


def _append_assignment_status(filters, status, assignment_model):
    if not status:
        return None
    if status not in ("assigned", "revoked"):
        return {"invalidField": "assignmentStatus"}
    filters.append(assignment_model.status == status)
    return None


def _append_finalization_status(filters, status, assignment_model, or_fn):
    if not status:
        return None
    if status not in ("finalized", "pending"):
        return {"invalidField": "finalizationStatus"}
    finalized = assignment_model.finalization["isFinalized"].as_boolean()
    if status == "finalized":
        filters.append(finalized.is_(True))
    else:
        filters.append(or_fn(finalized.is_(False), finalized.is_(None)))
    return None
