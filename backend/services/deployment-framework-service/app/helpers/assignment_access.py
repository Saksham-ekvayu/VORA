"""Guards for deployment frameworks sourced from customer assignments."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from vora_shared import messages as msg
from vora_shared.framework_access import (
    AssignedFrameworkValidationOptions,
    validate_assigned_framework_state,
)
from vora_shared.models.deployment_framework import DeploymentFramework
from vora_shared.models.framework_assignment import FrameworkAssignment
from vora_shared.models.framework_assignment_membership import FrameworkAssignmentMembership
from vora_shared.models.user import User
from vora_shared.responses import error
from vora_shared.roles import (
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_ORG_IT_ADMIN,
)


@dataclass(frozen=True)
class AssignmentAccessOptions:
    allow_revoked: bool = False
    allow_unfinalized: bool = False
    for_write: bool = False
    user: Any = None


OwnershipRequirement = tuple[Callable[[Any, str, str, str], Awaitable[bool]], str]


async def check_auditor_ownership(session, assignment_id: str, tenant_id: str, user_id: str) -> bool:
    """Check if the given user is the assigned auditor for the framework assignment."""
    if not assignment_id:
        return False
    membership = await session.scalar(
        select(FrameworkAssignmentMembership).where(
            FrameworkAssignmentMembership.assignmentId == str(assignment_id),
            FrameworkAssignmentMembership.tenantId == str(tenant_id),
            FrameworkAssignmentMembership.userId == str(user_id),
            FrameworkAssignmentMembership.membershipType == "primary_auditor",
            FrameworkAssignmentMembership.status == "active",
        )
    )
    if membership:
        return True
    assignment = await session.get(FrameworkAssignment, str(assignment_id))
    return bool(assignment and str(assignment.assignedAuditorId or "") == str(user_id))


async def check_it_admin_ownership(session, assignment_id: str, tenant_id: str, user_id: str) -> bool:
    """Check if the given user is the active Primary Org IT Admin for the assignment."""
    if not assignment_id:
        return False
    membership = await session.scalar(
        select(FrameworkAssignmentMembership.id)
        .join(
            FrameworkAssignment,
            FrameworkAssignment.id == FrameworkAssignmentMembership.assignmentId,
        )
        .where(
            FrameworkAssignmentMembership.assignmentId == str(assignment_id),
            FrameworkAssignmentMembership.tenantId == str(tenant_id),
            FrameworkAssignmentMembership.userId == str(user_id),
            FrameworkAssignmentMembership.membershipType == "primary_it_admin",
            FrameworkAssignmentMembership.status == "active",
            FrameworkAssignment.tenantId == str(tenant_id),
            FrameworkAssignment.status == "assigned",
            FrameworkAssignment.isDeleted.is_(False),
        )
    )
    return bool(membership)


async def check_framework_specialist_ownership(
    session, assignment_id: str, tenant_id: str, user_id: str
) -> bool:
    """Check if the user is the active Primary Org Framework Specialist."""
    if not assignment_id:
        return False
    membership = await session.scalar(
        select(FrameworkAssignmentMembership.id)
        .join(
            FrameworkAssignment,
            FrameworkAssignment.id == FrameworkAssignmentMembership.assignmentId,
        )
        .where(
            FrameworkAssignmentMembership.assignmentId == str(assignment_id),
            FrameworkAssignmentMembership.tenantId == str(tenant_id),
            FrameworkAssignmentMembership.userId == str(user_id),
            FrameworkAssignmentMembership.membershipType == "primary_specialist",
            FrameworkAssignmentMembership.status == "active",
            FrameworkAssignment.tenantId == str(tenant_id),
            FrameworkAssignment.status == "assigned",
            FrameworkAssignment.isDeleted.is_(False),
        )
    )
    return bool(membership)


async def resolve_it_admin_deployment_framework_ids(session, tenant_id: str, user) -> set[str] | None:
    """Return assignment-scoped deployment framework IDs for either setup role."""
    if not user or user.role not in {ROLE_ORG_IT_ADMIN, ROLE_ORG_FRAMEWORK_SPECIALIST}:
        return None
    membership_type = "primary_it_admin" if user.role == ROLE_ORG_IT_ADMIN else "primary_specialist"
    rows = await session.execute(
        select(DeploymentFramework.id)
        .join(
            FrameworkAssignment,
            FrameworkAssignment.id == DeploymentFramework.assignedFrameworkId,
        )
        .join(
            FrameworkAssignmentMembership,
            FrameworkAssignmentMembership.assignmentId == FrameworkAssignment.id,
        )
        .where(
            DeploymentFramework.tenantId == str(tenant_id),
            FrameworkAssignment.tenantId == str(tenant_id),
            FrameworkAssignment.status == "assigned",
            FrameworkAssignment.isDeleted.is_(False),
            FrameworkAssignmentMembership.tenantId == str(tenant_id),
            FrameworkAssignmentMembership.userId == str(user.id),
            FrameworkAssignmentMembership.membershipType == membership_type,
            FrameworkAssignmentMembership.status == "active",
        )
    )
    return {str(df_id) for (df_id,) in rows.all() if df_id}


async def resolve_assigned_expert(
    session, assignment_id: str, tenant_id: str
) -> tuple[User | None, str | None]:
    """Resolve the active primary Org Expert assigned to the framework assignment."""
    if not assignment_id:
        return None, "ASSIGNMENT_NOT_FOUND"
    membership = await session.scalar(
        select(FrameworkAssignmentMembership).where(
            FrameworkAssignmentMembership.assignmentId == str(assignment_id),
            FrameworkAssignmentMembership.tenantId == str(tenant_id),
            FrameworkAssignmentMembership.membershipType == "primary_expert",
            FrameworkAssignmentMembership.status == "active",
        )
    )
    if not membership:
        return None, "NO_ASSIGNED_EXPERT"
    expert_user = await session.scalar(
        select(User).where(
            User.id == str(membership.userId),
            User.isActive.is_(True),
            User.role == ROLE_ORG_EXPERT,
            User.tenantId == str(tenant_id),
        )
    )
    if not expert_user:
        return None, "ASSIGNED_EXPERT_INACTIVE"
    return expert_user, None


async def assigned_framework_error(
    session,
    deployment_framework,
    tenant_id,
    options: AssignmentAccessOptions | None = None,
):
    options = options or AssignmentAccessOptions()
    assignment_id = str(deployment_framework.assignedFrameworkId or "")
    if not assignment_id or assignment_id == str(deployment_framework.id):
        return None
    err = await _assignment_error(
        session,
        assignment_id,
        tenant_id,
        require_finalized=True,
        options=options,
    )
    if err:
        return err
    return await _assigned_user_access_error(session, assignment_id, tenant_id, options)


async def _assigned_user_access_error(session, assignment_id, tenant_id, options):
    user = options.user
    if user and user.role == ROLE_ORG_IT_ADMIN:
        return await _require_assignment_ownership(
            session,
            assignment_id,
            tenant_id,
            str(user.id),
            (
                check_it_admin_ownership,
                "You are not the assigned Primary Org IT Admin for this framework assignment.",
            ),
        )
    if user and user.role == ROLE_ORG_FRAMEWORK_SPECIALIST:
        return await _require_assignment_ownership(
            session,
            assignment_id,
            tenant_id,
            str(user.id),
            (
                check_framework_specialist_ownership,
                "You are not the assigned Primary Org Framework Specialist for this framework assignment.",
            ),
        )
    if options.for_write and user and user.role == ROLE_ORG_AUDITOR:
        return await _require_assignment_ownership(
            session,
            assignment_id,
            tenant_id,
            str(user.id),
            (
                check_auditor_ownership,
                "You are not the assigned auditor for this framework assignment.",
            ),
        )
    return None


async def _require_assignment_ownership(
    session, assignment_id, tenant_id, user_id, requirement: OwnershipRequirement
):
    ownership_check, message = requirement
    is_owner = await ownership_check(session, assignment_id, tenant_id, user_id)
    return None if is_owner else error(message, 403)


async def new_deployment_assignment_error(
    session,
    assignment_id,
    tenant_id,
    options: AssignmentAccessOptions | None = None,
):
    options = options or AssignmentAccessOptions()
    if not assignment_id:
        return None
    err = await _assignment_error(
        session, str(assignment_id), tenant_id, require_finalized=True, options=options
    )
    if err:
        return err

    if options.for_write and options.user and options.user.role == ROLE_ORG_AUDITOR:
        is_owner = await check_auditor_ownership(session, str(assignment_id), tenant_id, str(options.user.id))
        if not is_owner:
            return error(
                "You are not the assigned auditor for this framework assignment.",
                403,
            )
    return None


async def _assignment_error(
    session,
    assignment_id,
    tenant_id,
    require_finalized=False,
    options: AssignmentAccessOptions | None = None,
):
    options = options or AssignmentAccessOptions()
    code = await validate_assigned_framework_state(
        session,
        assignment_id,
        tenant_id,
        AssignedFrameworkValidationOptions(
            require_finalized=require_finalized,
            for_write=options.for_write,
        ),
    )
    if code == "assignment_revoked" and options.allow_revoked:
        return None
    if code == "assignment_not_finalized" and options.allow_unfinalized:
        return None

    messages = {
        "assignment_not_found": "ASSIGNED_FRAMEWORK_NOT_FOUND",
        "assignment_revoked": "ASSIGNED_FRAMEWORK_REVOKED",
        "assignment_inactive": "ASSIGNED_FRAMEWORK_INACTIVE",
        "assignment_not_finalized": "ASSIGNED_FRAMEWORK_NOT_FINALIZED",
        "assignment_subscription_scheduled": "ASSIGNED_FRAMEWORK_NOT_STARTED",
        "assignment_subscription_expired": "ASSIGNED_FRAMEWORK_EXPIRED",
        "assignment_subscription_incomplete": "ASSIGNED_FRAMEWORK_SUBSCRIPTION_INCOMPLETE",
    }
    return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES[messages[code]], 409) if code else None
