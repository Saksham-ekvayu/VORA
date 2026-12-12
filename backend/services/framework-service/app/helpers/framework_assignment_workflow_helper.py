"""Framework-to-organization assignment workflow helpers."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import data_format
from vora_shared import messages as msg
from vora_shared.data_format import dump_model
from vora_shared.framework_access import (
    assignment_subscription_error,
    is_framework_approved,
    is_framework_category_active,
)
from vora_shared.messages import format_message
from vora_shared.models import (
    DeploymentFramework,
    Framework,
    FrameworkAssignment,
    FrameworkMerge,
    Organization,
    User,
)
from vora_shared.models.framework_assignment import AssignmentFinalization
from vora_shared.responses import error, success
from vora_shared.roles import (
    ROLE_DISPLAY_LABELS,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_ORG_IT_ADMIN,
)

from app.helpers import framework_access_helper as access_helper
from app.helpers import framework_assignment_helper as assignment_helper
from app.helpers import framework_assignment_membership_helper as membership_helper
from app.helpers import (
    framework_helper,
)


@dataclass(frozen=True)
class PrimaryMemberPresentation:
    role_label: str
    response_key: str
    previous_info_key: str
    new_info_key: str


@dataclass(frozen=True)
class OptionalPrimaryMemberUpdate:
    assignment_id: str
    member_id: str | None
    reason: str | None
    context: Any
    role: str
    membership_type: str
    presentation: PrimaryMemberPresentation


@dataclass(frozen=True)
class AssignmentSaveContext:
    session: Any
    assignments: list[FrameworkAssignment]
    merges: dict[str, FrameworkMerge]
    body: Any
    user: Any
    timestamp: datetime


async def assign_frameworks(session, body, user, now: datetime):
    assignment_data, failure = await _load_assignment_data(session, body)
    if failure:
        return failure, None, []
    frameworks, existing, pending, merges = assignment_data
    for assignment in existing:
        if assignment.status == "revoked":
            await membership_helper.end_active_primary_memberships(
                session,
                assignment,
                user.id,
                now,
                "Membership ended when the framework assignment was reactivated.",
            )
    _save_assignments(
        AssignmentSaveContext(
            session=session,
            assignments=existing,
            merges=merges,
            body=body,
            user=user,
            timestamp=now,
        ),
        pending,
    )
    # Flush so newly-added assignments get their DB-generated IDs
    await session.flush()
    # Fetch the assignment ID for the first requested framework (for the notification target path)
    first_assignment = await session.scalar(
        select(FrameworkAssignment).where(
            FrameworkAssignment.organizationId == str(body.organizationId),
            FrameworkAssignment.frameworkId == str(body.frameworkIds[0]),
        )
    )
    first_assignment_id = str(first_assignment.id) if first_assignment else None
    assigned_frameworks_info = [
        {"name": fw.frameworkName, "version": fw.frameworkVersion} for fw in frameworks
    ]
    return _assignment_response(body, user), first_assignment_id, assigned_frameworks_info


async def _load_assignment_data(session, body):
    _, failure = await _get_organization(session, body.organizationId, body.tenantId)
    frameworks = []
    existing = []
    pending = []
    merges = {}
    if failure is None:
        frameworks, failure = await _get_requested_frameworks(session, body.frameworkIds)
    if failure is None:
        failure = _validate_approved(frameworks)
    if failure is None:
        failure = await _validate_active_categories(session, frameworks)
    if failure is None:
        existing = await _existing_assignments(session, body.organizationId, body.frameworkIds)
        pending, failure = _pending_frameworks(frameworks, existing)
    if failure is None:
        merges, failure = await _load_current_merges(session, pending)
    return (frameworks, existing, pending, merges), failure


async def _get_organization(session, organization_id: str, tenant_id: str):
    organization = (
        await session.execute(
            select(Organization).where(
                Organization.id == str(organization_id), Organization.tenantId == tenant_id
            )
        )
    ).scalar_one_or_none()
    if not organization:
        return None, error(msg.FRAMEWORK_MESSAGES["ORGANIZATION_ORGANIZATION_NOT_FOUND"], 404)
    if not organization.isActive:
        return None, error(msg.FRAMEWORK_MESSAGES["ORGANIZATION_ORGANIZATION_IS_NOT_ACTIVE"], 404)
    return organization, None


async def _get_requested_frameworks(session, framework_ids: list[str]):
    ids = [str(value) for value in framework_ids]
    frameworks = (await session.execute(select(Framework).where(Framework.id.in_(ids)))).scalars().all()
    if not frameworks:
        return [], error(msg.FRAMEWORK_MESSAGES["FRAMEWORKS_NOT_FOUND"], 404)
    if len(frameworks) != len(ids):
        return [], error(msg.FRAMEWORK_MESSAGES["ONE_OR_MORE_PROVIDED_FRAMEWORK_IDS_ARE_I"], 400)
    return frameworks, None


def _validate_approved(frameworks: list[Framework]):
    unapproved = [item.frameworkName for item in frameworks if not is_framework_approved(item)]
    if not unapproved:
        return None
    return error(
        format_message(
            msg.FRAMEWORK_ASSIGNMENT_MESSAGES["CANNOT_ASSIGN_UNAPPROVED_FRAMEWORKS"],
            names=", ".join(unapproved),
        ),
        400,
    )


async def _validate_active_categories(session, frameworks):
    for framework in frameworks:
        if not await is_framework_category_active(session, framework.frameworkCategoryId):
            return error(
                f"Framework category for '{framework.frameworkName}' is unavailable or inactive.",
                409,
            )
    return None


async def _existing_assignments(session, organization_id: str, framework_ids: list[str]):
    return (
        (
            await session.execute(
                select(FrameworkAssignment).where(
                    FrameworkAssignment.organizationId == str(organization_id),
                    FrameworkAssignment.frameworkId.in_([str(value) for value in framework_ids]),
                )
            )
        )
        .scalars()
        .all()
    )


def _pending_frameworks(frameworks, assignments):
    assigned_ids = {item.frameworkId for item in assignments if item.status == "assigned"}
    pending = [item for item in frameworks if item.id not in assigned_ids]
    if pending:
        return pending, None
    versions = [item.frameworkVersion for item in frameworks]
    return [], error(
        format_message(
            msg.FRAMEWORK_ASSIGNMENT_MESSAGES["FRAMEWORK_VERSIONS_ALREADY_ASSIGNED"],
            names=", ".join(versions),
        ),
        400,
    )


async def _load_current_merges(session, frameworks):
    merges = {}
    for framework in frameworks:
        merge = await session.get(FrameworkMerge, framework.mergeId) if framework.mergeId else None
        if not merge:
            message = format_message(
                msg.FRAMEWORK_ASSIGNMENT_MESSAGES["FRAMEWORK_MERGE_REQUIRED_FOR_ASSIGNMENT"],
                name=framework.frameworkName,
            )
            return {}, error(message, 400)
        merges[framework.id] = merge
    return merges, None


def _save_assignments(context: AssignmentSaveContext, frameworks):
    existing_by_framework = {item.frameworkId: item for item in context.assignments}
    for framework in frameworks:
        merge = context.merges[framework.id]
        sections = (merge.controls or {}).get("controls_data", [])
        current = existing_by_framework.get(framework.id)
        if current:
            _refresh_existing_assignment(current, framework, sections, context)
        else:
            _add_new_assignment(framework, sections, context)


def _refresh_existing_assignment(assignment, framework, sections, context: AssignmentSaveContext):
    assignment.status = "assigned"
    assignment.subscriptionStartsAt = context.timestamp
    assignment.subscriptionEndsAt = context.body.subscriptionEndsAt
    assignment.subscriptionStatus = "active"
    assignment.assignedAuditorId = None
    assignment.finalization = dump_model(
        AssignmentFinalization(isFinalized=False, finalizedBy=None, finalizedAt=None)
    )
    assignment.updatedAt = context.timestamp
    assignment.assignmentHistory = [
        *(assignment.assignmentHistory or []),
        _history_event("assigned", context.user.id, context.timestamp),
        _subscription_assigned_event(
            context.user.id,
            context.timestamp,
            context.timestamp,
            context.body.subscriptionEndsAt,
        ),
    ]
    assignment.sections = framework_helper.transform_extraction_to_assignment(sections)
    assignment.documents = assignment_helper.framework_helper_documents(framework.documents)
    flag_modified(assignment, "assignmentHistory")
    flag_modified(assignment, "sections")
    flag_modified(assignment, "documents")


def _add_new_assignment(framework, sections, context: AssignmentSaveContext):
    context.session.add(
        FrameworkAssignment(
            tenantId=context.body.tenantId,
            organizationId=str(context.body.organizationId),
            frameworkId=framework.id,
            frameworkCode=framework.frameworkCode,
            frameworkName=framework.frameworkName,
            frameworkVersion=framework.frameworkVersion,
            frameworkCategoryId=framework.frameworkCategoryId,
            uploadedBy=framework.uploadedBy,
            sections=framework_helper.transform_extraction_to_assignment(sections),
            documents=assignment_helper.framework_helper_documents(framework.documents),
            status="assigned",
            subscriptionStartsAt=context.timestamp,
            subscriptionEndsAt=context.body.subscriptionEndsAt,
            subscriptionStatus="active",
            assignmentHistory=[
                _history_event("assigned", context.user.id, context.timestamp),
                _subscription_assigned_event(
                    context.user.id,
                    context.timestamp,
                    context.timestamp,
                    context.body.subscriptionEndsAt,
                ),
            ],
            finalization={"isFinalized": False},
        )
    )


def _history_event(action: str, user_id: str, now: datetime) -> dict[str, Any]:
    return {"action": action, "by": str(user_id), "date": now.isoformat(), "details": {}}


def _subscription_assigned_event(
    user_id: str, now: datetime, starts_at: datetime | None, ends_at: datetime | None
) -> dict[str, Any]:
    return {
        "action": "subscription_assigned",
        "by": str(user_id),
        "date": now.isoformat(),
        "details": {
            "startsAt": starts_at.isoformat() if starts_at else None,
            "endsAt": ends_at.isoformat() if ends_at else None,
            "reason": "Initial subscription term assigned.",
        },
    }


def _assignment_response(body, user):
    return success(
        {
            "organizationId": str(body.organizationId),
            msg.FRAMEWORK_MESSAGES["TENANTID"]: str(body.tenantId),
            "frameworkIds": body.frameworkIds,
            "assignedBy": str(user.id) if user and getattr(user, "id", None) else None,
        },
        "Framework(s) successfully assigned to organization.",
    )


async def revoke_assignment(session, framework_id: str, organization_id: str, ctx):
    assignment = await _load_assignment_to_revoke(session, framework_id, organization_id)
    if not assignment:
        return (
            assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"]),
            None,
            None,
            None,
        )
    failure = access_helper.require_assignment_administrator(ctx, assignment.tenantId)
    if failure:
        return failure, None, None, None
    if assignment.status == "revoked":
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_ALREADY_REVOKED"], 409), None, None, None
    tenant_id = str(assignment.tenantId) if assignment.tenantId else None
    assignment_id = str(assignment.id)
    framework_info = {
        "name": assignment.frameworkName,
        "version": assignment.frameworkVersion,
    }
    user = ctx.user
    now = assignment_helper.now()
    await membership_helper.end_active_primary_memberships(
        session,
        assignment,
        user.id,
        now,
        "Membership ended because the framework assignment was revoked.",
    )
    _mark_assignment_revoked(assignment, user)
    await _revoke_related_packages(session, assignment)
    return _revoked_response(assignment), tenant_id, assignment_id, framework_info


async def update_assignment_auditor(session, assignment_id: str, auditor_id: str | None, reason: str, ctx):
    assignment = (
        await session.execute(
            select(FrameworkAssignment)
            .where(
                FrameworkAssignment.id == str(assignment_id),
                FrameworkAssignment.tenantId == str(ctx.tenant_id),
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    failure = (
        assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"])
        if not assignment
        else _assignment_membership_update_error(assignment)
    )
    next_auditor = None
    if failure is None and not auditor_id:
        failure = error("An active auditor must be selected. Assignments cannot be unassigned.", 400)
    if failure is None and auditor_id:
        next_auditor = await _active_tenant_auditor(session, auditor_id, ctx.tenant_id)
        if not next_auditor:
            failure = error("Select an active auditor from your organization.", 400)
    if failure is None:
        _, failure = await _get_organization(session, assignment.organizationId, assignment.tenantId)
    if failure:
        return failure, None
    if assignment is None:
        return assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"]), None
    if next_auditor is None:
        return error("Select an active auditor from your organization.", 400), None
    next_id = str(next_auditor.id)
    now = assignment_helper.now()
    previous_id, next_id, changed = await membership_helper.record_primary_membership_change(
        session,
        membership_helper.PrimaryMembershipChange(
            assignment=assignment,
            membership_type=membership_helper.MEMBERSHIP_AUDITOR,
            next_user_id=next_id,
            actor_id=ctx.user.id,
            reason=reason,
            timestamp=now,
        ),
    )
    if not changed:
        failure = error(
            "The selected auditor is already assigned to this framework. Please select a different user.",
            400,
        )
        return failure, None
    await session.flush()
    assignment_info = {
        "name": assignment.frameworkName,
        "version": assignment.frameworkVersion,
        "previousAuditorId": previous_id,
        "nextAuditorId": next_id,
    }
    return (
        success(
            {
                "id": str(assignment.id),
                "assignedAuditor": data_format.format_optional_user_ref(next_auditor, next_id),
                "primaryAuditor": data_format.format_optional_user_ref(next_auditor, next_id),
                ROLE_ORG_AUDITOR: data_format.format_optional_user_ref(next_auditor, next_id),
            },
            "Assignment auditor updated successfully.",
        ),
        assignment_info,
    )


async def update_assignment_expert(session, assignment_id: str, expert_id: str | None, reason: str, ctx):
    assignment = (
        await session.execute(
            select(FrameworkAssignment)
            .where(
                FrameworkAssignment.id == str(assignment_id),
                FrameworkAssignment.tenantId == str(ctx.tenant_id),
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    failure = (
        assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"])
        if not assignment
        else _assignment_membership_update_error(assignment)
    )
    if failure is None and not expert_id:
        failure = error("An active Expert must be selected. Assignments cannot be unassigned.", 400)
    next_expert = None
    if failure is None and expert_id:
        next_expert = await _active_tenant_expert(session, expert_id, ctx.tenant_id)
        if not next_expert:
            failure = error("Select an active Expert from your organization.", 400)
    if failure is None:
        _, failure = await _get_organization(session, assignment.organizationId, assignment.tenantId)
    if failure:
        return failure, None
    if assignment is None:
        return assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"]), None
    if next_expert is None:
        return error("Select an active Expert from your organization.", 400), None

    is_pending_approval = (
        assignment_helper.as_finalization(assignment.finalization).approvalStatus == "pending_expert_approval"
    )
    next_id = str(next_expert.id)
    now = assignment_helper.now()
    _, next_id, changed = await membership_helper.record_primary_membership_change(
        session,
        membership_helper.PrimaryMembershipChange(
            assignment=assignment,
            membership_type=membership_helper.MEMBERSHIP_EXPERT,
            next_user_id=next_id,
            actor_id=ctx.user.id,
            reason=reason,
            timestamp=now,
        ),
    )
    if not changed:
        failure = error(
            "The selected Expert is already assigned to this framework. Please select a different user.",
            400,
        )
        return failure, None
    await session.flush()
    return (
        success(
            {
                "id": str(assignment.id),
                "primaryExpert": data_format.format_optional_user_ref(next_expert, next_id),
                ROLE_ORG_EXPERT: data_format.format_optional_user_ref(next_expert, next_id),
            },
            "Primary Expert updated successfully.",
        ),
        {
            "frameworkName": assignment.frameworkName,
            "newExpertId": next_id,
            "isPendingApproval": is_pending_approval,
        },
    )


async def update_optional_primary_member(session, update: OptionalPrimaryMemberUpdate):
    ctx = update.context
    assignment = (
        await session.execute(
            select(FrameworkAssignment)
            .where(
                FrameworkAssignment.id == str(update.assignment_id),
                FrameworkAssignment.tenantId == str(ctx.tenant_id),
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if not assignment:
        return assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"]), None
    failure = _assignment_membership_update_error(assignment)
    if failure:
        return failure, None

    next_member = None
    if update.member_id:
        next_member = await _active_tenant_user_by_role(session, update.member_id, ctx.tenant_id, update.role)
        if not next_member:
            return (
                error(f"Choose an active {update.presentation.role_label} in your organization.", 400),
                None,
            )

    _, organization_failure = await _get_organization(session, assignment.organizationId, assignment.tenantId)
    if organization_failure:
        return organization_failure, None

    next_id = str(next_member.id) if next_member else None
    now = assignment_helper.now()
    previous_id, next_id, changed = await membership_helper.record_primary_membership_change(
        session,
        membership_helper.PrimaryMembershipChange(
            assignment=assignment,
            membership_type=update.membership_type,
            next_user_id=next_id,
            actor_id=ctx.user.id,
            reason=update.reason,
            timestamp=now,
        ),
    )
    if not changed:
        detail = (
            f"The selected {update.presentation.role_label} is already assigned to this framework. Please select a different user."
            if next_id
            else f"No active {update.presentation.role_label} is currently assigned to this framework."
        )
        return error(detail, 400), None

    await session.flush()
    message_text = (
        f"Primary {update.presentation.role_label} updated successfully."
        if next_id
        else f"Primary {update.presentation.role_label} unassigned successfully."
    )
    res_data = {
        "id": str(assignment.id),
        update.presentation.response_key: data_format.format_optional_user_ref(next_member, next_id),
    }
    if update.role:
        res_data[update.role] = data_format.format_optional_user_ref(next_member, next_id)

    return (
        success(res_data, message_text),
        {
            "frameworkName": assignment.frameworkName,
            "frameworkVersion": assignment.frameworkVersion,
            "assignedAt": now.isoformat(),
            update.presentation.previous_info_key: previous_id,
            update.presentation.new_info_key: next_id,
        },
    )


async def update_assignment_it_admin(
    session, assignment_id: str, it_admin_id: str | None, reason: str | None, ctx
):
    return await update_optional_primary_member(
        session,
        OptionalPrimaryMemberUpdate(
            assignment_id=assignment_id,
            member_id=it_admin_id,
            reason=reason,
            context=ctx,
            role=ROLE_ORG_IT_ADMIN,
            membership_type=membership_helper.MEMBERSHIP_IT_ADMIN,
            presentation=PrimaryMemberPresentation(
                role_label=ROLE_DISPLAY_LABELS[ROLE_ORG_IT_ADMIN],
                response_key="primaryItAdmin",
                previous_info_key="previousItAdminId",
                new_info_key="newItAdminId",
            ),
        ),
    )


def _assignment_membership_update_error(assignment):
    if assignment.status == "revoked":
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["REVOKED_ASSIGNMENT_UNAVAILABLE"], 409)

    if assignment_subscription_error(assignment):
        return error(
            "Framework assignment changes are unavailable outside its active subscription period.", 409
        )
    return None


async def _active_tenant_user_by_role(session, user_id, tenant_id, role: str):
    if not user_id:
        return None
    return (
        await session.execute(
            select(User).where(
                User.id == str(user_id),
                User.tenantId == str(tenant_id),
                User.role == role,
                User.isActive.is_(True),
            )
        )
    ).scalar_one_or_none()


async def _active_tenant_expert(session, expert_id, tenant_id):
    return await _active_tenant_user_by_role(session, expert_id, tenant_id, ROLE_ORG_EXPERT)


async def _active_tenant_auditor(session, auditor_id, tenant_id):
    return await _active_tenant_user_by_role(session, auditor_id, tenant_id, ROLE_ORG_AUDITOR)


async def _load_assignment_to_revoke(session, framework_id: str, organization_id: str):
    return (
        await session.execute(
            select(FrameworkAssignment).where(
                FrameworkAssignment.frameworkId == str(framework_id),
                FrameworkAssignment.organizationId == str(organization_id),
            )
        )
    ).scalar_one_or_none()


def _mark_assignment_revoked(assignment, user):

    assignment.status = "revoked"
    assignment.assignedAuditorId = None
    assignment.finalization = dump_model(
        AssignmentFinalization(isFinalized=False, finalizedBy=None, finalizedAt=None)
    )
    assignment.assignmentHistory = [
        *(assignment.assignmentHistory or []),
        _history_event("revoked", user.id, assignment_helper.now()),
    ]
    flag_modified(assignment, "assignmentHistory")


async def _revoke_related_packages(session, assignment):

    records = (
        (
            await session.execute(
                select(DeploymentFramework).where(
                    DeploymentFramework.assignedFrameworkId == str(assignment.id)
                )
            )
        )
        .scalars()
        .all()
    )
    assignment_helper.revoke_live_deployment_packages(records)


def _revoked_response(assignment):
    return success(
        {
            "id": str(assignment.id),
            "tenantId": str(assignment.tenantId),
            "organizationId": str(assignment.organizationId),
            "frameworkId": str(assignment.frameworkId),
            "status": assignment.status,
        },
        msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_REVOKED_SUCCESS"],
    )


async def finalize_assignment(session, assignment_id: str, ctx):
    assignment, expert_membership, failure = await _prepare_assignment_finalization(
        session, assignment_id, ctx
    )
    if failure:
        return failure, None
    if assignment is None:
        return assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"]), None

    user = ctx.user
    
    # Determine workflow based on assigned approvers
    memberships = await membership_helper.load_active_primary_memberships(session, [assignment])
    expert_membership = memberships.get((str(assignment.id), membership_helper.MEMBERSHIP_EXPERT))
    auditor_membership = memberships.get((str(assignment.id), membership_helper.MEMBERSHIP_AUDITOR))
    
    # Case 1: Both Expert and Auditor assigned -> go to Expert first
    if expert_membership and auditor_membership:
        now = assignment_helper.now()
        _set_finalization_pending_expert(assignment, user, now)
        _append_finalization_event(assignment, "finalization_submitted", user, now)
        response = success(
            {
                "id": str(assignment.id),
                "approvalStatus": "pending_expert_approval",
                "isFinalized": False,
                "expertId": str(expert_membership.userId),
            },
            "Framework submitted to the assigned Expert for first-level approval.",
        )
        return response, {
            "action": "pending_expert_approval",
            "expertId": str(expert_membership.userId),
            "frameworkName": assignment.frameworkName,
        }
    
    # Case 2: Only Expert assigned
    if expert_membership:
        now = assignment_helper.now()
        _set_finalization_pending_expert(assignment, user, now)
        _append_finalization_event(assignment, "finalization_submitted", user, now)
        response = success(
            {
                "id": str(assignment.id),
                "approvalStatus": "pending_expert_approval",
                "isFinalized": False,
                "expertId": str(expert_membership.userId),
            },
            "Framework submitted to the assigned Expert for approval.",
        )
        return response, {
            "action": "pending_expert_approval",
            "expertId": str(expert_membership.userId),
            "frameworkName": assignment.frameworkName,
        }
    
    # Case 3: Only Auditor assigned
    if auditor_membership:
        now = assignment_helper.now()
        _set_finalization_pending_auditor(assignment, user, now)
        _append_finalization_event(assignment, "finalization_submitted", user, now)
        response = success(
            {
                "id": str(assignment.id),
                "approvalStatus": "pending_auditor_approval",
                "isFinalized": False,
                "auditorId": str(auditor_membership.userId),
            },
            "Framework submitted to the assigned Auditor for approval.",
        )
        return response, {
            "action": "pending_auditor_approval",
            "auditorId": str(auditor_membership.userId),
            "frameworkName": assignment.frameworkName,
        }

    # Should not reach here due to pre-check
    return error("No approver available.", 409), None


async def _prepare_assignment_finalization(session, assignment_id: str, ctx):
    # Allow Org Framework Specialist to submit for review
    if ctx.user.role not in (ROLE_ORG_AUDITOR, ROLE_ORG_FRAMEWORK_SPECIALIST):
        return None, None, error("Only the assigned Auditor or Framework Specialist can submit for review.", 403)

    assignment = await _load_assignment_for_finalization(session, assignment_id)
    if assignment is None:
        return (
            None,
            None,
            assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"]),
        )

    failure = _validate_assignment_finalization(assignment, ctx)
    if failure:
        return assignment, None, failure
    failure = _validate_finalization_controls(assignment)
    if failure:
        return assignment, None, failure

    # Check minimum 1 approver (Expert or Auditor) is assigned
    memberships = await membership_helper.load_active_primary_memberships(session, [assignment])
    expert_membership = memberships.get((str(assignment.id), membership_helper.MEMBERSHIP_EXPERT))
    auditor_membership = memberships.get((str(assignment.id), membership_helper.MEMBERSHIP_AUDITOR))
    
    if not expert_membership and not auditor_membership:
        return assignment, None, error("At least one approver (Org Expert or Org Auditor) must be assigned before submission.", 409)

    failure = await _validate_finalization_expert(session, assignment, expert_membership)
    if failure:
        return assignment, None, failure

    return assignment, expert_membership, None


async def _load_assignment_for_finalization(session, assignment_id):
    return (
        await session.execute(
            select(FrameworkAssignment).where(FrameworkAssignment.id == str(assignment_id)).with_for_update()
        )
    ).scalar_one_or_none()


def _validate_finalization_controls(assignment):
    if not access_helper.has_applicable_control(assignment.sections or []):
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["APPLICABLE_CONTROL_FINALIZE_REQUIRED"], 400)
    invalid = assignment_helper.invalid_weightage_controls(assignment.sections or [])
    return _invalid_weightage_response(invalid) if invalid else None


async def _load_finalization_expert_membership(session, assignment):
    memberships = await membership_helper.load_active_primary_memberships(session, [assignment])
    return memberships.get((str(assignment.id), membership_helper.MEMBERSHIP_EXPERT))


async def _validate_finalization_expert(session, assignment, expert_membership):
    if not expert_membership:
        return None
    active_expert = await _active_tenant_expert(session, expert_membership.userId, assignment.tenantId)
    if active_expert:
        return None
    return error(
        "The assigned primary Expert is inactive. Ask an Org Admin to update the Expert assignment.",
        409,
    )


async def approve_assignment_finalization(session, assignment_id: str, ctx):
    assignment = (
        await session.execute(
            select(FrameworkAssignment)
            .where(
                FrameworkAssignment.id == str(assignment_id),
                FrameworkAssignment.tenantId == str(ctx.tenant_id),
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if not assignment:
        return assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"]), None
    failure = _validate_assignment_active_for_approval(assignment)
    if failure:
        return failure, None
    
    finalization = assignment_helper.as_finalization(assignment.finalization)
    memberships = await membership_helper.load_active_primary_memberships(session, [assignment])
    expert_membership = memberships.get((str(assignment.id), membership_helper.MEMBERSHIP_EXPERT))
    auditor_membership = memberships.get((str(assignment.id), membership_helper.MEMBERSHIP_AUDITOR))
    
    now = assignment_helper.now()
    
    # Expert approval - pending_expert_approval state
    if ctx.user.role == ROLE_ORG_EXPERT:
        if finalization.approvalStatus != "pending_expert_approval":
            return error("This framework is not waiting for Expert approval.", 409), None
        if not expert_membership or str(expert_membership.userId) != str(ctx.user.id):
            return error("Only the assigned primary Expert can approve this framework.", 403), None
        
        # If Auditor is also assigned, move to Auditor approval
        if auditor_membership:
            _set_finalization_pending_auditor(assignment, ctx.user, now)
            _append_finalization_event(assignment, "expert_approved", ctx.user, now)
            response = await _format_finalized_assignment(session, assignment)
            return response, {
                "action": "pending_auditor_approval",
                "auditorId": str(auditor_membership.userId),
                "frameworkName": assignment.frameworkName,
            }
        
        # No Auditor assigned - finalize
        _set_finalized(assignment, ctx.user, now, "approved")
        _append_finalization_event(assignment, "expert_approved", ctx.user, now)
        response = await _format_finalized_assignment(session, assignment)
        return response, {
            "action": "approved",
            "frameworkName": assignment.frameworkName,
        }
    
    # Auditor approval - pending_auditor_approval state
    if ctx.user.role == ROLE_ORG_AUDITOR:
        if finalization.approvalStatus != "pending_auditor_approval":
            return error("This framework is not waiting for Auditor approval.", 409), None
        if not auditor_membership or str(auditor_membership.userId) != str(ctx.user.id):
            return error("Only the assigned primary Auditor can approve this framework.", 403), None
        
        _set_finalized(assignment, ctx.user, now, "approved")
        _append_finalization_event(assignment, "auditor_approved", ctx.user, now)
        response = await _format_finalized_assignment(session, assignment)
        return response, {
            "action": "approved",
            "frameworkName": assignment.frameworkName,
        }
    
    return error("Only assigned Expert or Auditor can approve this framework.", 403), None


def _validate_assignment_active_for_approval(assignment):
    if assignment.status == "revoked":
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_REVOKED_CANNOT_FINALIZE"], 409)
    if assignment.status != "assigned":
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ACTIVE_ASSIGNMENT_FINALIZE_REQUIRED"], 409)

    if assignment_subscription_error(assignment):
        return error("This framework subscription is not active for writes.", 409)
    return None


def _validate_assignment_finalization(assignment, ctx):
    if not assignment:
        return assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"])
    failure = None
    if ctx.user.role != access_helper.ROLE_SUPERADMIN and str(assignment.tenantId) != str(ctx.tenant_id):
        failure = error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_SCOPE_DENIED"], 404)
    elif assignment.status == "revoked":
        failure = error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_REVOKED_CANNOT_FINALIZE"], 409)
    elif assignment.status != "assigned":
        failure = error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ACTIVE_ASSIGNMENT_FINALIZE_REQUIRED"], 409)
    elif assignment_subscription_error(assignment):
        failure = error("This framework subscription is not active for writes.", 409)
    elif ctx.user.role == access_helper.ROLE_ORG_AUDITOR and str(assignment.assignedAuditorId or "") != str(
        ctx.user.id
    ):
        failure = error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_SCOPE_DENIED"], 404)
    elif assignment_helper.as_finalization(assignment.finalization).isFinalized:
        failure = error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["FRAMEWORK_ASSIGNMENT_ALREADY_FINALIZED"], 400)
    elif (
        assignment_helper.as_finalization(assignment.finalization).approvalStatus == "pending_expert_approval"
    ):
        failure = error("This framework is already waiting for Expert approval.", 409)
    return failure


def _invalid_weightage_response(invalid):
    return error(
        f"Cannot finalize: {len(invalid)} control(s) have an invalid organization_weightage. "
        "Each control must have an organization_weightage between 1 and 10.",
        400,
        {"invalidControls": invalid},
    )


def _set_finalized(assignment, user, now=None, approval_status="approved"):

    now = now or assignment_helper.now()
    previous = assignment_helper.as_finalization(assignment.finalization)
    assignment.finalization = dump_model(
        AssignmentFinalization(
            isFinalized=True,
            approvalStatus=approval_status,
            submittedBy=previous.submittedBy or str(user.id),
            submittedAt=previous.submittedAt or now,
            finalizedBy=str(user.id),
            finalizedAt=now,
        )
    )


def _set_finalization_pending_expert(assignment, user, now):

    assignment.finalization = dump_model(
        AssignmentFinalization(
            isFinalized=False,
            approvalStatus="pending_expert_approval",
            submittedBy=str(user.id),
            submittedAt=now,
        )
    )


def _set_finalization_pending_auditor(assignment, user, now):

    assignment.finalization = dump_model(
        AssignmentFinalization(
            isFinalized=False,
            approvalStatus="pending_auditor_approval",
            submittedBy=str(user.id),
            submittedAt=now,
        )
    )


def _append_finalization_event(assignment, action, user, now):
    assignment.assignmentHistory = [
        *(assignment.assignmentHistory or []),
        {"action": action, "by": str(user.id), "date": now.isoformat(), "details": {}},
    ]
    assignment.updatedAt = now
    flag_modified(assignment, "assignmentHistory")


async def _format_finalized_assignment(session, assignment):
    users = await assignment_helper.hydrate_user_refs(session, [assignment])
    organizations = await assignment_helper.hydrate_organizations(session, [assignment])
    organization = organizations.get(str(assignment.organizationId)) if assignment.organizationId else None
    uploader = users.get(str(assignment.uploadedBy)) if assignment.uploadedBy else None
    finalization = assignment_helper.as_finalization(assignment.finalization)
    finalized_by = users.get(str(finalization.finalizedBy)) if finalization.finalizedBy else None
    formatted = assignment_helper.format_assignment_detail_response(
        assignment, organization, uploader, finalized_by
    )
    formatted["assignmentHistory"] = assignment_helper.format_assignment_history(
        assignment.assignmentHistory or [], users
    )
    formatted["assignedAuditor"] = data_format.format_optional_user_ref(
        users.get(str(assignment.assignedAuditorId)) if assignment.assignedAuditorId else None,
        assignment.assignedAuditorId,
    )
    return success(formatted, msg.FRAMEWORK_ASSIGNMENT_MESSAGES["FRAMEWORK_ASSIGNMENT_FINALIZED_SUCCESS"])
