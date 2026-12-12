"""Service helpers for durable, idempotent WorkflowEvent & WorkflowTask persistence."""

from __future__ import annotations

from datetime import datetime
from typing import Any, TypedDict, Unpack

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared.data_format import utcnow as _utcnow
from vora_shared.models.workflow import (
    ACTIVE_WORKFLOW_TASK_STATUSES,
    WORKFLOW_TASK_STATUS_CANCELLED,
    WORKFLOW_TASK_STATUS_COMPLETED,
    WORKFLOW_TASK_STATUS_IN_PROGRESS,
    WORKFLOW_TASK_STATUS_PENDING,
    WorkflowEvent,
    WorkflowTask,
)

ALLOWED_TASK_TRANSITIONS: dict[str, set[str]] = {
    WORKFLOW_TASK_STATUS_PENDING: {
        WORKFLOW_TASK_STATUS_IN_PROGRESS,
        WORKFLOW_TASK_STATUS_COMPLETED,
        WORKFLOW_TASK_STATUS_CANCELLED,
    },
    WORKFLOW_TASK_STATUS_IN_PROGRESS: {
        WORKFLOW_TASK_STATUS_COMPLETED,
        WORKFLOW_TASK_STATUS_CANCELLED,
    },
    WORKFLOW_TASK_STATUS_COMPLETED: set(),
    WORKFLOW_TASK_STATUS_CANCELLED: set(),
}


class WorkflowEventOptions(TypedDict, total=False):
    tenant_id: str | None
    organization_id: str | None
    assignment_id: str | None
    framework_id: str | None
    stage: str | None
    description: str | None
    actor_user_id: str | None
    actor_name: str | None
    actor_role: str | None
    previous_state: str | None
    new_state: str | None
    version: str | None
    remarks: str | None
    dedupe_key: str | None
    metadata: dict[str, Any] | None


class WorkflowTaskOptions(TypedDict, total=False):
    assigned_role: str
    entity_type: str
    entity_id: str
    dedupe_key: str
    scope: str
    item_type: str
    priority: str
    tenant_id: str | None
    organization_id: str | None
    assignment_id: str | None
    framework_id: str | None
    assigned_user_id: str | None
    requester_user_id: str | None
    requester_name: str | None
    requester_role: str | None
    description: str | None
    framework_name: str | None
    framework_version: str | None
    organization_name: str | None
    action_label: str | None
    action_path: str | None
    due_at: datetime | None
    metadata: dict[str, Any] | None


class WorkflowTaskFilterOptions(TypedDict, total=False):
    dedupe_key: str | None
    assignment_id: str | None
    entity_type: str | None
    entity_id: str | None
    task_type: str | None
    completed_by_user_id: str | None
    reason: str


async def record_workflow_event(
    session: AsyncSession,
    *,
    entity_type: str,
    entity_id: str,
    event_type: str,
    title: str,
    **kwargs: Unpack[WorkflowEventOptions],
) -> WorkflowEvent:
    """Append an immutable workflow event; returns existing event if dedupe_key already exists."""
    dedupe_key = kwargs.get("dedupe_key")
    if dedupe_key:
        existing = await session.scalar(select(WorkflowEvent).where(WorkflowEvent.dedupeKey == dedupe_key))
        if existing is not None:
            return existing

    event = WorkflowEvent(
        tenantId=kwargs.get("tenant_id"),
        organizationId=kwargs.get("organization_id"),
        assignmentId=kwargs.get("assignment_id"),
        frameworkId=kwargs.get("framework_id"),
        entityType=entity_type,
        entityId=entity_id,
        eventType=event_type,
        stage=kwargs.get("stage"),
        title=title[:200],
        description=kwargs.get("description"),
        actorUserId=kwargs.get("actor_user_id"),
        actorName=kwargs.get("actor_name"),
        actorRole=kwargs.get("actor_role"),
        previousState=kwargs.get("previous_state"),
        newState=kwargs.get("new_state"),
        version=kwargs.get("version"),
        remarks=kwargs.get("remarks"),
        dedupeKey=dedupe_key,
        metadataJson=kwargs.get("metadata"),
        createdAt=_utcnow(),
    )
    try:
        async with session.begin_nested():
            session.add(event)
            await session.flush()
    except IntegrityError:
        if dedupe_key:
            existing = await session.scalar(
                select(WorkflowEvent).where(WorkflowEvent.dedupeKey == dedupe_key)
            )
            if existing is not None:
                return existing
        raise
    return event


async def upsert_workflow_task(
    session: AsyncSession,
    *,
    task_type: str,
    title: str,
    **kwargs: Unpack[WorkflowTaskOptions],
) -> WorkflowTask:
    """Create or update an active WorkflowTask idempotently by dedupe_key."""
    assigned_role = kwargs["assigned_role"]
    entity_type = kwargs["entity_type"]
    entity_id = kwargs["entity_id"]
    dedupe_key = kwargs["dedupe_key"]
    scope = kwargs.get("scope", "assignment")
    item_type = kwargs.get("item_type", "task")
    priority = kwargs.get("priority", "medium")

    existing = await session.scalar(
        select(WorkflowTask).where(
            WorkflowTask.dedupeKey == dedupe_key,
            WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES),
        )
    )
    now = _utcnow()
    if existing is not None:
        existing.title = title[:200]
        existing.description = kwargs.get("description")
        existing.priority = priority
        existing.assignedUserId = kwargs.get("assigned_user_id")
        existing.assignedRole = assigned_role
        existing.actionLabel = kwargs.get("action_label")
        existing.actionPath = kwargs.get("action_path")
        existing.frameworkName = kwargs.get("framework_name")
        existing.frameworkVersion = kwargs.get("framework_version")
        existing.organizationName = kwargs.get("organization_name")
        existing.dueAt = kwargs.get("due_at")
        existing.metadataJson = kwargs.get("metadata")
        existing.updatedAt = now
        await session.flush()
        return existing

    task = WorkflowTask(
        tenantId=kwargs.get("tenant_id"),
        organizationId=kwargs.get("organization_id"),
        assignmentId=kwargs.get("assignment_id"),
        frameworkId=kwargs.get("framework_id"),
        scope=scope,
        itemType=item_type,
        taskType=task_type,
        title=title[:200],
        description=kwargs.get("description"),
        status=WORKFLOW_TASK_STATUS_PENDING,
        priority=priority,
        assignedUserId=kwargs.get("assigned_user_id"),
        assignedRole=assigned_role,
        requesterUserId=kwargs.get("requester_user_id"),
        requesterName=kwargs.get("requester_name"),
        requesterRole=kwargs.get("requester_role"),
        entityType=entity_type,
        entityId=entity_id,
        frameworkName=kwargs.get("framework_name"),
        frameworkVersion=kwargs.get("framework_version"),
        organizationName=kwargs.get("organization_name"),
        actionLabel=kwargs.get("action_label"),
        actionPath=kwargs.get("action_path"),
        dedupeKey=dedupe_key,
        metadataJson=kwargs.get("metadata"),
        dueAt=kwargs.get("due_at"),
        createdAt=now,
        updatedAt=now,
    )
    try:
        async with session.begin_nested():
            session.add(task)
            await session.flush()
    except IntegrityError:
        existing = await session.scalar(
            select(WorkflowTask).where(
                WorkflowTask.dedupeKey == dedupe_key,
                WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES),
            )
        )
        if existing is not None:
            return existing
        raise
    return task


def transition_task_status(
    task: WorkflowTask,
    target_status: str,
    *,
    actor_user_id: str | None = None,
    reason: str | None = None,
) -> WorkflowTask:
    """Validate and apply a status transition on a WorkflowTask."""
    allowed = ALLOWED_TASK_TRANSITIONS.get(task.status, set())
    if target_status not in allowed:
        raise ValueError(f"Invalid workflow task transition from '{task.status}' to '{target_status}'.")

    now = _utcnow()
    task.status = target_status
    task.updatedAt = now
    if target_status == WORKFLOW_TASK_STATUS_IN_PROGRESS:
        if task.startedAt is None:
            task.startedAt = now
    elif target_status == WORKFLOW_TASK_STATUS_COMPLETED:
        task.completedAt = now
        task.completedByUserId = actor_user_id
    elif target_status == WORKFLOW_TASK_STATUS_CANCELLED:
        task.cancelledAt = now
        task.cancelledReason = reason
    return task


async def complete_workflow_tasks(
    session: AsyncSession,
    **filters: Unpack[WorkflowTaskFilterOptions],
) -> int:
    """Mark matching active WorkflowTasks as completed."""
    stmt = select(WorkflowTask).where(WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES))
    if dedupe_key := filters.get("dedupe_key"):
        stmt = stmt.where(WorkflowTask.dedupeKey == dedupe_key)
    if assignment_id := filters.get("assignment_id"):
        stmt = stmt.where(WorkflowTask.assignmentId == assignment_id)
    if entity_type := filters.get("entity_type"):
        stmt = stmt.where(WorkflowTask.entityType == entity_type)
    if entity_id := filters.get("entity_id"):
        stmt = stmt.where(WorkflowTask.entityId == entity_id)
    if task_type := filters.get("task_type"):
        stmt = stmt.where(WorkflowTask.taskType == task_type)

    tasks = (await session.execute(stmt)).scalars().all()
    for task in tasks:
        transition_task_status(
            task,
            WORKFLOW_TASK_STATUS_COMPLETED,
            actor_user_id=filters.get("completed_by_user_id"),
        )
    if tasks:
        await session.flush()
    return len(tasks)


async def cancel_workflow_tasks(
    session: AsyncSession,
    **filters: Unpack[WorkflowTaskFilterOptions],
) -> int:
    """Cancel matching active WorkflowTasks."""
    stmt = select(WorkflowTask).where(WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES))
    if assignment_id := filters.get("assignment_id"):
        stmt = stmt.where(WorkflowTask.assignmentId == assignment_id)
    if entity_type := filters.get("entity_type"):
        stmt = stmt.where(WorkflowTask.entityType == entity_type)
    if entity_id := filters.get("entity_id"):
        stmt = stmt.where(WorkflowTask.entityId == entity_id)
    if task_type := filters.get("task_type"):
        stmt = stmt.where(WorkflowTask.taskType == task_type)

    tasks = (await session.execute(stmt)).scalars().all()
    reason = filters.get("reason", "Cancelled by workflow transition")
    for task in tasks:
        transition_task_status(
            task,
            WORKFLOW_TASK_STATUS_CANCELLED,
            reason=reason,
        )
    if tasks:
        await session.flush()
    return len(tasks)


async def reassign_workflow_tasks(
    session: AsyncSession,
    *,
    assignment_id: str,
    assigned_role: str,
    new_user_id: str,
) -> int:
    """Transfer open tasks for a role on an assignment to the new primary user."""
    stmt = select(WorkflowTask).where(
        WorkflowTask.assignmentId == assignment_id,
        WorkflowTask.assignedRole == assigned_role,
        WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES),
    )
    tasks = (await session.execute(stmt)).scalars().all()
    now = _utcnow()
    for task in tasks:
        task.assignedUserId = new_user_id
        task.updatedAt = now
    if tasks:
        await session.flush()
    return len(tasks)
