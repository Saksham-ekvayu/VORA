"""Evidence collector setup task-sync helpers for framework assignments."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import BackgroundTasks, Request
from sqlalchemy import select
from vora_shared.models import (
    DeploymentFramework,
    FrameworkAssignment,
    FrameworkAssignmentMembership,
    WorkflowTask,
)
from vora_shared.models.workflow import ACTIVE_WORKFLOW_TASK_STATUSES
from vora_shared.notifications import NotificationContent, schedule_notification
from vora_shared.roles import ROLE_ORG_FRAMEWORK_SPECIALIST, ROLE_ORG_IT_ADMIN
from vora_shared.security import RequestContext
from vora_shared.workflow import (
    record_workflow_event,
    transition_task_status,
    upsert_workflow_task,
)


@dataclass(frozen=True)
class EvidenceSetupAssignment:
    assignment: FrameworkAssignment
    deployment: DeploymentFramework
    assignment_id: str


@dataclass(frozen=True)
class EvidenceSetupDelivery:
    request: Request
    background_tasks: BackgroundTasks


@dataclass(frozen=True)
class EvidenceSetupWork:
    assignment_context: EvidenceSetupAssignment
    package_version: str
    role: str
    user_id: str
    context: RequestContext
    delivery: EvidenceSetupDelivery


def _find_live_package(deployment: DeploymentFramework | None) -> dict[str, Any] | None:
    if not deployment:
        return None
    return next(
        (
            package
            for package in deployment.packages or []
            if isinstance(package, dict) and package.get("status") == "live"
        ),
        None,
    )


async def _get_active_evidence_operator_ids(session, assignment_id: str) -> dict[str, str]:
    membership_roles = {
        "primary_it_admin": ROLE_ORG_IT_ADMIN,
        "primary_specialist": ROLE_ORG_FRAMEWORK_SPECIALIST,
    }
    members = (
        (
            await session.execute(
                select(FrameworkAssignmentMembership).where(
                    FrameworkAssignmentMembership.assignmentId == assignment_id,
                    FrameworkAssignmentMembership.status == "active",
                    FrameworkAssignmentMembership.membershipType.in_(membership_roles),
                )
            )
        )
        .scalars()
        .all()
    )
    return {membership_roles[member.membershipType]: str(member.userId) for member in members}


async def _get_active_evidence_setup_tasks(session, assignment_id: str) -> list[WorkflowTask]:
    return (
        (
            await session.execute(
                select(WorkflowTask).where(
                    WorkflowTask.assignmentId == assignment_id,
                    WorkflowTask.taskType == "evidence_collector_setup",
                    WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES),
                )
            )
        )
        .scalars()
        .all()
    )


def _cancel_evidence_setup_tasks(tasks: list[WorkflowTask], reason: str) -> None:
    for task in tasks:
        transition_task_status(task, "cancelled", reason=reason)


async def _has_completed_evidence_setup(
    session,
    assignment_id: str,
    deployment_id: str,
    package_version: str,
) -> bool:
    completed_tasks = (
        (
            await session.execute(
                select(WorkflowTask).where(
                    WorkflowTask.assignmentId == assignment_id,
                    WorkflowTask.entityType == "deployment_framework",
                    WorkflowTask.entityId == deployment_id,
                    WorkflowTask.taskType == "evidence_collector_setup",
                    WorkflowTask.status == "completed",
                )
            )
        )
        .scalars()
        .all()
    )
    return any((task.metadataJson or {}).get("packageVersion") == package_version for task in completed_tasks)


def _sync_active_evidence_setup_tasks(
    tasks: list[WorkflowTask],
    member_by_role: dict[str, str],
    package_version: str,
) -> None:
    for task in tasks:
        new_user_id = member_by_role.get(str(task.assignedRole))
        task_version = (task.metadataJson or {}).get("packageVersion")
        if not new_user_id or task_version != package_version:
            transition_task_status(
                task,
                "cancelled",
                reason="Primary role assignment or LIVE package changed",
            )
            continue
        task.assignedUserId = new_user_id


async def _create_evidence_setup_work(session, work: EvidenceSetupWork) -> None:
    assignment = work.assignment_context.assignment
    deployment = work.assignment_context.deployment
    ctx = work.context
    assignment_id = work.assignment_context.assignment_id
    package_version = work.package_version
    role = work.role
    user_id = work.user_id
    await upsert_workflow_task(
        session,
        task_type="evidence_collector_setup",
        title=f"Set Up Evidence Collector — {deployment.frameworkName} ({package_version})",
        description="Configure and verify Evidence Collector collection points for this LIVE framework package.",
        assigned_role=role,
        assigned_user_id=user_id,
        requester_user_id=str(ctx.user.id),
        requester_name=ctx.user.name,
        requester_role=str(ctx.user.role),
        tenant_id=str(assignment.tenantId),
        assignment_id=assignment_id,
        framework_id=str(assignment.frameworkId),
        entity_type="deployment_framework",
        entity_id=str(deployment.id),
        framework_name=deployment.frameworkName,
        framework_version=deployment.frameworkVersion or getattr(assignment, "frameworkVersion", None),
        action_label="Open Evidence Collector Setup",
        action_path=f"/evidence-collector-setup?frameworkId={deployment.id}",
        dedupe_key=f"ec-setup:{assignment_id}:{deployment.id}:{package_version}:{role}",
        metadata={"packageVersion": package_version, "deploymentFrameworkId": str(deployment.id)},
    )
    await record_workflow_event(
        session,
        entity_type="deployment_framework",
        entity_id=str(deployment.id),
        assignment_id=assignment_id,
        framework_id=str(assignment.frameworkId),
        tenant_id=str(assignment.tenantId),
        event_type="evidence_collector.setup_required",
        stage="Evidence Collector Setup",
        title=f"Evidence Collector Setup Required — {deployment.frameworkName}",
        actor_user_id=str(ctx.user.id),
        actor_name=ctx.user.name,
        actor_role=str(ctx.user.role),
        version=package_version,
        description="A new active primary member is responsible for Evidence Collector setup on this LIVE package.",
        dedupe_key=f"evt:ec-setup-required:{assignment_id}:{deployment.id}:{package_version}",
        metadata={"packageVersion": package_version, "deploymentFrameworkId": str(deployment.id)},
    )
    schedule_notification(
        work.delivery.background_tasks,
        work.delivery.request,
        user_id,
        NotificationContent(
            event_type="evidence_collector.setup_required",
            title="Evidence Collector Setup Required",
            message=f"You are assigned to complete Evidence Collector setup for LIVE framework {deployment.frameworkName} ({package_version}).",
            target_path=f"/evidence-collector-setup?frameworkId={deployment.id}",
            entity_id=str(deployment.id),
            dedupe_key=f"notif:ec-setup:{assignment_id}:{deployment.id}:{package_version}:{role}:{user_id}",
        ),
        tenant_id=str(assignment.tenantId),
    )


async def sync_evidence_setup_tasks(
    session,
    assignment_id: str,
    ctx: RequestContext,
    request: Request,
    background_tasks: BackgroundTasks,
) -> None:
    """Keep LIVE-package setup tasks aligned with active IT Admin/Specialist memberships."""
    assignment = await session.get(FrameworkAssignment, assignment_id)
    deployment = await session.scalar(
        select(DeploymentFramework).where(DeploymentFramework.assignedFrameworkId == assignment_id)
    )
    live_package = _find_live_package(deployment)
    member_by_role = await _get_active_evidence_operator_ids(session, assignment_id)
    active_tasks = await _get_active_evidence_setup_tasks(session, assignment_id)
    if not deployment or not live_package or not assignment or assignment.status != "assigned":
        _cancel_evidence_setup_tasks(active_tasks, "Framework is no longer LIVE and assigned")
        return

    package_version = str(live_package.get("packageVersion") or "")
    if not package_version:
        return
    if await _has_completed_evidence_setup(session, assignment_id, str(deployment.id), package_version):
        _cancel_evidence_setup_tasks(active_tasks, "Evidence Collector setup is already complete")
        return
    _sync_active_evidence_setup_tasks(active_tasks, member_by_role, package_version)
    for role, user_id in member_by_role.items():
        if any(
            task.assignedRole == role and (task.metadataJson or {}).get("packageVersion") == package_version
            for task in active_tasks
        ):
            continue
        await _create_evidence_setup_work(
            session,
            EvidenceSetupWork(
                assignment_context=EvidenceSetupAssignment(
                    assignment=assignment,
                    deployment=deployment,
                    assignment_id=assignment_id,
                ),
                package_version=package_version,
                role=role,
                user_id=user_id,
                context=ctx,
                delivery=EvidenceSetupDelivery(
                    request=request,
                    background_tasks=background_tasks,
                ),
            ),
        )
