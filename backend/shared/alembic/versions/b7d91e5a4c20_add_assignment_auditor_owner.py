"""add assignment auditor owner

Revision ID: b7d91e5a4c20
Revises: a19af4c24976
Create Date: 2026-11-05 12:40:23

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b7d91e5a4c20"
down_revision: str | Sequence[str] | None = "a19af4c24976"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "framework_assignments",
        sa.Column("assignedAuditorId", sa.String(length=24), nullable=True),
    )
    op.create_index(
        "ix_fa_tenant_assigned_auditor",
        "framework_assignments",
        ["tenantId", "assignedAuditorId"],
    )


def downgrade() -> None:
    op.drop_index("ix_fa_tenant_assigned_auditor", table_name="framework_assignments")
    op.drop_column("framework_assignments", "assignedAuditorId")
