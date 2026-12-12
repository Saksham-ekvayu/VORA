"""Read and response composition helpers for framework assignments."""

from dataclasses import dataclass
from functools import partial

from sqlalchemy import exists, or_, select
from vora_shared import data_format
from vora_shared import messages as msg
from vora_shared import query_builder
from vora_shared.framework_access import assignment_subscription_status
from vora_shared.messages import format_message
from vora_shared.models import FrameworkAssignment, FrameworkAssignmentMembership
from vora_shared.responses import error
from vora_shared.roles import (
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_IT_ADMIN,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
)

from app.helpers import framework_access_helper as access_helper
from app.helpers import framework_assignment_helper as helper
from app.helpers import framework_assignment_membership_helper as membership_helper


@dataclass(frozen=True)
class AssignmentFilterOptions:
    tenant_id: str | None
    assignment_status: str | None
    finalization_status: str | None
    subscription_status: str | None = None


@dataclass(frozen=True)
class AssignmentPaginationOptions:
    page: int | None
    limit: int
    sort_by: str | None
    sort_order: str | None


@dataclass(frozen=True)
class AssignmentListOptions:
    filters: AssignmentFilterOptions
    pagination: AssignmentPaginationOptions
    search: str | None
    assigned_auditor_id: str | None = None
    user_role: str | None = None


@dataclass(frozen=True)
class AssignmentHydration:
    users: dict
    organizations: dict
    memberships: dict


async def list_assignments(session, options: AssignmentListOptions):
    filters = helper.build_assignment_base_filters(
        options.filters.tenant_id,
        options.filters.assignment_status,
        options.filters.finalization_status,
        options.filters.subscription_status,
    )
    invalid = filters.get("invalidField")
    if invalid:
        return None, invalid
    clauses = filters["filters"]
    if options.user_role == ROLE_ORG_EXPERT:
        # Org Expert can ONLY see frameworks where they are assigned as active primary expert
        assigned_to_expert = exists(
            select(1).where(
                FrameworkAssignmentMembership.assignmentId == FrameworkAssignment.id,
                FrameworkAssignmentMembership.tenantId == FrameworkAssignment.tenantId,
                FrameworkAssignmentMembership.userId == str(options.assigned_auditor_id or ""),
                FrameworkAssignmentMembership.membershipType == membership_helper.MEMBERSHIP_EXPERT,
                FrameworkAssignmentMembership.status == "active",
            )
        )
        clauses.append(assigned_to_expert)
    elif options.user_role == ROLE_ORG_AUDITOR:
        # Org Auditor can ONLY see frameworks where they are assigned as auditor
        assigned_to_auditor = exists(
            select(1).where(
                FrameworkAssignmentMembership.assignmentId == FrameworkAssignment.id,
                FrameworkAssignmentMembership.tenantId == FrameworkAssignment.tenantId,
                FrameworkAssignmentMembership.userId == str(options.assigned_auditor_id or ""),
                FrameworkAssignmentMembership.membershipType == membership_helper.MEMBERSHIP_AUDITOR,
                FrameworkAssignmentMembership.status == "active",
            )
        )
        clauses.append(
            or_(
                FrameworkAssignment.assignedAuditorId == str(options.assigned_auditor_id or ""),
                assigned_to_auditor,
            )
        )
    elif options.assigned_auditor_id:
        clauses.append(FrameworkAssignment.assignedAuditorId == str(options.assigned_auditor_id))
    assignments = await _load_assignments_for_hydration(session, clauses)
    memberships = await membership_helper.load_active_primary_memberships(session, assignments)
    users = await helper.hydrate_user_refs(session, assignments, memberships)
    organizations = await helper.hydrate_organizations(session, assignments)
    hydration = AssignmentHydration(users, organizations, memberships)
    result = await _paginate_assignments(session, clauses, options, hydration)
    status_label = helper.resolve_status_label(
        options.filters.assignment_status, options.filters.finalization_status
    )
    message = _assignment_list_message(result["data"], options.search, status_label)
    if options.user_role == ROLE_ORG_EXPERT and not result["data"] and not options.search:
        message = "No assigned frameworks or finalized assignments are available."
    return (result["data"], result["pagination"], message), None


async def _load_assignments_for_hydration(session, clauses):
    statement = select(FrameworkAssignment)
    for clause in clauses:
        statement = statement.where(clause)
    return (await session.execute(statement)).scalars().all()


async def _paginate_assignments(
    session,
    clauses,
    options: AssignmentListOptions,
    hydration: AssignmentHydration,
):
    return await query_builder.paginate_with_search(
        session,
        FrameworkAssignment,
        query_builder.PaginationOptions(
            page=options.pagination.page,
            limit=options.pagination.limit,
            base_filters=clauses,
            search=query_builder.SearchOptions(
                term=options.search,
                fields=["frameworkCode", "frameworkName", "frameworkVersion"],
                user_search={
                    "tenant_id": options.filters.tenant_id,
                    "field_name": "organizationId",
                },
            ),
            sort=query_builder.SortOptions(
                field=options.pagination.sort_by,
                order=options.pagination.sort_order,
                allowed_fields=["createdAt", "updatedAt", "frameworkCode"],
            ),
            transform=partial(
                helper.transform_assignment,
                organizations=hydration.organizations,
                users=hydration.users,
                memberships=hydration.memberships,
            ),
        ),
    )


def _assignment_list_message(data, search, status_label):
    if data:
        return format_message(
            msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNED_FRAMEWORKS_RETRIEVED"], status=status_label
        )
    if search:
        return msg.FRAMEWORK_ASSIGNMENT_MESSAGES["NO_ASSIGNED_FRAMEWORKS_SEARCH"]
    return format_message(
        msg.FRAMEWORK_ASSIGNMENT_MESSAGES["NO_ASSIGNED_FRAMEWORKS"], status=status_label.lower()
    )


async def assignment_detail(session, assignment_id: str, ctx):
    assignment = await session.get(FrameworkAssignment, str(assignment_id))
    if not assignment:
        return None, error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"], 404)
    failure = await access_helper.validate_assignment_scope(session, assignment, ctx)
    if failure:
        return None, failure
    memberships = await membership_helper.load_active_primary_memberships(session, [assignment])
    users = await helper.hydrate_user_refs(session, [assignment], memberships)
    organizations = await helper.hydrate_organizations(session, [assignment])
    formatted = _format_assignment_detail(assignment, users, organizations, memberships)
    return formatted, None


def _format_assignment_detail(assignment, users, organizations, memberships):
    organization = organizations.get(str(assignment.organizationId)) if assignment.organizationId else None
    uploader = users.get(str(assignment.uploadedBy)) if assignment.uploadedBy else None
    finalization = helper.as_finalization(assignment.finalization)
    finalized_by = users.get(str(finalization.finalizedBy)) if finalization.finalizedBy else None
    result = helper.format_assignment_detail_response(assignment, organization, uploader, finalized_by)
    auditor_membership = memberships.get((str(assignment.id), "primary_auditor"))
    expert_membership = memberships.get((str(assignment.id), "primary_expert"))
    it_admin_membership = memberships.get((str(assignment.id), "primary_it_admin"))
    org_framework_specialist_membership = memberships.get((str(assignment.id), "primary_specialist"))
    if auditor_membership:
        auditor_ref = data_format.format_optional_user_ref(
            users.get(str(auditor_membership.userId)), auditor_membership.userId
        )
    else:
        auditor_ref = helper.resolve_fallback_auditor_ref(users, assignment.assignedAuditorId)
    
    # Use role-based keys consistently
    result[ROLE_ORG_AUDITOR] = auditor_ref
    result[ROLE_ORG_EXPERT] = (
        data_format.format_optional_user_ref(
            users.get(str(expert_membership.userId)), expert_membership.userId
        )
        if expert_membership
        else None
    )
    result[ROLE_ORG_IT_ADMIN] = (
        data_format.format_optional_user_ref(
            users.get(str(it_admin_membership.userId)), it_admin_membership.userId
        )
        if it_admin_membership
        else None
    )
    result[ROLE_ORG_FRAMEWORK_SPECIALIST] = (
        data_format.format_optional_user_ref(
            users.get(str(org_framework_specialist_membership.userId)),
            org_framework_specialist_membership.userId,
        )
        if org_framework_specialist_membership
        else None
    )
    
    # Also include membership objects with role-based keys
    result["primaryAuditorMembership"] = helper.format_membership(auditor_membership)
    result["primaryExpertMembership"] = helper.format_membership(expert_membership)
    result["primaryItAdminMembership"] = helper.format_membership(it_admin_membership)
    result["primaryOrgFrameworkSpecialistMembership"] = helper.format_membership(
        org_framework_specialist_membership
    )
    result["assignmentHistory"] = helper.format_assignment_history(assignment.assignmentHistory or [], users)
    return result


async def deployment_assignment_options(session, tenant_id, user_id=None, user_role=None):
    finalized = FrameworkAssignment.finalization["isFinalized"].as_boolean().is_(True)
    conditions = [
        FrameworkAssignment.tenantId == str(tenant_id),
        FrameworkAssignment.status == "assigned",
        finalized,
    ]
    if user_id:
        # Auditor only sees assignments where they are the assigned auditor
        assigned_via_membership = exists(
            select(1).where(
                FrameworkAssignmentMembership.assignmentId == FrameworkAssignment.id,
                FrameworkAssignmentMembership.tenantId == FrameworkAssignment.tenantId,
                FrameworkAssignmentMembership.userId == str(user_id),
                FrameworkAssignmentMembership.membershipType == membership_helper.MEMBERSHIP_AUDITOR,
                FrameworkAssignmentMembership.status == "active",
            )
        )
        conditions.append(
            or_(
                FrameworkAssignment.assignedAuditorId == str(user_id),
                assigned_via_membership,
            )
        )

    assignments = (await session.execute(select(FrameworkAssignment).where(*conditions))).scalars().all()

    # Filter out expired or not-yet-started assignments
    valid_assignments = [a for a in assignments if assignment_subscription_status(a) == "active"]

    options = [
        {
            "id": str(row.id),
            "frameworkId": str(row.frameworkId) if row.frameworkId else None,
            "frameworkCode": row.frameworkCode,
            "frameworkName": row.frameworkName,
            "frameworkVersion": row.frameworkVersion,
            "frameworkCategoryId": (str(row.frameworkCategoryId) if row.frameworkCategoryId else None),
            "status": "assigned",
            "finalization": {"isFinalized": True},
        }
        for row in valid_assignments
    ]

    # Compose contextual message if empty
    message = msg.FRAMEWORK_ASSIGNMENT_MESSAGES["FINALIZED_ASSIGNMENTS_RETRIEVED"]
    if not options:
        if user_role == ROLE_ORG_AUDITOR or user_id:
            # Check if organization has ANY finalized assignments at all
            org_has_assignments = (
                (
                    await session.execute(
                        select(FrameworkAssignment.id).where(
                            FrameworkAssignment.tenantId == str(tenant_id),
                            FrameworkAssignment.status == "assigned",
                            finalized,
                        )
                    )
                )
                .scalars()
                .first()
            )
            if org_has_assignments:
                message = msg.FRAMEWORK_ASSIGNMENT_MESSAGES["NO_FINALIZED_ASSIGNMENTS_ASSIGNED_TO_AUDITOR"]
            else:
                message = msg.FRAMEWORK_ASSIGNMENT_MESSAGES["NO_FINALIZED_ASSIGNMENTS_IN_ORGANIZATION"]
        else:
            message = msg.FRAMEWORK_ASSIGNMENT_MESSAGES["NO_ACTIVE_FINALIZED_ASSIGNMENTS"]

    return options, message
