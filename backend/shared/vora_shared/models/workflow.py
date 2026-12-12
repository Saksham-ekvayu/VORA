"""`workflow_events` and `workflow_tasks` tables for durable Inbox & Framework Tracking."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column
from vora_shared.database import Base
from vora_shared.ids import new_id


def _utcnow() -> datetime:
    return datetime.now(UTC)


WORKFLOW_TASK_STATUS_PENDING = "pending"
WORKFLOW_TASK_STATUS_IN_PROGRESS = "in_progress"
WORKFLOW_TASK_STATUS_COMPLETED = "completed"
WORKFLOW_TASK_STATUS_CANCELLED = "cancelled"

ACTIVE_WORKFLOW_TASK_STATUSES = (
    WORKFLOW_TASK_STATUS_PENDING,
    WORKFLOW_TASK_STATUS_IN_PROGRESS,
)


class WorkflowEvent(Base):
    """Append-only audit trail of authoritative workflow transitions."""

    __tablename__ = "workflow_events"
    __table_args__ = (
        Index("ix_workflow_events_tenant_created", "tenantId", "createdAt"),
        Index("ix_workflow_events_assignment_created", "assignmentId", "createdAt"),
        Index("ix_workflow_events_framework_created", "frameworkId", "createdAt"),
        Index("ix_workflow_events_entity", "entityType", "entityId", "createdAt"),
        Index(
            "ux_workflow_events_dedupe",
            "dedupeKey",
            unique=True,
            postgresql_where=text('"dedupeKey" IS NOT NULL'),
            sqlite_where=text('"dedupeKey" IS NOT NULL'),
        ),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    tenantId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    organizationId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    assignmentId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    frameworkId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    entityType: Mapped[str] = mapped_column(String(64), nullable=False)
    entityId: Mapped[str] = mapped_column(String(24), nullable=False)
    eventType: Mapped[str] = mapped_column(String(100), nullable=False)
    stage: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    actorUserId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    actorName: Mapped[str | None] = mapped_column(String(150), nullable=True)
    actorRole: Mapped[str | None] = mapped_column(String(40), nullable=True)
    previousState: Mapped[str | None] = mapped_column(String(64), nullable=True)
    newState: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    dedupeKey: Mapped[str | None] = mapped_column(String(160), nullable=True)
    metadataJson: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class WorkflowTask(Base):
    """Stateful actionable tasks and requests for the role-aware Inbox."""

    __tablename__ = "workflow_tasks"
    __table_args__ = (
        Index(
            "ix_workflow_tasks_recipient_status",
            "assignedUserId",
            "assignedRole",
            "status",
            "createdAt",
        ),
        Index(
            "ix_workflow_tasks_tenant_role_status",
            "tenantId",
            "assignedRole",
            "status",
            "createdAt",
        ),
        Index("ix_workflow_tasks_assignment_status", "assignmentId", "status"),
        Index("ix_workflow_tasks_entity_status", "entityType", "entityId", "status"),
        Index(
            "ux_workflow_tasks_active_dedupe",
            "dedupeKey",
            unique=True,
            postgresql_where=text("\"dedupeKey\" IS NOT NULL AND status IN ('pending', 'in_progress')"),
            sqlite_where=text("\"dedupeKey\" IS NOT NULL AND status IN ('pending', 'in_progress')"),
        ),
    )

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    tenantId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    organizationId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    assignmentId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    frameworkId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    scope: Mapped[str] = mapped_column(String(24), nullable=False, default="assignment")
    itemType: Mapped[str] = mapped_column(String(24), nullable=False, default="task")
    taskType: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default=WORKFLOW_TASK_STATUS_PENDING)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    assignedUserId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    assignedRole: Mapped[str] = mapped_column(String(40), nullable=False)
    requesterUserId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    requesterName: Mapped[str | None] = mapped_column(String(150), nullable=True)
    requesterRole: Mapped[str | None] = mapped_column(String(40), nullable=True)
    entityType: Mapped[str] = mapped_column(String(64), nullable=False)
    entityId: Mapped[str] = mapped_column(String(24), nullable=False)
    frameworkName: Mapped[str | None] = mapped_column(String(200), nullable=True)
    frameworkVersion: Mapped[str | None] = mapped_column(String(64), nullable=True)
    organizationName: Mapped[str | None] = mapped_column(String(200), nullable=True)
    actionLabel: Mapped[str | None] = mapped_column(String(80), nullable=True)
    actionPath: Mapped[str | None] = mapped_column(String(500), nullable=True)
    dedupeKey: Mapped[str | None] = mapped_column(String(160), nullable=True)
    metadataJson: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    dueAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    startedAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completedAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completedByUserId: Mapped[str | None] = mapped_column(String(24), nullable=True)
    cancelledAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelledReason: Mapped[str | None] = mapped_column(Text, nullable=True)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
