"""Workspace inbox filtering, enrichment, and serialization helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

from sqlalchemy import and_, desc, exists, or_, select
from vora_shared.auth import AuthenticatedUser
from vora_shared.framework_access import assignment_subscription_filter, assignment_subscription_status
from vora_shared.messages import INBOX_MESSAGES, format_message
from vora_shared.models import (
    Framework,
    FrameworkAssignment,
    FrameworkAssignmentMembership,
    Organization,
    User,
    WorkflowEvent,
    WorkflowTask,
)
from vora_shared.models.workflow import (
    ACTIVE_WORKFLOW_TASK_STATUSES,
    WORKFLOW_TASK_STATUS_PENDING,
)
from vora_shared.query_builder import apply_search_filter
from vora_shared.roles import (
    ROLE_DISPLAY_LABELS,
    ROLE_GLOBAL_EXPERT,
    ROLE_ORG_ADMIN,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_ORG_IT_ADMIN,
    ROLE_SUPERADMIN,
)
from vora_shared.workflow import upsert_workflow_task

DISMISSIBLE_TASK_TYPES = {"subscription_expired_notice", "delegated_review"}
EXPIRED_TASK_TYPES = {"subscription_renewal", "subscription_expired_notice"}
GLOBAL_ORG_PLACEHOLDERS = {None, "", "Global", "VORA Platform"}
EVIDENCE_OPERATOR_MEMBERSHIPS = {
    ROLE_ORG_IT_ADMIN: "primary_it_admin",
    ROLE_ORG_FRAMEWORK_SPECIALIST: "primary_specialist",
}


def active_evidence_assignment_filter(auth, assignment_column):
    membership_type = EVIDENCE_OPERATOR_MEMBERSHIPS.get(user_role(auth))
    if not membership_type or not user_tenant(auth):
        return None
    active_membership = exists(
        select(FrameworkAssignmentMembership.id).where(
            FrameworkAssignmentMembership.assignmentId == assignment_column,
            FrameworkAssignmentMembership.tenantId == user_tenant(auth),
            FrameworkAssignmentMembership.userId == str(auth.user.id),
            FrameworkAssignmentMembership.membershipType == membership_type,
            FrameworkAssignmentMembership.status == "active",
        )
    )
    active_assignment = exists(
        select(FrameworkAssignment.id).where(
            FrameworkAssignment.id == assignment_column,
            FrameworkAssignment.tenantId == user_tenant(auth),
            FrameworkAssignment.status == "assigned",
            FrameworkAssignment.isDeleted.is_(False),
            assignment_subscription_filter(FrameworkAssignment, "active", datetime.now(UTC)),
        )
    )
    return and_(active_membership, active_assignment)


def user_role(auth: AuthenticatedUser) -> str:
    return str(auth.user.role or "").lower()


def user_tenant(auth: AuthenticatedUser) -> str | None:
    return str(auth.user.tenantId) if auth.user.tenantId else None


def task_assignee_filter(auth: AuthenticatedUser):
    """Tasks assigned directly to the current user or their role (for Action Required)."""
    user_id = str(auth.user.id)
    role = user_role(auth)
    tenant_id = user_tenant(auth)

    assignee_match = or_(
        WorkflowTask.assignedUserId == user_id,
        and_(WorkflowTask.assignedUserId.is_(None), WorkflowTask.assignedRole == role),
    )
    if role in {ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT}:
        return assignee_match
    membership_guard = active_evidence_assignment_filter(auth, WorkflowTask.assignmentId)
    if role in EVIDENCE_OPERATOR_MEMBERSHIPS:
        assignee_match = and_(
            assignee_match,
            or_(WorkflowTask.taskType != "evidence_collector_setup", membership_guard),
        )
    if tenant_id:
        return and_(
            or_(WorkflowTask.tenantId == tenant_id, WorkflowTask.tenantId.is_(None)),
            assignee_match,
        )
    return WorkflowTask.assignedUserId == user_id


def task_visibility_filter(auth: AuthenticatedUser):
    """Server-side authorization filter for WorkflowTask rows (assignees + outgoing requests)."""
    user_id = str(auth.user.id)
    role = user_role(auth)
    tenant_id = user_tenant(auth)

    recipient_match = or_(
        WorkflowTask.assignedUserId == user_id,
        and_(WorkflowTask.assignedUserId.is_(None), WorkflowTask.assignedRole == role),
        and_(WorkflowTask.itemType == "request", WorkflowTask.requesterUserId == user_id),
    )
    if role in {ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT}:
        return recipient_match
    membership_guard = active_evidence_assignment_filter(auth, WorkflowTask.assignmentId)
    if role in EVIDENCE_OPERATOR_MEMBERSHIPS:
        recipient_match = and_(
            recipient_match,
            or_(WorkflowTask.taskType != "evidence_collector_setup", membership_guard),
        )
    if tenant_id:
        return and_(
            or_(WorkflowTask.tenantId == tenant_id, WorkflowTask.tenantId.is_(None)),
            recipient_match,
        )
    return WorkflowTask.assignedUserId == user_id


def event_visibility_filter(auth: AuthenticatedUser):
    """Server-side authorization filter for WorkflowEvent rows."""
    role = user_role(auth)
    tenant_id = user_tenant(auth)
    user_id = str(auth.user.id)

    if role == ROLE_SUPERADMIN:
        return WorkflowEvent.eventType != "membership.internal_churn"
    if role == ROLE_GLOBAL_EXPERT:
        return or_(
            WorkflowEvent.actorUserId == user_id,
            WorkflowEvent.entityType.in_(["framework", "framework_access", "framework_category"]),
        )
    if tenant_id:
        membership_guard = active_evidence_assignment_filter(auth, WorkflowEvent.assignmentId)
        if role in EVIDENCE_OPERATOR_MEMBERSHIPS:
            return and_(WorkflowEvent.tenantId == tenant_id, membership_guard)
        return WorkflowEvent.tenantId == tenant_id
    return WorkflowEvent.actorUserId == user_id


def resolve_task_direction(task: WorkflowTask, user_id: str) -> str | None:
    if task.itemType != "request":
        return None
    if task.requesterUserId and str(task.requesterUserId) == user_id and task.assignedUserId != user_id:
        return "outgoing"
    return "incoming"


def assignment_block_reason(row: FrameworkAssignment) -> tuple[str, str] | None:
    sub_status = assignment_subscription_status(row)
    if sub_status == "revoked":
        return ("cancelled", INBOX_MESSAGES["ASSIGNMENT_REVOKED_READ_ONLY"])
    if sub_status == "expired":
        return ("blocked", INBOX_MESSAGES["SUBSCRIPTION_EXPIRED_READ_ONLY"])
    return None


async def load_assignment_maps(
    session,
    asgn_ids: set[str],
) -> tuple[dict[str, tuple[str, str]], dict[str, FrameworkAssignment]]:
    asgn_map: dict[str, FrameworkAssignment] = {}
    blocked: dict[str, tuple[str, str]] = {}
    if not asgn_ids:
        return blocked, asgn_map

    rows = (
        (await session.execute(select(FrameworkAssignment).where(FrameworkAssignment.id.in_(list(asgn_ids)))))
        .scalars()
        .all()
    )
    for row in rows:
        asgn_map[str(row.id)] = row
        reason = assignment_block_reason(row)
        if reason is not None:
            blocked[str(row.id)] = reason
    return blocked, asgn_map


async def load_org_map(session, org_ids: set[str], tenant_ids: set[str]) -> dict[str, Organization]:
    org_map: dict[str, Organization] = {}
    conditions = []
    if org_ids:
        conditions.append(Organization.id.in_(list(org_ids)))
    if tenant_ids:
        conditions.append(Organization.tenantId.in_(list(tenant_ids)))
    if not conditions:
        return org_map
    orgs = (await session.execute(select(Organization).where(or_(*conditions)))).scalars().all()
    for org in orgs:
        org_map[str(org.id)] = org
        if getattr(org, "tenantId", None):
            org_map[str(org.tenantId)] = org
    return org_map


async def load_enrichment_context(
    session,
    tasks: list[WorkflowTask],
    events: list[WorkflowEvent] | None = None,
) -> tuple[
    dict[str, tuple[str, str]],
    dict[str, FrameworkAssignment],
    dict[str, Framework],
    dict[str, Organization],
    dict[str, User],
]:
    ev_list = events or []
    asgn_ids = {str(t.assignmentId) for t in tasks if t.assignmentId} | {
        str(e.assignmentId) for e in ev_list if e.assignmentId
    }
    blocked, asgn_map = await load_assignment_maps(session, asgn_ids)

    fw_ids = (
        {str(t.frameworkId) for t in tasks if t.frameworkId}
        | {str(e.frameworkId) for e in ev_list if e.frameworkId}
        | {str(a.frameworkId) for a in asgn_map.values() if a.frameworkId}
    )
    fw_map: dict[str, Framework] = {}
    if fw_ids:
        fws = (await session.execute(select(Framework).where(Framework.id.in_(list(fw_ids))))).scalars().all()
        fw_map = {str(f.id): f for f in fws}

    org_ids = (
        {str(t.organizationId) for t in tasks if t.organizationId}
        | {str(e.organizationId) for e in ev_list if e.organizationId}
        | {str(a.organizationId) for a in asgn_map.values() if a.organizationId}
    )
    tenant_ids = {str(t.tenantId) for t in tasks if t.tenantId} | {
        str(e.tenantId) for e in ev_list if e.tenantId
    }
    org_map = await load_org_map(session, org_ids, tenant_ids)

    user_ids = {str(t.assignedUserId) for t in tasks if t.assignedUserId}
    user_map: dict[str, User] = {}
    if user_ids:
        users = (await session.execute(select(User).where(User.id.in_(list(user_ids))))).scalars().all()
        user_map = {str(u.id): u for u in users}

    return blocked, asgn_map, fw_map, org_map, user_map


async def upsert_expired_task_for_role(
    session,
    asgn: FrameworkAssignment,
    role: str,
    org_name: str,
) -> None:
    fw_name = getattr(asgn, "frameworkName", None) or "Assigned Framework"
    fw_ver = getattr(asgn, "frameworkVersion", None) or ""
    fw_label = f"{fw_name} ({fw_ver})" if fw_ver else fw_name
    fw_id = str(asgn.frameworkId) if asgn.frameworkId else None

    if role == ROLE_ORG_ADMIN:
        await upsert_workflow_task(
            session,
            task_type="subscription_expired_notice",
            title=f"Subscription Expired — {fw_label}",
            description="Framework subscription term has ended. Operational writes remain locked until Super Admin renews the subscription.",
            assigned_role=ROLE_ORG_ADMIN,
            tenant_id=str(asgn.tenantId),
            organization_id=str(asgn.organizationId),
            assignment_id=str(asgn.id),
            framework_id=fw_id,
            entity_type="framework_assignment",
            entity_id=str(asgn.id),
            framework_name=fw_name,
            framework_version=fw_ver,
            organization_name=org_name,
            priority="high",
            action_label="View Assignment",
            action_path=f"/assigned-frameworks/{asgn.id}",
            dedupe_key=f"asgn:{asgn.id}:expired:org-admin",
        )
        return

    await upsert_workflow_task(
        session,
        task_type="subscription_renewal",
        title=f"Renew Expired Subscription — {fw_label}",
        description=f"{org_name} framework subscription has expired. Renew subscription term to unlock operations.",
        assigned_role=ROLE_SUPERADMIN,
        tenant_id=str(asgn.tenantId),
        organization_id=str(asgn.organizationId),
        assignment_id=str(asgn.id),
        framework_id=fw_id,
        entity_type="framework_assignment",
        entity_id=str(asgn.id),
        framework_name=fw_name,
        framework_version=fw_ver,
        organization_name=org_name,
        priority="high",
        action_label="Renew Subscription",
        action_path="/framework-assignments",
        dedupe_key=f"asgn:{asgn.id}:expired:superadmin",
    )


async def sync_expired_subscription_tasks(session, auth: AuthenticatedUser) -> None:
    """Ensure active high-priority tasks exist for expired assignments (Org Admin & Super Admin)."""
    role = user_role(auth)
    if role not in {ROLE_SUPERADMIN, ROLE_ORG_ADMIN}:
        return
    tenant_id = user_tenant(auth)
    if role == ROLE_ORG_ADMIN and not tenant_id:
        return

    stmt = select(FrameworkAssignment).where(
        assignment_subscription_filter(FrameworkAssignment, "expired", datetime.now(UTC))
    )
    if role == ROLE_ORG_ADMIN:
        stmt = stmt.where(FrameworkAssignment.tenantId == tenant_id)

    expired_assignments = (await session.execute(stmt)).scalars().all()
    if not expired_assignments:
        return

    org_ids = {str(a.organizationId) for a in expired_assignments if a.organizationId}
    org_map = await load_org_map(session, org_ids, set())
    for asgn in expired_assignments:
        org = org_map.get(str(asgn.organizationId))
        org_name = org.name if org else "Organization"
        await upsert_expired_task_for_role(session, asgn, role, org_name)


def resolve_task_action(task: WorkflowTask, current_user_role: str) -> tuple[str, str]:
    if task.taskType == "category_access_request":
        if current_user_role == ROLE_GLOBAL_EXPERT:
            return "View Categories", "/framework-categories"
        return "Review Access Request", "/framework-category-access"
    if task.taskType == "evidence_collector_setup":
        deployment_framework_id = (task.metadataJson or {}).get("deploymentFrameworkId") or task.entityId
        if deployment_framework_id:
            query = urlencode({"frameworkId": str(deployment_framework_id)})
            return task.actionLabel or "Open Evidence Collector Setup", f"/evidence-collector-setup?{query}"
    return task.actionLabel or "Open", task.actionPath or "/my-workspace/inbox"


def resolve_org_display(
    is_official: bool,
    raw_org_name: str | None,
    org: Organization | None,
) -> str:
    if is_official:
        if not raw_org_name or raw_org_name == "VORA Platform":
            return "Global"
        return raw_org_name
    if org:
        return org.name
    if raw_org_name not in GLOBAL_ORG_PLACEHOLDERS:
        return str(raw_org_name)
    return "Organization"


def resolve_fw_display(
    raw_name: str | None,
    raw_ver: str | None,
    asgn: FrameworkAssignment | None,
    fw: Framework | None,
) -> tuple[str, str]:
    name = raw_name or (asgn.frameworkName if asgn else None) or (fw.frameworkName if fw else None) or ""
    ver = (asgn.frameworkVersion if asgn else None) or (fw.frameworkVersion if fw else None) or raw_ver or ""
    return name, ver


def resolve_owner_label(task: WorkflowTask, user_map: dict[str, User] | None) -> str:
    if task.assignedUserId and user_map:
        owner_user = user_map.get(str(task.assignedUserId))
        if owner_user:
            return owner_user.name
    role_key = str(task.assignedRole or "").lower()
    return ROLE_DISPLAY_LABELS.get(role_key, task.assignedRole)


def resolve_context_entities(
    assignment_id: str | None,
    framework_id: str | None,
    organization_id: str | None,
    tenant_id: str | None,
    asgn_map: dict[str, FrameworkAssignment] | None,
    fw_map: dict[str, Framework] | None,
    org_map: dict[str, Organization] | None,
) -> tuple[FrameworkAssignment | None, Framework | None, Organization | None]:
    asgn = (asgn_map or {}).get(str(assignment_id)) if assignment_id else None
    fw_id = framework_id or (asgn.frameworkId if asgn else None)
    fw = (fw_map or {}).get(str(fw_id)) if fw_id else None
    org_id = organization_id or (asgn.organizationId if asgn else None) or tenant_id
    org = (org_map or {}).get(str(org_id)) if org_id else None
    return asgn, fw, org


def serialize_task(
    task: WorkflowTask,
    current_user_id: str,
    current_user_role: str,
    blocked_map: dict[str, tuple[str, str]],
    asgn_map: dict[str, FrameworkAssignment] | None = None,
    fw_map: dict[str, Framework] | None = None,
    org_map: dict[str, Organization] | None = None,
    user_map: dict[str, User] | None = None,
) -> dict[str, Any]:
    effective_status = task.status
    blocked_reason = None
    asgn_key = str(task.assignmentId) if task.assignmentId else ""
    if (
        asgn_key
        and asgn_key in blocked_map
        and task.status in ACTIVE_WORKFLOW_TASK_STATUSES
        and task.taskType not in EXPIRED_TASK_TYPES
    ):
        effective_status, blocked_reason = blocked_map[asgn_key]

    action_label, action_path = resolve_task_action(task, current_user_role)
    asgn, fw, org = resolve_context_entities(
        task.assignmentId,
        task.frameworkId,
        task.organizationId,
        task.tenantId,
        asgn_map,
        fw_map,
        org_map,
    )

    fw_name, fw_ver = resolve_fw_display(task.frameworkName, task.frameworkVersion, asgn, fw)
    org_name = resolve_org_display(task.scope == "official", task.organizationName, org)
    task_title = task.title
    task_description = task.description or ""
    if task.taskType == "assign_primary_roles":
        task_title = (
            format_message(
                INBOX_MESSAGES["ASSIGN_FRAMEWORK_ROLES_TITLE"],
                framework_name=fw_name,
            )
            if fw_name
            else INBOX_MESSAGES["ASSIGN_FRAMEWORK_ROLES_TITLE_FALLBACK"]
        )
        task_description = INBOX_MESSAGES["ASSIGN_FRAMEWORK_ROLES_DESCRIPTION"]

    return {
        "id": task.id,
        "itemType": task.itemType,
        "direction": resolve_task_direction(task, current_user_id),
        "scope": task.scope,
        "taskType": task.taskType,
        "title": task_title,
        "description": task_description,
        "status": effective_status,
        "priority": task.priority,
        "frameworkId": task.frameworkId,
        "assignmentId": task.assignmentId,
        "entityType": task.entityType,
        "entityId": task.entityId,
        "frameworkName": fw_name,
        "frameworkVersion": fw_ver,
        "organizationName": org_name,
        "currentOwner": resolve_owner_label(task, user_map),
        "currentOwnerUserId": task.assignedUserId,
        "currentOwnerRole": task.assignedRole,
        "requester": task.requesterName or "System",
        "requesterRole": task.requesterRole,
        "createdAt": task.createdAt,
        "dueAt": task.dueAt,
        "actionLabel": action_label,
        "actionPath": action_path,
        "blockedReason": blocked_reason,
        "isRead": task.status != WORKFLOW_TASK_STATUS_PENDING,
    }


def resolve_event_action(ev: WorkflowEvent, current_user_role: str) -> tuple[str, str]:
    if ev.entityType == "framework_access":
        if current_user_role == ROLE_GLOBAL_EXPERT:
            return "View Categories", "/framework-categories"
        return "View Access", "/framework-category-access"
    if ev.assignmentId:
        return "View Tracking", f"/my-workspace/framework-tracking/assignment:{ev.assignmentId}"
    if ev.frameworkId:
        return "View Tracking", f"/my-workspace/framework-tracking/framework:{ev.frameworkId}"
    return "View Tracking", "/my-workspace/framework-tracking"


def serialize_event(
    ev: WorkflowEvent,
    current_user_role: str = "",
    asgn_map: dict[str, FrameworkAssignment] | None = None,
    fw_map: dict[str, Framework] | None = None,
    org_map: dict[str, Organization] | None = None,
) -> dict[str, Any]:
    action_label, action_path = resolve_event_action(ev, current_user_role)
    meta = ev.metadataJson or {}
    asgn, fw, org = resolve_context_entities(
        ev.assignmentId,
        ev.frameworkId,
        ev.organizationId,
        ev.tenantId,
        asgn_map,
        fw_map,
        org_map,
    )
    is_official = not ev.assignmentId

    fw_name, fw_ver = resolve_fw_display(meta.get("frameworkName"), ev.version, asgn, fw)
    org_name = resolve_org_display(is_official, meta.get("organizationName"), org)

    return {
        "id": f"evt-{ev.id}",
        "itemType": "activity",
        "direction": None,
        "scope": "official" if is_official else "assignment",
        "taskType": ev.eventType,
        "title": ev.title,
        "description": ev.description or ev.remarks or "",
        "status": "completed",
        "priority": "low",
        "frameworkId": ev.frameworkId,
        "assignmentId": ev.assignmentId,
        "entityType": ev.entityType,
        "entityId": ev.entityId,
        "frameworkName": fw_name,
        "frameworkVersion": fw_ver,
        "organizationName": org_name,
        "currentOwner": ev.actorName or "System",
        "currentOwnerRole": ev.actorRole,
        "requester": ev.actorName or "System",
        "requesterRole": ev.actorRole,
        "createdAt": ev.createdAt,
        "dueAt": None,
        "actionLabel": action_label,
        "actionPath": action_path,
        "blockedReason": None,
        "isRead": True,
    }


def build_inbox_task_stmt(
    auth: AuthenticatedUser,
    tab: str,
    status: str | None,
    priority: str | None,
    q: str | None,
):
    base_filter = task_assignee_filter(auth) if tab == "action-required" else task_visibility_filter(auth)
    stmt = select(WorkflowTask).where(base_filter).order_by(desc(WorkflowTask.createdAt))
    if tab == "action-required":
        stmt = stmt.where(WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES))
    if status and status != "all":
        stmt = stmt.where(WorkflowTask.status == status)
    if priority and priority != "all":
        stmt = stmt.where(WorkflowTask.priority == priority)
    if q and q.strip():
        stmt = apply_search_filter(
            WorkflowTask, q.strip(), ["title", "description", "frameworkName", "organizationName"], stmt
        )
    return stmt


async def fetch_all_tab_combined(
    session,
    auth: AuthenticatedUser,
    task_stmt,
    include_events: bool,
    q: str | None,
    fetch_cap: int,
) -> list[dict[str, Any]]:
    user_id = str(auth.user.id)
    role = user_role(auth)
    tasks = list((await session.execute(task_stmt.limit(fetch_cap))).scalars().all())
    events: list[WorkflowEvent] = []
    if include_events:
        ev_stmt = (
            select(WorkflowEvent).where(event_visibility_filter(auth)).order_by(desc(WorkflowEvent.createdAt))
        )
        if q and q.strip():
            ev_stmt = apply_search_filter(
                WorkflowEvent, q.strip(), ["title", "description", "remarks"], ev_stmt
            )
        events = list((await session.execute(ev_stmt.limit(fetch_cap))).scalars().all())

    blocked_map, asgn_map, fw_map, org_map, user_map = await load_enrichment_context(session, tasks, events)
    combined = [
        serialize_task(t, user_id, role, blocked_map, asgn_map, fw_map, org_map, user_map) for t in tasks
    ]
    combined.extend(serialize_event(ev, role, asgn_map, fw_map, org_map) for ev in events)
    combined.sort(key=lambda item: item["createdAt"], reverse=True)
    return combined


async def serialize_tasks_payload(
    session,
    tasks: list[WorkflowTask],
    auth: AuthenticatedUser,
) -> list[dict[str, Any]]:
    user_id = str(auth.user.id)
    role = user_role(auth)
    blocked_map, asgn_map, fw_map, org_map, user_map = await load_enrichment_context(session, tasks)
    return [serialize_task(t, user_id, role, blocked_map, asgn_map, fw_map, org_map, user_map) for t in tasks]
