"""Framework tracking & lifecycle timeline helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, select
from vora_shared.auth import AuthenticatedUser
from vora_shared.data_format import format_optional_user_ref
from vora_shared.framework_access import assignment_subscription_status
from vora_shared.messages import FRAMEWORK_TRACKING_MESSAGES
from vora_shared.models import (
    DeploymentFramework,
    Framework,
    FrameworkAccess,
    FrameworkAssignment,
    FrameworkAssignmentMembership,
    FrameworkCategory,
    Organization,
    User,
    WorkflowEvent,
    WorkflowTask,
)
from vora_shared.responses import error, success
from vora_shared.roles import (
    ROLE_DISPLAY_LABELS,
    ROLE_GLOBAL_EXPERT,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_ORG_IT_ADMIN,
    ROLE_SUPERADMIN,
)


def serialize_timeline(events: list[WorkflowEvent]) -> list[dict[str, Any]]:
    return [
        {
            "id": ev.id,
            "stage": ev.stage or "Workflow",
            "title": ev.title,
            "actor": ev.actorName or "System",
            "role": ev.actorRole or "System",
            "at": ev.createdAt,
            "remarks": ev.remarks or ev.description or "",
            "version": ev.version or "—",
        }
        for ev in events
    ]


def resolve_package_stage(latest: dict[str, Any]) -> tuple[str, str, str]:
    pkg_status = str(latest.get("status") or "").lower()
    pkg_type = str(latest.get("type") or "").lower()
    expert_review = latest.get("expertReview")
    review_status = str(expert_review.get("status") or "").lower() if isinstance(expert_review, dict) else ""
    if pkg_status == "live" or pkg_type == "deployed":
        return "LIVE Deployed", "live", "live"
    if pkg_status == "approved" or pkg_type == "approved" or review_status == "approved":
        return "Approved", "approved", "in_progress"
    if pkg_type == "in-review":
        return "Expert Review", "in_review", "in_review"
    return "Package Prep", "preparation", "in_progress"


def resolve_assignment_stage(
    asgn: FrameworkAssignment,
    dep: DeploymentFramework | None,
) -> tuple[str, str, str]:
    """Return (currentStage, stageKey, stageStatus) for an organization assignment."""
    sub_status = assignment_subscription_status(asgn)
    if sub_status == "revoked":
        return "Assignment Revoked", "assigned", "revoked"
    if sub_status == "expired":
        return "Subscription Expired", "live", "expired"

    if dep and isinstance(dep.packages, list) and dep.packages:
        latest = dep.packages[-1]
        if isinstance(latest, dict):
            return resolve_package_stage(latest)
        return "Package Prep", "preparation", "in_progress"

    if getattr(asgn, "isFinalized", False):
        return "Package Prep", "preparation", "in_progress"
    return "Assessment", "assessment", "in_progress"


def resolve_official_pending_owner(is_finalized: bool, expert: User | None) -> str:
    if is_finalized:
        return "Ready for Org Assignment"
    expert_name = expert.name if expert else "Global Expert"
    return f"{expert_name} (Global Expert)"


async def load_official_lookups(
    session,
    frameworks: list[Framework],
) -> tuple[dict[str, str], dict[str, User]]:
    cat_ids = {str(f.frameworkCategoryId) for f in frameworks if getattr(f, "frameworkCategoryId", None)}
    cat_map: dict[str, str] = {}
    if cat_ids:
        cats = (
            (await session.execute(select(FrameworkCategory).where(FrameworkCategory.id.in_(list(cat_ids)))))
            .scalars()
            .all()
        )
        cat_map = {str(c.id): c.frameworkCategoryName for c in cats}

    user_ids = {str(f.uploadedBy) for f in frameworks if getattr(f, "uploadedBy", None)}
    user_map: dict[str, User] = {}
    if user_ids:
        users = (await session.execute(select(User).where(User.id.in_(list(user_ids))))).scalars().all()
        user_map = {str(u.id): u for u in users}

    return cat_map, user_map


def build_official_item(
    fw: Framework,
    cat_map: dict[str, str],
    user_map: dict[str, User],
) -> dict[str, Any]:
    approval_dict = fw.approval if isinstance(fw.approval, dict) else {}
    fw_status = str(approval_dict.get("status") or "").lower()
    is_finalized = fw_status in {"approved", "finalized"}
    uploader_id = str(fw.uploadedBy) if getattr(fw, "uploadedBy", None) else ""
    expert = user_map.get(uploader_id)

    return {
        "id": f"framework:{fw.id}",
        "scope": "official",
        "categoryName": cat_map.get(str(getattr(fw, "frameworkCategoryId", "")), ""),
        "frameworkName": fw.frameworkName,
        "frameworkCode": fw.frameworkCode,
        "frameworkVersion": fw.frameworkVersion,
        "organizationName": "VORA Official Catalog",
        "currentStage": "Finalized in Catalog" if is_finalized else "AI Extraction & Review",
        "stageKey": "finalized" if is_finalized else "extraction",
        "stageStatus": "live" if is_finalized else "in_progress",
        "subscriptionStatus": None,
        "subscriptionStartsAt": None,
        "subscriptionEndsAt": None,
        "assignedAuditor": None,
        "assignedExpert": {
            "name": expert.name if expert else "Global Expert",
            "email": expert.email if expert else "",
        },
        "pendingOwner": resolve_official_pending_owner(is_finalized, expert),
        "lastActivityAt": fw.updatedAt or fw.createdAt,
    }


async def load_official_items(session, auth: AuthenticatedUser) -> list[dict[str, Any]]:
    role = str(auth.user.role or "").lower()
    stmt = select(Framework).order_by(desc(Framework.updatedAt))
    if role == ROLE_GLOBAL_EXPERT:
        granted_cat_ids = (
            (
                await session.execute(
                    select(FrameworkAccess.frameworkCategoryId).where(
                        FrameworkAccess.expertId == str(auth.user.id),
                        FrameworkAccess.status == "approved",
                    )
                )
            )
            .scalars()
            .all()
        )
        if granted_cat_ids:
            stmt = stmt.where(Framework.frameworkCategoryId.in_(list(granted_cat_ids)))
        else:
            stmt = stmt.where(Framework.uploadedBy == str(auth.user.id))

    frameworks = list((await session.execute(stmt)).scalars().all())
    if not frameworks:
        return []

    cat_map, user_map = await load_official_lookups(session, frameworks)
    return [build_official_item(fw, cat_map, user_map) for fw in frameworks]


async def load_assignment_lookups(
    session,
    assignments: list[FrameworkAssignment],
) -> tuple[
    dict[str, Framework],
    dict[str, Organization],
    dict[str, DeploymentFramework],
    dict[str, dict[str, User]],
    dict[str, User],
]:
    asgn_ids = [str(a.id) for a in assignments]
    fw_ids = {str(a.frameworkId) for a in assignments if a.frameworkId}
    org_ids = {str(a.organizationId) for a in assignments if a.organizationId}

    fw_map: dict[str, Framework] = {}
    if fw_ids:
        fws = (await session.execute(select(Framework).where(Framework.id.in_(list(fw_ids))))).scalars().all()
        fw_map = {str(f.id): f for f in fws}

    org_map: dict[str, Organization] = {}
    if org_ids:
        orgs = (
            (await session.execute(select(Organization).where(Organization.id.in_(list(org_ids)))))
            .scalars()
            .all()
        )
        org_map = {str(o.id): o for o in orgs}

    deps = (
        (
            await session.execute(
                select(DeploymentFramework).where(DeploymentFramework.assignedFrameworkId.in_(asgn_ids))
            )
        )
        .scalars()
        .all()
    )
    dep_map = {str(d.assignedFrameworkId): d for d in deps}

    memberships = (
        (
            await session.execute(
                select(FrameworkAssignmentMembership).where(
                    FrameworkAssignmentMembership.assignmentId.in_(asgn_ids),
                    FrameworkAssignmentMembership.status == "active",
                )
            )
        )
        .scalars()
        .all()
    )
    history_user_ids = collect_history_user_ids(assignments, memberships)
    history_user_map: dict[str, User] = {}
    if history_user_ids:
        users = (
            (await session.execute(select(User).where(User.id.in_(list(history_user_ids))))).scalars().all()
        )
        history_user_map = {str(u.id): u for u in users}

    member_by_asgn: dict[str, dict[str, User]] = {}
    for m in memberships:
        u = history_user_map.get(str(m.userId))
        if u:
            member_by_asgn.setdefault(str(m.assignmentId), {})[str(m.membershipType)] = u

    return fw_map, org_map, dep_map, member_by_asgn, history_user_map


def collect_history_user_ids(assignments, memberships) -> set[str]:
    user_ids = {str(member.userId) for member in memberships if member.userId}
    for assignment in assignments:
        user_ids.update(assignment_history_user_ids(assignment))
    return user_ids


def assignment_history_user_ids(assignment: FrameworkAssignment) -> set[str]:
    user_ids = set()
    if assignment.uploadedBy:
        user_ids.add(str(assignment.uploadedBy))
    for event in assignment.assignmentHistory or []:
        user_ids.update(event_user_ids(event))
    for term in assignment.subscriptionHistory or []:
        if isinstance(term, dict) and term.get("renewedBy"):
            user_ids.add(str(term["renewedBy"]))
    return user_ids


def event_user_ids(event: Any) -> set[str]:
    if not isinstance(event, dict):
        return set()
    user_ids = {str(event["by"])} if event.get("by") else set()
    details = event.get("details")
    if not isinstance(details, dict):
        return user_ids
    detail_keys = (
        "previousAuditorId",
        "newAuditorId",
        "previousExpertId",
        "newExpertId",
        "previousItAdminId",
        "newItAdminId",
        "previousOrgFrameworkSpecialistId",
        "newOrgFrameworkSpecialistId",
    )
    user_ids.update(str(details[key]) for key in detail_keys if details.get(key))
    return user_ids


def resolve_assignment_pending_owner(
    stage_key: str,
    stage_status: str,
    auditor: User | None,
    expert: User | None,
) -> str:
    if stage_key == "live" and stage_status == "live":
        return "Continuous Monitoring (LIVE)"
    if stage_key == "in_review" and expert:
        return f"{expert.name} (Org Expert)"
    if auditor:
        return f"{auditor.name} (Org Auditor)"
    return "Org Admin"


def resolve_assignment_last_activity(
    dep: DeploymentFramework | None,
    asgn: FrameworkAssignment,
) -> Any:
    if dep and dep.updatedAt:
        return dep.updatedAt
    return asgn.updatedAt or asgn.createdAt


def user_summary(user: User | None) -> dict[str, str]:
    if user:
        return {"name": user.name, "email": user.email}
    return {"name": "Unassigned", "email": "—"}


_ROLE_MEMBERSHIP_KEY = {
    ROLE_ORG_AUDITOR: "primary_auditor",
    ROLE_ORG_EXPERT: "primary_expert",
    ROLE_ORG_IT_ADMIN: "primary_it_admin",
    ROLE_ORG_FRAMEWORK_SPECIALIST: "primary_specialist",
}

_SETUP_TASK_STATUS_MAP = {
    "pending": "not_started",
    "in_progress": "in_progress",
    "completed": "ready",
    "cancelled": "blocked",
}

_SETUP_EVENT_STATUS_OVERRIDE = {
    "evidence_collector.invitation_failed": "blocked",
    "evidence_collector.monitoring_started": "running",
}

_SETUP_EVENT_TYPES = {
    "evidence_collector.setup_required",
    "evidence_collector.invitation_sent",
    "evidence_collector.invitation_failed",
    "evidence_collector.agent_registered",
    "evidence_collector.agent_reporting",
    "evidence_collector.setup_ready",
    "evidence_collector.monitoring_started",
}


def _role_matches_assignment(role: str, user_id: str, members: dict[str, User]) -> bool:
    membership_key = _ROLE_MEMBERSHIP_KEY.get(role)
    if not membership_key:
        return True
    member = members.get(membership_key)
    return bool(member and str(member.id) == user_id)


def _resolve_setup_status(setup_task: WorkflowTask | None, setup_event: WorkflowEvent | None) -> str:
    setup_status = (
        _SETUP_TASK_STATUS_MAP.get(str(setup_task.status), "not_started") if setup_task else "not_started"
    )
    if setup_event:
        override = _SETUP_EVENT_STATUS_OVERRIDE.get(str(setup_event.eventType))
        if override:
            return override
    return setup_status


def _live_package_version(dep: DeploymentFramework | None) -> str | None:
    if not dep:
        return None
    for package in dep.packages or []:
        if isinstance(package, dict) and package.get("status") == "live":
            return str(package.get("packageVersion") or "")
    return None


async def _load_live_setup_tasks(
    session, assignment_ids: list[str], dep_map: dict[str, DeploymentFramework]
) -> dict[str, WorkflowTask]:
    setup_tasks = (
        (
            await session.execute(
                select(WorkflowTask)
                .where(
                    WorkflowTask.assignmentId.in_(assignment_ids),
                    WorkflowTask.taskType == "evidence_collector_setup",
                )
                .order_by(desc(WorkflowTask.updatedAt))
            )
        )
        .scalars()
        .all()
    )
    by_asgn: dict[str, WorkflowTask] = {}
    for task in setup_tasks:
        assignment_key = str(task.assignmentId)
        live_version = _live_package_version(dep_map.get(assignment_key))
        task_version = str((task.metadataJson or {}).get("packageVersion") or "")
        if live_version and task_version == live_version:
            by_asgn.setdefault(assignment_key, task)
    return by_asgn


async def _load_live_setup_events(
    session, assignment_ids: list[str], dep_map: dict[str, DeploymentFramework]
) -> dict[str, WorkflowEvent]:
    setup_events = (
        (
            await session.execute(
                select(WorkflowEvent)
                .where(
                    WorkflowEvent.assignmentId.in_(assignment_ids),
                    WorkflowEvent.eventType.in_(_SETUP_EVENT_TYPES),
                )
                .order_by(desc(WorkflowEvent.createdAt))
            )
        )
        .scalars()
        .all()
    )
    by_asgn: dict[str, WorkflowEvent] = {}
    for event in setup_events:
        assignment_key = str(event.assignmentId)
        live_version = _live_package_version(dep_map.get(assignment_key))
        event_version = str((event.metadataJson or {}).get("packageVersion") or event.version or "")
        if live_version and event_version == live_version:
            by_asgn.setdefault(assignment_key, event)
    return by_asgn


def build_assignment_item(
    asgn: FrameworkAssignment,
    role: str,
    user_id: str,
    fw_map: dict[str, Framework],
    org_map: dict[str, Organization],
    dep_map: dict[str, DeploymentFramework],
    member_by_asgn: dict[str, dict[str, User]],
    setup_task_by_asgn: dict[str, WorkflowTask] | None = None,
    setup_event_by_asgn: dict[str, WorkflowEvent] | None = None,
) -> dict[str, Any] | None:
    members = member_by_asgn.get(str(asgn.id), {})
    if not _role_matches_assignment(role, user_id, members):
        return None

    auditor = members.get("primary_auditor")
    expert = members.get("primary_expert")
    it_admin = members.get("primary_it_admin")
    framework_specialist = members.get("primary_specialist")
    fw = fw_map.get(str(asgn.frameworkId))
    org = org_map.get(str(asgn.organizationId))
    dep = dep_map.get(str(asgn.id))
    cur_stage, stage_key, stage_status = resolve_assignment_stage(asgn, dep)
    setup_task = (setup_task_by_asgn or {}).get(str(asgn.id))
    setup_event = (setup_event_by_asgn or {}).get(str(asgn.id))
    setup_status = _resolve_setup_status(setup_task, setup_event)

    return {
        "id": f"assignment:{asgn.id}",
        "scope": "assignment",
        "frameworkName": fw.frameworkName if fw else "Assigned Framework",
        "frameworkCode": fw.frameworkCode if fw else "",
        "frameworkVersion": fw.frameworkVersion if fw else "",
        "organizationName": org.name if org else "Organization",
        "currentStage": cur_stage,
        "stageKey": stage_key,
        "stageStatus": stage_status,
        "subscriptionStatus": assignment_subscription_status(asgn),
        "subscriptionStartsAt": getattr(asgn, "subscriptionStartsAt", None),
        "subscriptionEndsAt": getattr(asgn, "subscriptionEndsAt", None),
        "assignedAuditor": user_summary(auditor),
        "assignedExpert": user_summary(expert),
        "assignedItAdmin": user_summary(it_admin),
        "assignedFrameworkSpecialist": user_summary(framework_specialist),
        "evidenceCollectorSetupStatus": setup_status if stage_key == "live" else "not_started",
        "evidenceCollectorSetupTaskId": str(setup_task.id) if setup_task else None,
        "pendingOwner": resolve_assignment_pending_owner(stage_key, stage_status, auditor, expert),
        "lastActivityAt": resolve_assignment_last_activity(dep, asgn),
    }


async def load_assignment_items(session, auth: AuthenticatedUser) -> list[dict[str, Any]]:
    role = str(auth.user.role or "").lower()
    stmt = select(FrameworkAssignment).order_by(desc(FrameworkAssignment.updatedAt))
    if role != ROLE_SUPERADMIN:
        if not auth.user.tenantId:
            return []
        stmt = stmt.where(FrameworkAssignment.tenantId == str(auth.user.tenantId))

    assignments = list((await session.execute(stmt)).scalars().all())
    if not assignments:
        return []

    fw_map, org_map, dep_map, member_by_asgn, _ = await load_assignment_lookups(session, assignments)
    assignment_ids = [str(a.id) for a in assignments]
    setup_task_by_asgn = await _load_live_setup_tasks(session, assignment_ids, dep_map)
    setup_event_by_asgn = await _load_live_setup_events(session, assignment_ids, dep_map)

    user_id = str(auth.user.id)
    items: list[dict[str, Any]] = []

    for asgn in assignments:
        item = build_assignment_item(
            asgn,
            role,
            user_id,
            fw_map,
            org_map,
            dep_map,
            member_by_asgn,
            setup_task_by_asgn,
            setup_event_by_asgn,
        )
        if item is not None:
            items.append(item)
    return items


def matches_tracking_filters(
    item: dict[str, Any],
    query_text: str,
    stage: str | None,
    sub: str | None,
) -> bool:
    if stage and stage != "all" and item["stageStatus"] != stage:
        return False
    if sub and sub != "all" and item["scope"] != "official" and item["subscriptionStatus"] != sub:
        return False
    if not query_text:
        return True
    haystack = " ".join(
        [
            str(item.get("frameworkName") or ""),
            str(item.get("frameworkCode") or ""),
            str(item.get("organizationName") or ""),
            str(item.get("pendingOwner") or ""),
        ]
    ).lower()
    return query_text in haystack


def _resolve_package_user_label(raw_id: Any, users_by_id: dict[str, User] | None, fallback: str) -> str:
    if not raw_id:
        return fallback
    uid = str(raw_id)
    user = (users_by_id or {}).get(uid)
    ref = format_optional_user_ref(user, uid)
    return (ref.get("name") if ref else None) or fallback


def serialize_package_versions(
    dep: DeploymentFramework | None, users_by_id: dict[str, User] | None = None
) -> list[dict[str, Any]]:
    if not dep or not isinstance(dep.packages, list):
        return []
    versions: list[dict[str, Any]] = []
    for pkg in dep.packages:
        if not isinstance(pkg, dict):
            continue
        rev = pkg.get("expertReview") or {}
        versions.append(
            {
                "version": pkg.get("packageVersion") or "v1.0.0",
                "bumpType": pkg.get("bumpType") or "Minor",
                "submittedBy": _resolve_package_user_label(rev.get("requestedBy"), users_by_id, "Auditor"),
                "submittedAt": (
                    rev.get("requestedAt")
                    or pkg.get("updatedAt")
                    or pkg.get("createdAt")
                    or dep.updatedAt
                    or dep.createdAt
                ),
                "reviewer": _resolve_package_user_label(rev.get("assignedExpert"), users_by_id, "Org Expert"),
                "decision": str(rev.get("status") or pkg.get("status") or "Draft").title(),
                "remarks": rev.get("comments") or "",
            }
        )
    versions.reverse()
    return versions


def get_membership_history(
    asgn: FrameworkAssignment | None, role: str, users_by_id: dict[str, User]
) -> list[dict[str, Any]]:
    if role == ROLE_SUPERADMIN or not asgn:
        return []
    return [
        serialize_membership_event(event, users_by_id)
        for event in getattr(asgn, "assignmentHistory", None) or []
        if is_membership_event(event)
    ]


MEMBERSHIP_HISTORY_ACTIONS = {
    "auditor_assigned",
    "auditor_reassigned",
    "auditor_unassigned",
    "expert_assigned",
    "expert_reassigned",
    "expert_unassigned",
    "it_admin_assigned",
    "it_admin_reassigned",
    "it_admin_unassigned",
    "specialist_assigned",
    "specialist_reassigned",
    "specialist_unassigned",
}


def is_membership_event(event: Any) -> bool:
    return isinstance(event, dict) and event.get("action") in MEMBERSHIP_HISTORY_ACTIONS


def history_user_name(user_id: Any, users_by_id: dict[str, User], missing_name: str) -> str:
    user = users_by_id.get(str(user_id)) if user_id else None
    if user:
        return user.name
    return missing_name


def _history_user_ref(raw_id: Any, users_by_id: dict[str, User]) -> dict[str, Any] | None:
    if not raw_id:
        return None
    uid = str(raw_id)
    return format_optional_user_ref(users_by_id.get(uid), uid)


def serialize_membership_event(event: dict[str, Any], users_by_id: dict[str, User]) -> dict[str, Any]:
    details = event.get("details")
    if not isinstance(details, dict):
        details = {}
    action = str(event["action"])
    if action.startswith("auditor_"):
        member_key, role_label = "Auditor", "Auditor"
    elif action.startswith("expert_"):
        member_key, role_label = "Expert", "Expert"
    elif action.startswith("it_admin_"):
        member_key, role_label = "ItAdmin", ROLE_DISPLAY_LABELS[ROLE_ORG_IT_ADMIN]
    elif action.startswith("specialist_"):
        member_key, role_label = (
            "OrgFrameworkSpecialist",
            ROLE_DISPLAY_LABELS[ROLE_ORG_FRAMEWORK_SPECIALIST],
        )
    else:
        return {
            "action": action.replace("_", " ").title(),
            "user": "Former user",
            "targetUser": None,
            "note": details.get("reason") or "",
            "by": history_user_name(event.get("by"), users_by_id, "Former user"),
            "actorUser": _history_user_ref(event.get("by"), users_by_id),
            "at": event.get("date"),
        }
    target_id = details.get(f"new{member_key}Id") or details.get(f"previous{member_key}Id")
    actor_id = event.get("by")
    subject_fallback = "Unassigned" if not target_id else "Former user"
    actor_fallback = "System" if not actor_id else "Former user"
    return {
        "action": f"{role_label} {action.rsplit('_', 1)[-1]}",
        "user": history_user_name(target_id, users_by_id, subject_fallback),
        "targetUser": _history_user_ref(target_id, users_by_id),
        "note": details.get("reason") or "",
        "by": history_user_name(actor_id, users_by_id, actor_fallback),
        "actorUser": _history_user_ref(actor_id, users_by_id),
        "at": event.get("date"),
    }


def serialize_subscription_history(
    asgn: FrameworkAssignment | None, users_by_id: dict[str, User]
) -> list[dict[str, Any]]:
    if not asgn:
        return []
    serialized = []
    terms = list(getattr(asgn, "subscriptionHistory", None) or [])
    if asgn.subscriptionStartsAt or asgn.subscriptionEndsAt:
        latest_actor_id = latest_subscription_actor_id(terms)
        actor_id = latest_actor_id or asgn.uploadedBy
        serialized.append(serialize_current_subscription_term(asgn, actor_id, users_by_id))

    for term in reversed(terms):
        if not isinstance(term, dict):
            continue
        serialized.append(serialize_subscription_term(term, users_by_id))
    return serialized


def _resolve_previous_term_status(term: dict[str, Any]) -> str:
    raw_end = term.get("endsAt")
    end_dt: datetime | None = None
    if isinstance(raw_end, datetime):
        end_dt = raw_end if raw_end.tzinfo else raw_end.replace(tzinfo=UTC)
    elif isinstance(raw_end, str) and raw_end.strip():
        try:
            parsed = datetime.fromisoformat(raw_end.strip())
            end_dt = parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
        except ValueError:
            end_dt = None
    if end_dt is not None and end_dt <= datetime.now(UTC):
        return "expired"
    stored = str(term.get("status") or "").lower()
    if not stored or stored == "active":
        return "superseded"
    return stored


def serialize_subscription_term(term: dict[str, Any], users_by_id: dict[str, User]) -> dict[str, Any]:
    actor_id = term.get("renewedBy")
    fallback = "Former user" if actor_id else "—"
    return {
        "event": "Previous Subscription Term",
        "startsAt": term.get("startsAt"),
        "endsAt": term.get("endsAt"),
        "status": _resolve_previous_term_status(term),
        "by": history_user_name(actor_id, users_by_id, fallback),
        "actorUser": _history_user_ref(actor_id, users_by_id),
        "at": term.get("renewedAt"),
        "reason": term.get("reason") or "",
    }


def latest_subscription_actor_id(terms: list[Any]) -> Any:
    if not terms or not isinstance(terms[-1], dict):
        return None
    return terms[-1].get("renewedBy")


def serialize_current_subscription_term(
    assignment: FrameworkAssignment, actor_id: Any, users_by_id: dict[str, User]
) -> dict[str, Any]:
    fallback = "Former user" if actor_id else "—"
    return {
        "event": "Current Subscription Term",
        "startsAt": assignment.subscriptionStartsAt,
        "endsAt": assignment.subscriptionEndsAt,
        "status": assignment_subscription_status(assignment),
        "by": history_user_name(actor_id, users_by_id, fallback),
        "actorUser": _history_user_ref(actor_id, users_by_id),
        "at": assignment.subscriptionStartsAt,
        "reason": "",
    }


async def get_official_detail(session, tracking_id: str, role: str, auth: AuthenticatedUser):
    if role not in {ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT}:
        return error(FRAMEWORK_TRACKING_MESSAGES["FORBIDDEN"], 403)
    fw_id = tracking_id.split(":", 1)[1]
    official_items = await load_official_items(session, auth)
    match = next((item for item in official_items if item["id"] == tracking_id), None)
    if not match:
        return error(FRAMEWORK_TRACKING_MESSAGES["NOT_FOUND"], 404)

    events = (
        (
            await session.execute(
                select(WorkflowEvent)
                .where(
                    WorkflowEvent.frameworkId == fw_id,
                    WorkflowEvent.entityType == "framework",
                    WorkflowEvent.assignmentId.is_(None),
                )
                .order_by(desc(WorkflowEvent.createdAt))
            )
        )
        .scalars()
        .all()
    )
    return success(
        {
            **match,
            "timeline": serialize_timeline(list(events)),
            "packageVersions": [],
            "membershipHistory": [],
            "subscriptionHistory": [],
        },
        FRAMEWORK_TRACKING_MESSAGES["DETAIL_RETRIEVED"],
    )


async def get_assignment_detail(session, tracking_id: str, role: str, auth: AuthenticatedUser):
    if role == ROLE_GLOBAL_EXPERT:
        return error(FRAMEWORK_TRACKING_MESSAGES["FORBIDDEN"], 403)
    asgn_id = tracking_id.split(":", 1)[1] if tracking_id.startswith("assignment:") else tracking_id
    assignment_items = await load_assignment_items(session, auth)
    match = next((item for item in assignment_items if item["id"] == f"assignment:{asgn_id}"), None)
    if not match:
        return error(FRAMEWORK_TRACKING_MESSAGES["NOT_FOUND"], 404)

    asgn = await session.get(FrameworkAssignment, asgn_id)
    dep = await session.scalar(
        select(DeploymentFramework).where(DeploymentFramework.assignedFrameworkId == asgn_id)
    )
    events = (
        (
            await session.execute(
                select(WorkflowEvent)
                .where(WorkflowEvent.assignmentId == asgn_id)
                .order_by(desc(WorkflowEvent.createdAt))
            )
        )
        .scalars()
        .all()
    )
    if asgn:
        _, _, _, _, history_user_map = await load_assignment_lookups(session, [asgn])
    else:
        history_user_map = {}

    if dep and isinstance(dep.packages, list):
        pkg_user_ids = {
            str(uid)
            for pkg in dep.packages
            if isinstance(pkg, dict)
            for uid in (
                (pkg.get("expertReview") or {}).get("requestedBy"),
                (pkg.get("expertReview") or {}).get("assignedExpert"),
            )
            if uid and str(uid) not in history_user_map
        }
        if pkg_user_ids:
            extra_users = (
                (await session.execute(select(User).where(User.id.in_(list(pkg_user_ids))))).scalars().all()
            )
            for u in extra_users:
                history_user_map[str(u.id)] = u

    subscription_history = serialize_subscription_history(asgn, history_user_map)

    return success(
        {
            **match,
            "timeline": serialize_timeline(list(events)),
            "packageVersions": serialize_package_versions(dep, history_user_map),
            "membershipHistory": get_membership_history(asgn, role, history_user_map),
            "subscriptionHistory": subscription_history,
        },
        FRAMEWORK_TRACKING_MESSAGES["DETAIL_RETRIEVED"],
    )
