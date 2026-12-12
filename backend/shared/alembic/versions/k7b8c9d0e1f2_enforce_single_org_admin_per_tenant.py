"""enforce_single_org_admin_per_tenant

Revision ID: k7b8c9d0e1f2
Revises: cd94337d8097
Create Date: 2026-12-04 13:45:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from vora_shared import messages as msg
from vora_shared.roles import ORG_ADMIN_UNIQUE_INDEX_NAME, ROLE_ORG_ADMIN

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "k7b8c9d0e1f2"
down_revision: str | Sequence[str] | None = "cd94337d8097"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def detect_duplicate_org_admins(bind) -> list[str]:
    """Return formatted conflict summaries for tenants with more than one non-deleted Org Admin."""
    dup_rows = bind.execute(
        sa.text(
            'SELECT "tenantId", COUNT(*) AS cnt '
            "FROM users "
            'WHERE role = :role AND "tenantId" IS NOT NULL AND "isDeleted" = :is_deleted '
            'GROUP BY "tenantId" '
            "HAVING COUNT(*) > 1"
        ),
        {"role": ROLE_ORG_ADMIN, "is_deleted": False},
    ).fetchall()

    details: list[str] = []
    for tenant_id, count in dup_rows:
        accounts = bind.execute(
            sa.text(
                'SELECT id, email, "isActive" '
                "FROM users "
                'WHERE role = :role AND "tenantId" = :tenant_id AND "isDeleted" = :is_deleted '
                'ORDER BY "createdAt" ASC'
            ),
            {"role": ROLE_ORG_ADMIN, "tenant_id": tenant_id, "is_deleted": False},
        ).fetchall()
        acct_str = ", ".join(f"{row[0]} ({row[1]}, active={bool(row[2])})" for row in accounts)
        details.append(f"tenantId={tenant_id} count={count} [{acct_str}]")
    return details


def upgrade() -> None:
    """Enforce at most one non-deleted Org Admin per tenant after verifying no duplicates exist."""
    bind = op.get_bind()
    duplicates = detect_duplicate_org_admins(bind)
    if duplicates:
        summary = "; ".join(duplicates)
        raise RuntimeError(
            f"{msg.USER_MESSAGES['ORG_ADMIN_DUPLICATES_MIGRATION_BLOCKED']} "
            f"Reassign or remove duplicate Org Admin accounts before retrying: {summary}"
        )

    users_table = sa.table(
        "users",
        sa.column("role"),
        sa.column("tenantId"),
        sa.column("isDeleted"),
    )
    op.create_index(
        ORG_ADMIN_UNIQUE_INDEX_NAME,
        "users",
        ["tenantId"],
        unique=True,
        postgresql_where=sa.and_(
            users_table.c.role == sa.literal(ROLE_ORG_ADMIN),
            users_table.c.tenantId.is_not(None),
            users_table.c.isDeleted.is_(False),
        ),
        sqlite_where=sa.and_(
            users_table.c.role == sa.literal(ROLE_ORG_ADMIN),
            users_table.c.tenantId.is_not(None),
            users_table.c.isDeleted == 0,
        ),
    )


def downgrade() -> None:
    """Drop the per-tenant Org Admin partial unique index."""
    op.drop_index(ORG_ADMIN_UNIQUE_INDEX_NAME, table_name="users")
