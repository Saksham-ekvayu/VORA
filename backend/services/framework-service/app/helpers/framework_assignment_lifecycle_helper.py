"""Subscription renewal and assignment lifecycle workflow helpers."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import messages as msg
from vora_shared.framework_access import assignment_subscription_status
from vora_shared.messages import format_message
from vora_shared.models import FrameworkAssignment, Organization
from vora_shared.responses import error, success
from vora_shared.roles import ROLE_ORG_ADMIN, ROLE_SUPERADMIN
from vora_shared.workflow import complete_workflow_tasks, record_workflow_event, upsert_workflow_task

from app.helpers import framework_assignment_helper as assignment_helper


async def renew_assignment_subscription(session, assignment_id: str, body, user, now):
    stmt = select(FrameworkAssignment).where(FrameworkAssignment.id == str(assignment_id)).with_for_update()
    assignment = (await session.execute(stmt)).scalar_one_or_none()
    if not assignment:
        return assignment_helper.not_found(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"]), None

    if assignment.status == "revoked":
        return error("Revoked framework assignments cannot be renewed. Please re-assign.", 409), None

    clean_reason = (body.reason or "").strip() or "Subscription renewed by Superadmin"
    archived_status = assignment_subscription_status(assignment, now)
    if archived_status == "active":
        archived_status = "superseded"
    previous_record = {
        "startsAt": assignment.subscriptionStartsAt.isoformat() if assignment.subscriptionStartsAt else None,
        "endsAt": assignment.subscriptionEndsAt.isoformat() if assignment.subscriptionEndsAt else None,
        "status": archived_status,
        "renewedAt": now.isoformat(),
        "renewedBy": str(user.id),
        "reason": clean_reason,
    }
    history = list(assignment.subscriptionHistory or [])
    if assignment.subscriptionStartsAt or assignment.subscriptionEndsAt:
        history.append(previous_record)

    assignment.subscriptionHistory = history
    if hasattr(assignment, "_sa_instance_state"):
        flag_modified(assignment, "subscriptionHistory")

    assignment.subscriptionStartsAt = now
    assignment.subscriptionEndsAt = body.subscriptionEndsAt
    assignment.subscriptionStatus = assignment_subscription_status(assignment, now)
    assignment.updatedAt = now
    assignment.assignmentHistory = [
        *(assignment.assignmentHistory or []),
        {
            "action": "subscription_renewed",
            "by": str(user.id),
            "date": now.isoformat(),
            "details": {
                "startsAt": now.isoformat(),
                "endsAt": body.subscriptionEndsAt.isoformat(),
                "reason": body.reason,
            },
        },
    ]
    if hasattr(assignment, "_sa_instance_state"):
        flag_modified(assignment, "assignmentHistory")
    await session.flush()

    info = {
        "assignmentId": str(assignment.id),
        "tenantId": str(assignment.tenantId),
        "frameworkName": assignment.frameworkName,
        "frameworkVersion": assignment.frameworkVersion,
        "startsAt": now,
        "endsAt": body.subscriptionEndsAt,
    }
    return (
        success(
            {
                "id": str(assignment.id),
                "subscriptionStartsAt": assignment.subscriptionStartsAt,
                "subscriptionEndsAt": assignment.subscriptionEndsAt,
                "subscriptionStatus": assignment.subscriptionStatus,
                "subscriptionHistory": assignment.subscriptionHistory,
            },
            "Framework subscription renewed successfully.",
        ),
        info,
    )


def format_assigned_frameworks_message(assigned_fws: list[dict[str, Any]], fallback_count: int) -> str:
    """Format notification text summarizing frameworks assigned to an organization."""
    if not assigned_fws:
        return f"Superadmin assigned {fallback_count} framework(s) to your organization."
    fw_names_versions = ", ".join(
        f"{fw['name']} (v{fw['version']})" for fw in assigned_fws if fw.get("name") and fw.get("version")
    )
    return f"Superadmin assigned {fw_names_versions} to your organization."


async def record_assignment_workflow_items(
    session,
    body,
    user,
    first_assignment_id: str,
    assigned_fws: list[dict[str, Any]],
) -> None:
    """Complete upload-assignment tasks and create primary role assignment task/event."""
    org_obj = await session.get(Organization, body.organizationId)
    org_name = org_obj.name if org_obj else None
    first_fw = assigned_fws[0] if assigned_fws else {}
    first_fw_name = first_fw.get("name")
    first_fw_ver = first_fw.get("version")
    primary_fw_id = body.frameworkIds[0] if body.frameworkIds else None

    for fw_id in body.frameworkIds:
        await complete_workflow_tasks(
            session,
            dedupe_key=f"official:assign:{fw_id}",
            completed_by_user_id=str(user.id),
        )
    await upsert_workflow_task(
        session,
        task_type="assign_primary_roles",
        title=(
            format_message(
                msg.INBOX_MESSAGES["ASSIGN_FRAMEWORK_ROLES_TITLE"],
                framework_name=first_fw_name,
            )
            if first_fw_name
            else msg.INBOX_MESSAGES["ASSIGN_FRAMEWORK_ROLES_TITLE_FALLBACK"]
        ),
        description=msg.INBOX_MESSAGES["ASSIGN_FRAMEWORK_ROLES_DESCRIPTION"],
        assigned_role=ROLE_ORG_ADMIN,
        requester_user_id=str(user.id),
        requester_name=user.name,
        requester_role=ROLE_SUPERADMIN,
        tenant_id=body.tenantId,
        organization_id=body.organizationId,
        assignment_id=first_assignment_id,
        framework_id=primary_fw_id,
        entity_type="framework_assignment",
        entity_id=first_assignment_id,
        framework_name=first_fw_name,
        framework_version=first_fw_ver,
        organization_name=org_name,
        priority="high",
        action_label="Assign Roles",
        action_path=f"/assigned-frameworks/{first_assignment_id}",
        dedupe_key=f"asgn:{first_assignment_id}:roles",
    )
    await record_workflow_event(
        session,
        entity_type="framework_assignment",
        entity_id=first_assignment_id,
        assignment_id=first_assignment_id,
        framework_id=primary_fw_id,
        tenant_id=body.tenantId,
        organization_id=body.organizationId,
        event_type="framework.assigned_to_org",
        stage="Org Assigned",
        title=(f"Framework Assigned to {org_name}" if org_name else "Framework Assigned to Organization"),
        actor_user_id=str(user.id),
        actor_name=user.name,
        actor_role=ROLE_SUPERADMIN,
        version=first_fw_ver,
        dedupe_key=f"evt:asgn-org:{first_assignment_id}",
        metadata={
            "frameworkName": first_fw_name or "",
            "organizationName": org_name or "",
        },
    )
