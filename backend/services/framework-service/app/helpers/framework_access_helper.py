"""Framework-service authorization guards layered on shared category checks."""

from sqlalchemy import select
from vora_shared import messages as msg
from vora_shared.framework_access import (
    assignment_subscription_error,
)
from vora_shared.framework_access import validate_framework_category_access as _validate_category
from vora_shared.models import FrameworkAssignmentMembership
from vora_shared.responses import error
from vora_shared.roles import (
    ROLE_GLOBAL_EXPERT,
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_SUPERADMIN,
)

from app.helpers.framework_assignment_helper import as_finalization


async def validate_category_access(session, category_id, user):
    result = await _validate_category(session, category_id, user)
    messages = {
        "category_not_found": ("CATEGORY_NOT_FOUND", 404),
        "category_inactive": ("CATEGORY_INACTIVE", 409),
        "role_forbidden": ("GLOBAL_EXPERT_UPLOAD_ONLY", 403),
        "category_access_denied": ("CATEGORY_ACCESS_DENIED", 403),
    }
    key, status_code = messages[result] if result else (None, None)
    return error(msg.FRAMEWORK_MESSAGES[key], status_code) if key else None


def require_framework_manager(user):
    return _framework_manager_role_error(user)


def _framework_manager_role_error(user):
    if user.role in (ROLE_GLOBAL_EXPERT, ROLE_SUPERADMIN):
        return None
    return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_ADMIN_ONLY"], 403)


def require_framework_specialist_or_approver(ctx):
    if ctx.user.role in (ROLE_ORG_FRAMEWORK_SPECIALIST, ROLE_ORG_EXPERT, ROLE_ORG_AUDITOR, ROLE_ORG_ADMIN, ROLE_SUPERADMIN):
        return None
    return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ORG_SPECIALIST_OR_APPROVER_ONLY"], 403)


def _org_auditor_role_error(ctx):
    if ctx.user.role == ROLE_ORG_AUDITOR:
        return None
    return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ORG_AUDITOR_ONLY"], 403)


def _tenant_context_error(ctx):
    if ctx.tenant_id:
        return None
    return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["TENANT_CONTEXT_REQUIRED"], 403)


def require_assignment_administrator(ctx, tenant_id: str | None = None):
    failure = _assignment_admin_role_error(ctx)
    if failure:
        return failure
    return _assignment_admin_tenant_error(ctx, tenant_id)


def require_assignment_auditor_manager(ctx):
    if ctx.user.role != ROLE_ORG_ADMIN:
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ORG_ADMIN_ONLY"], 403)
    if not ctx.tenant_id:
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["TENANT_CONTEXT_REQUIRED"], 403)
    return None


def require_deployment_assignment_picker(ctx):
    if ctx.user.role not in (ROLE_ORG_ADMIN, ROLE_ORG_AUDITOR):
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ORG_ACCESS_DENIED"], 403)
    return _tenant_context_error(ctx)


def _assignment_admin_role_error(ctx):
    if ctx.user.role in (ROLE_SUPERADMIN, ROLE_ORG_ADMIN):
        return None
    return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ORG_ADMIN_ONLY"], 403)


def _assignment_admin_tenant_error(ctx, tenant_id):
    if ctx.user.role == ROLE_SUPERADMIN:
        return None
    if ctx.tenant_id and (not tenant_id or str(tenant_id) == str(ctx.tenant_id)):
        return None
    return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ORG_ACCESS_DENIED"], 403)


ASSIGNMENT_VIEWER_ROLES = (
    ROLE_SUPERADMIN,
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
)


def require_assignment_viewer(ctx):
    if ctx.user.role not in ASSIGNMENT_VIEWER_ROLES:
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ORG_ACCESS_DENIED"], 403)
    if ctx.user.role == ROLE_SUPERADMIN:
        return None
    if not ctx.tenant_id:
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["TENANT_CONTEXT_REQUIRED"], 403)
    return None


async def validate_assignment_scope(session, assignment, ctx):
    failure = require_assignment_viewer(ctx)
    if failure:
        return failure
    failure = _assignment_tenant_scope_error(assignment, ctx)
    if failure:
        return failure
    if ctx.user.role in (ROLE_SUPERADMIN, ROLE_ORG_ADMIN):
        return None

    if ctx.user.role == ROLE_ORG_AUDITOR:
        return await _validate_auditor_assignment_scope(session, assignment, ctx)
    if ctx.user.role == ROLE_ORG_EXPERT:
        return await _validate_expert_assignment_scope(session, assignment, ctx)
    if ctx.user.role == ROLE_ORG_FRAMEWORK_SPECIALIST:
        return await _validate_specialist_assignment_scope(session, assignment, ctx)

    return None


async def _validate_auditor_assignment_scope(session, assignment, ctx):
    if str(assignment.assignedAuditorId or "") == str(ctx.user.id):
        return None
    membership = await _active_assignment_membership(session, assignment, ctx, "primary_auditor")
    if membership:
        return None
    return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_SCOPE_DENIED"], 404)


async def _validate_expert_assignment_scope(session, assignment, ctx):
    membership = await _active_assignment_membership(session, assignment, ctx, "primary_expert")
    if membership:
        return None
    return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_SCOPE_DENIED"], 404)


async def _validate_specialist_assignment_scope(session, assignment, ctx):
    membership = await _active_assignment_membership(session, assignment, ctx, "primary_specialist")
    if membership:
        return None
    return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_SCOPE_DENIED"], 404)


async def _active_assignment_membership(session, assignment, ctx, membership_type):
    return await session.scalar(
        select(FrameworkAssignmentMembership).where(
            FrameworkAssignmentMembership.assignmentId == str(assignment.id),
            FrameworkAssignmentMembership.tenantId == str(assignment.tenantId),
            FrameworkAssignmentMembership.userId == str(ctx.user.id),
            FrameworkAssignmentMembership.membershipType == membership_type,
            FrameworkAssignmentMembership.status == "active",
        )
    )


def _assignment_scope_error(assignment, ctx):
    failure = _assignment_tenant_scope_error(assignment, ctx)
    if failure:
        return failure
    failure = _assignment_auditor_owner_error(assignment, ctx)
    if failure:
        return failure
    if assignment.status == "revoked":
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["REVOKED_ASSIGNMENT_UNAVAILABLE"], 409)
    return None


def _assignment_auditor_owner_error(assignment, ctx):
    if ctx.user.role != ROLE_ORG_AUDITOR:
        return None
    if str(assignment.assignedAuditorId or "") == str(ctx.user.id):
        return None

    if as_finalization(assignment.finalization).isFinalized:
        return None
    return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_SCOPE_DENIED"], 404)


def _assignment_tenant_scope_error(assignment, ctx):
    if ctx.user.role != ROLE_SUPERADMIN and str(assignment.tenantId) != str(ctx.tenant_id):
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_SCOPE_DENIED"], 404)
    return None


async def validate_assignment_editable(session, assignment, ctx):
    # Allow Org Framework Specialist to edit assignments before any approval stage
    if ctx.user.role == ROLE_ORG_FRAMEWORK_SPECIALIST:
        return None
    
    finalization = as_finalization(assignment.finalization)
    if finalization.approvalStatus == "pending_expert_approval":
        failure = await _validate_pending_expert_edit(session, assignment, ctx)
    elif finalization.approvalStatus == "pending_auditor_approval":
        failure = await _validate_pending_auditor_edit(session, assignment, ctx)
    else:
        failure = _validate_auditor_edit(assignment, ctx)
    if failure:
        return failure

    failure = _assignment_active_error(assignment)
    if failure:
        return failure

    subscription_error = assignment_subscription_error(assignment)
    if subscription_error:
        messages = {
            "assignment_subscription_scheduled": "This framework subscription has not started yet.",
            "assignment_subscription_expired": "This framework subscription has expired. Access is read-only.",
            "assignment_subscription_incomplete": "This framework subscription has an incomplete date range.",
        }
        return error(messages[subscription_error], 409)
    return _assignment_finalized_error(assignment)


async def _validate_pending_expert_edit(session, assignment, ctx):
    if ctx.user.role != ROLE_ORG_EXPERT:
        return error("Only the assigned Expert may edit controls while approval is pending.", 403)
    failure = _assignment_tenant_scope_error(assignment, ctx)
    if failure:
        return failure
    membership = await _active_assignment_membership(session, assignment, ctx, "primary_expert")
    if not membership:
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_SCOPE_DENIED"], 404)
    return None


async def _validate_pending_auditor_edit(session, assignment, ctx):
    if ctx.user.role != ROLE_ORG_AUDITOR:
        return error("Only the assigned Auditor may edit controls while approval is pending.", 403)
    failure = _assignment_tenant_scope_error(assignment, ctx)
    if failure:
        return failure
    membership = await _active_assignment_membership(session, assignment, ctx, "primary_auditor")
    if not membership:
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_SCOPE_DENIED"], 404)
    return None


def _validate_auditor_edit(assignment, ctx):
    failure = require_org_auditor(ctx)
    if failure:
        return failure
    return _assignment_scope_error(assignment, ctx)


def _assignment_active_error(assignment):
    if assignment.status == "assigned":
        return None
    return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ACTIVE_ASSIGNMENT_REQUIRED"], 409)


def _assignment_finalized_error(assignment):

    finalization = as_finalization(assignment.finalization)
    if finalization.isFinalized:
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_FINALIZED_IMMUTABLE"], 409)
    return None


def has_applicable_control(sections) -> bool:
    return any(
        (control.get("customization") or {}).get("is_applicable", True) is not False
        for section in sections or []
        for control in section.get("controls", [])
    )
