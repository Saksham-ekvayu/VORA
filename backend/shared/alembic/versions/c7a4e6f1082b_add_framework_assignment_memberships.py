"""add framework assignment memberships and audit history

Revision ID: c7a4e6f1082b
Revises: 92c4a8d1e7b3
Create Date: 2026-11-23
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from secrets import token_hex

import sqlalchemy as sa

from alembic import op

revision: str = "c7a4e6f1082b"
down_revision: str | Sequence[str] | None = "92c4a8d1e7b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "framework_assignment_memberships",
        sa.Column("id", sa.String(24), primary_key=True),
        sa.Column("assignmentId", sa.String(24), nullable=False),
        sa.Column("tenantId", sa.String(), nullable=False),
        sa.Column("userId", sa.String(24), nullable=False),
        sa.Column("membershipType", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("effectiveFrom", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effectiveUntil", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("createdBy", sa.String(24), nullable=True),
        sa.Column("createdAt", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updatedAt", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "\"membershipType\" IN ('primary_auditor', 'primary_expert', 'delegate')",
            name="ck_fam_membership_type",
        ),
        sa.CheckConstraint("status IN ('active', 'replaced', 'revoked', 'expired')", name="ck_fam_status"),
        sa.CheckConstraint(
            '"effectiveUntil" IS NULL OR "effectiveUntil" > "effectiveFrom"',
            name="ck_fam_effective_period",
        ),
    )
    op.create_index(
        "ix_framework_assignment_memberships_assignmentId",
        "framework_assignment_memberships",
        ["assignmentId"],
    )
    op.create_index(
        "ix_fam_tenant_user_status", "framework_assignment_memberships", ["tenantId", "userId", "status"]
    )
    op.create_index(
        "uq_fam_one_active_primary_per_role",
        "framework_assignment_memberships",
        ["assignmentId", "membershipType"],
        unique=True,
        postgresql_where=sa.text(
            "status = 'active' AND \"membershipType\" IN ('primary_auditor', 'primary_expert')"
        ),
    )

    op.create_table(
        "framework_assignment_membership_history",
        sa.Column("id", sa.String(24), primary_key=True),
        sa.Column("assignmentId", sa.String(24), nullable=False),
        sa.Column("tenantId", sa.String(), nullable=False),
        sa.Column("membershipType", sa.String(32), nullable=False),
        sa.Column("action", sa.String(24), nullable=False),
        sa.Column("previousUserId", sa.String(24), nullable=True),
        sa.Column("newUserId", sa.String(24), nullable=True),
        sa.Column("actorId", sa.String(24), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("createdAt", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "\"membershipType\" IN ('primary_auditor', 'primary_expert', 'delegate')",
            name="ck_famh_membership_type",
        ),
    )
    op.create_index(
        "ix_framework_assignment_membership_history_assignmentId",
        "framework_assignment_membership_history",
        ["assignmentId"],
    )
    op.create_index(
        "ix_famh_assignment_created", "framework_assignment_membership_history", ["assignmentId", "createdAt"]
    )
    op.create_index(
        "ix_famh_tenant_actor", "framework_assignment_membership_history", ["tenantId", "actorId"]
    )

    _backfill_auditors()


def _backfill_auditor_history_events(connection, assignment, auditor_events: list[dict]) -> None:
    for event in auditor_events:
        details = event.get("details") or {}
        connection.execute(
            sa.text(
                "INSERT INTO framework_assignment_membership_history "
                '("id", "assignmentId", "tenantId", "membershipType", "action", '
                '"previousUserId", "newUserId", "actorId", "reason", "createdAt") '
                "VALUES (:id, :assignment_id, :tenant_id, 'primary_auditor', :action, "
                ":previous_user_id, :new_user_id, :actor_id, :reason, :created_at)"
            ),
            {
                "id": token_hex(12),
                "assignment_id": assignment["id"],
                "tenant_id": assignment["tenantId"],
                "action": event["action"],
                "previous_user_id": details.get("previousAuditorId"),
                "new_user_id": details.get("newAuditorId"),
                "actor_id": event.get("by"),
                "reason": details.get("reason"),
                "created_at": _parse_datetime(event.get("date")) or assignment["createdAt"],
            },
        )


def _backfill_active_auditor_membership(connection, assignment, auditor_events: list[dict]) -> None:
    auditor_id = str(assignment["assignedAuditorId"])
    effective_from = assignment["createdAt"]
    for event in auditor_events:
        details = event.get("details") or {}
        if str(details.get("newAuditorId") or "") == auditor_id:
            effective_from = _parse_datetime(event.get("date")) or effective_from
    connection.execute(
        sa.text(
            "INSERT INTO framework_assignment_memberships "
            '("id", "assignmentId", "tenantId", "userId", "membershipType", "status", '
            '"effectiveFrom", "effectiveUntil", "reason", "createdBy", "createdAt", "updatedAt") '
            "VALUES (:id, :assignment_id, :tenant_id, :user_id, 'primary_auditor', 'active', "
            ":effective_from, NULL, NULL, NULL, :created_at, :created_at)"
        ),
        {
            "id": token_hex(12),
            "assignment_id": assignment["id"],
            "tenant_id": assignment["tenantId"],
            "user_id": auditor_id,
            "effective_from": effective_from or datetime.now(UTC),
            "created_at": assignment["createdAt"] or datetime.now(UTC),
        },
    )


def _backfill_auditors() -> None:
    connection = op.get_bind()
    rows = connection.execute(
        sa.text(
            'SELECT "id", "tenantId", "assignedAuditorId", "assignmentHistory", "createdAt", "status" '
            'FROM framework_assignments WHERE "assignedAuditorId" IS NOT NULL'
        )
    ).mappings()
    for assignment in rows:
        history = assignment["assignmentHistory"] or []
        auditor_events = [
            item
            for item in history
            if isinstance(item, dict)
            and item.get("action") in ("auditor_assigned", "auditor_reassigned", "auditor_unassigned")
        ]
        _backfill_auditor_history_events(connection, assignment, auditor_events)
        if assignment["status"] == "assigned":
            _backfill_active_auditor_membership(connection, assignment, auditor_events)


def _parse_datetime(value):
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def downgrade() -> None:
    op.drop_index("ix_famh_tenant_actor", table_name="framework_assignment_membership_history")
    op.drop_index("ix_famh_assignment_created", table_name="framework_assignment_membership_history")
    op.drop_index(
        "ix_framework_assignment_membership_history_assignmentId",
        table_name="framework_assignment_membership_history",
    )
    op.drop_table("framework_assignment_membership_history")
    op.drop_index("uq_fam_one_active_primary_per_role", table_name="framework_assignment_memberships")
    op.drop_index("ix_fam_tenant_user_status", table_name="framework_assignment_memberships")
    op.drop_index(
        "ix_framework_assignment_memberships_assignmentId", table_name="framework_assignment_memberships"
    )
    op.drop_table("framework_assignment_memberships")
