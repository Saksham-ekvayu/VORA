"""Framework-scoped Evidence Collector lifecycle events and setup task updates."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared.models import (
    DeploymentFramework,
    DeploymentPackageMerge,
    EndpointDevice,
    WorkflowTask,
)
from vora_shared.models.workflow import ACTIVE_WORKFLOW_TASK_STATUSES
from vora_shared.workflow import complete_workflow_tasks, record_workflow_event, transition_task_status


def _deployment_points(controls: Any) -> list[dict[str, Any]]:
    """Collect deployment points while tolerating historical merge JSON shapes."""
    points: list[dict[str, Any]] = []

    def visit(value: Any) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if key in {"deployment_points", "deploymentPoints"} and isinstance(item, list):
                    points.extend(point for point in item if isinstance(point, dict))
                else:
                    visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    visit(controls)
    return points


_READY_EVENT_TYPES = {
    "evidence_collector.agent_registered",
    "evidence_collector.agent_reporting",
    "evidence_collector.configuration_saved",
}


async def _find_live_deployment_by_merge_id(
    db: AsyncSession, merge_id: str
) -> tuple[DeploymentFramework | None, Any]:
    frameworks: list[DeploymentFramework] = list(
        (await db.execute(select(DeploymentFramework))).scalars().all()
    )
    for candidate in frameworks:
        for package in candidate.packages or []:
            if package.get("status") == "live" and str(package.get("mergeDocument") or "") == merge_id:
                return candidate, package.get("packageVersion")
    return None, None


async def _evaluate_setup_readiness(
    db: AsyncSession, deployment_id: str, merge_id: str
) -> tuple[bool, int, int]:
    merge = await db.get(DeploymentPackageMerge, merge_id)
    points = _deployment_points(merge.controls if merge else None)
    mappings_ready = bool(points) and all(
        str(point.get("source") or "").strip() and str(point.get("path") or "").strip() for point in points
    )
    required_agents = {
        str(point.get("path") or "").strip()
        for point in points
        if str(point.get("source") or "").strip().lower() == "remote_agent"
    }
    reporting_devices: set[str] = set(
        (
            await db.execute(
                select(EndpointDevice.hostname).where(
                    EndpointDevice.deployment_framework_id == deployment_id,
                    EndpointDevice.last_checkin_at.is_not(None),
                )
            )
        )
        .scalars()
        .all()
    )
    ready = mappings_ready and required_agents.issubset(reporting_devices)
    return ready, len(points), len(required_agents)


def _actor_fields(actor: Any) -> tuple[str | None, str | None, str]:
    actor_id = str(actor.id) if actor and getattr(actor, "id", None) else None
    actor_name = getattr(actor, "name", None) if actor else "Evidence Collector"
    actor_role = str(getattr(actor, "role", "system")) if actor else "system"
    return actor_id, actor_name, actor_role


async def record_setup_progress(
    db: AsyncSession,
    *,
    merge_id: str,
    event_type: str,
    title: str,
    stage: str,
    auth: Any = None,
    dedupe_suffix: str | None = None,
) -> None:
    """Record a setup transition against its LIVE package and advance its Inbox task."""
    deployment, package_version = await _find_live_deployment_by_merge_id(db, merge_id)
    if not deployment or not deployment.assignedFrameworkId:
        return

    assignment_id = str(deployment.assignedFrameworkId)
    actor_id, actor_name, actor_role = _actor_fields(getattr(auth, "user", None))
    event_key_suffix = dedupe_suffix or stage.lower().replace(" ", "-")
    tenant_id = str(deployment.tenantId) if deployment.tenantId else None
    framework_id = str(deployment.frameworkId or "")
    await record_workflow_event(
        db,
        entity_type="deployment_framework",
        entity_id=str(deployment.id),
        assignment_id=assignment_id,
        framework_id=framework_id,
        tenant_id=tenant_id,
        event_type=event_type,
        stage="Evidence Collector Setup",
        title=title,
        actor_user_id=actor_id,
        actor_name=actor_name,
        actor_role=actor_role,
        version=str(package_version or ""),
        description=stage,
        dedupe_key=f"evt:ec:{event_type}:{merge_id}:{event_key_suffix}",
        metadata={"mergeId": merge_id, "packageVersion": package_version},
    )

    requirements_ready, point_count, required_agent_count = await _evaluate_setup_readiness(
        db, str(deployment.id), merge_id
    )
    if requirements_ready and event_type in _READY_EVENT_TYPES:
        await complete_workflow_tasks(
            db,
            assignment_id=assignment_id,
            entity_type="deployment_framework",
            entity_id=str(deployment.id),
            task_type="evidence_collector_setup",
            completed_by_user_id=actor_id,
        )
        await record_workflow_event(
            db,
            entity_type="deployment_framework",
            entity_id=str(deployment.id),
            assignment_id=assignment_id,
            framework_id=framework_id,
            tenant_id=tenant_id,
            event_type="evidence_collector.setup_ready",
            stage="Evidence Collector Ready",
            title=f"Evidence Collector Setup Ready — {deployment.frameworkName}",
            actor_user_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            version=str(package_version or ""),
            description=(
                f"All {point_count} deployment points are configured and all {required_agent_count} "
                "required remote agents have reported."
            ),
            dedupe_key=f"evt:ec-setup-ready:{merge_id}",
            metadata={
                "mergeId": merge_id,
                "packageVersion": package_version,
                "deploymentPointCount": point_count,
                "requiredAgentCount": required_agent_count,
            },
        )
        return

    active_tasks: list[WorkflowTask] = list(
        (
            await db.execute(
                select(WorkflowTask).where(
                    WorkflowTask.assignmentId == assignment_id,
                    WorkflowTask.entityType == "deployment_framework",
                    WorkflowTask.entityId == str(deployment.id),
                    WorkflowTask.taskType == "evidence_collector_setup",
                    WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES),
                )
            )
        )
        .scalars()
        .all()
    )
    for task in active_tasks:
        if task.status == "pending":
            transition_task_status(task, "in_progress", actor_user_id=actor_id)
