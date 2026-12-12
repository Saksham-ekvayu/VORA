"""add_primary_it_admin_membership

Revision ID: l8c9d0e1f2a3
Revises: k7b8c9d0e1f2
Create Date: 2026-12-04 15:15:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "l8c9d0e1f2a3"
down_revision: str | Sequence[str] | None = "k7b8c9d0e1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Allow primary_it_admin in framework assignment membership constraints and unique index."""
    op.drop_index("uq_fam_one_active_primary_per_role", table_name="framework_assignment_memberships")
    op.drop_constraint("ck_fam_membership_type", "framework_assignment_memberships", type_="check")
    op.create_check_constraint(
        "ck_fam_membership_type",
        "framework_assignment_memberships",
        "\"membershipType\" IN ('primary_auditor', 'primary_expert', 'primary_it_admin', 'delegate')",
    )
    op.create_index(
        "uq_fam_one_active_primary_per_role",
        "framework_assignment_memberships",
        ["assignmentId", "membershipType"],
        unique=True,
        postgresql_where=sa.text(
            "status = 'active' AND \"membershipType\" IN ('primary_auditor', 'primary_expert', 'primary_it_admin')"
        ),
    )

    op.drop_constraint("ck_famh_membership_type", "framework_assignment_membership_history", type_="check")
    op.create_check_constraint(
        "ck_famh_membership_type",
        "framework_assignment_membership_history",
        "\"membershipType\" IN ('primary_auditor', 'primary_expert', 'primary_it_admin', 'delegate')",
    )


def downgrade() -> None:
    """Revert primary_it_admin membership constraints and unique index."""
    op.drop_index("uq_fam_one_active_primary_per_role", table_name="framework_assignment_memberships")
    op.drop_constraint("ck_fam_membership_type", "framework_assignment_memberships", type_="check")
    op.create_check_constraint(
        "ck_fam_membership_type",
        "framework_assignment_memberships",
        "\"membershipType\" IN ('primary_auditor', 'primary_expert', 'delegate')",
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

    op.drop_constraint("ck_famh_membership_type", "framework_assignment_membership_history", type_="check")
    op.create_check_constraint(
        "ck_famh_membership_type",
        "framework_assignment_membership_history",
        "\"membershipType\" IN ('primary_auditor', 'primary_expert', 'delegate')",
    )
