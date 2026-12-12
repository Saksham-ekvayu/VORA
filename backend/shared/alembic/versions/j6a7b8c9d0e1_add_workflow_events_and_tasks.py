"""add workflow_events and workflow_tasks tables

Revision ID: j6a7b8c9d0e1
Revises: i5a6b7c8d9f0
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "j6a7b8c9d0e1"
down_revision: str | Sequence[str] | None = "i5a6b7c8d9f0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "workflow_events",
        sa.Column("id", sa.String(length=24), nullable=False),
        sa.Column("tenantId", sa.String(length=24), nullable=True),
        sa.Column("organizationId", sa.String(length=24), nullable=True),
        sa.Column("assignmentId", sa.String(length=24), nullable=True),
        sa.Column("frameworkId", sa.String(length=24), nullable=True),
        sa.Column("entityType", sa.String(length=64), nullable=False),
        sa.Column("entityId", sa.String(length=24), nullable=False),
        sa.Column("eventType", sa.String(length=100), nullable=False),
        sa.Column("stage", sa.String(length=64), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("actorUserId", sa.String(length=24), nullable=True),
        sa.Column("actorName", sa.String(length=150), nullable=True),
        sa.Column("actorRole", sa.String(length=40), nullable=True),
        sa.Column("previousState", sa.String(length=64), nullable=True),
        sa.Column("newState", sa.String(length=64), nullable=True),
        sa.Column("version", sa.String(length=64), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("dedupeKey", sa.String(length=160), nullable=True),
        sa.Column("metadataJson", sa.JSON(), nullable=True),
        sa.Column("createdAt", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workflow_events_tenant_created", "workflow_events", ["tenantId", "createdAt"])
    op.create_index("ix_workflow_events_assignment_created", "workflow_events", ["assignmentId", "createdAt"])
    op.create_index("ix_workflow_events_framework_created", "workflow_events", ["frameworkId", "createdAt"])
    op.create_index("ix_workflow_events_entity", "workflow_events", ["entityType", "entityId", "createdAt"])
    op.create_index(
        "ux_workflow_events_dedupe",
        "workflow_events",
        ["dedupeKey"],
        unique=True,
        postgresql_where=sa.text('"dedupeKey" IS NOT NULL'),
    )

    op.create_table(
        "workflow_tasks",
        sa.Column("id", sa.String(length=24), nullable=False),
        sa.Column("tenantId", sa.String(length=24), nullable=True),
        sa.Column("organizationId", sa.String(length=24), nullable=True),
        sa.Column("assignmentId", sa.String(length=24), nullable=True),
        sa.Column("frameworkId", sa.String(length=24), nullable=True),
        sa.Column("scope", sa.String(length=24), nullable=False),
        sa.Column("itemType", sa.String(length=24), nullable=False),
        sa.Column("taskType", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("assignedUserId", sa.String(length=24), nullable=True),
        sa.Column("assignedRole", sa.String(length=40), nullable=False),
        sa.Column("requesterUserId", sa.String(length=24), nullable=True),
        sa.Column("requesterName", sa.String(length=150), nullable=True),
        sa.Column("requesterRole", sa.String(length=40), nullable=True),
        sa.Column("entityType", sa.String(length=64), nullable=False),
        sa.Column("entityId", sa.String(length=24), nullable=False),
        sa.Column("frameworkName", sa.String(length=200), nullable=True),
        sa.Column("frameworkVersion", sa.String(length=64), nullable=True),
        sa.Column("organizationName", sa.String(length=200), nullable=True),
        sa.Column("actionLabel", sa.String(length=80), nullable=True),
        sa.Column("actionPath", sa.String(length=500), nullable=True),
        sa.Column("dedupeKey", sa.String(length=160), nullable=True),
        sa.Column("metadataJson", sa.JSON(), nullable=True),
        sa.Column("dueAt", sa.DateTime(timezone=True), nullable=True),
        sa.Column("startedAt", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completedAt", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completedByUserId", sa.String(length=24), nullable=True),
        sa.Column("cancelledAt", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelledReason", sa.Text(), nullable=True),
        sa.Column("createdAt", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updatedAt", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_workflow_tasks_recipient_status",
        "workflow_tasks",
        ["assignedUserId", "assignedRole", "status", "createdAt"],
    )
    op.create_index(
        "ix_workflow_tasks_tenant_role_status",
        "workflow_tasks",
        ["tenantId", "assignedRole", "status", "createdAt"],
    )
    op.create_index("ix_workflow_tasks_assignment_status", "workflow_tasks", ["assignmentId", "status"])
    op.create_index("ix_workflow_tasks_entity_status", "workflow_tasks", ["entityType", "entityId", "status"])
    op.create_index(
        "ux_workflow_tasks_active_dedupe",
        "workflow_tasks",
        ["dedupeKey"],
        unique=True,
        postgresql_where=sa.text("\"dedupeKey\" IS NOT NULL AND status IN ('pending', 'in_progress')"),
    )


def downgrade() -> None:
    op.drop_index("ux_workflow_tasks_active_dedupe", table_name="workflow_tasks")
    op.drop_index("ix_workflow_tasks_entity_status", table_name="workflow_tasks")
    op.drop_index("ix_workflow_tasks_assignment_status", table_name="workflow_tasks")
    op.drop_index("ix_workflow_tasks_tenant_role_status", table_name="workflow_tasks")
    op.drop_index("ix_workflow_tasks_recipient_status", table_name="workflow_tasks")
    op.drop_table("workflow_tasks")

    op.drop_index("ux_workflow_events_dedupe", table_name="workflow_events")
    op.drop_index("ix_workflow_events_entity", table_name="workflow_events")
    op.drop_index("ix_workflow_events_framework_created", table_name="workflow_events")
    op.drop_index("ix_workflow_events_assignment_created", table_name="workflow_events")
    op.drop_index("ix_workflow_events_tenant_created", table_name="workflow_events")
    op.drop_table("workflow_events")
