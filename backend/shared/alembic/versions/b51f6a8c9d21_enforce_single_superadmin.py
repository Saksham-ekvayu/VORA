"""Enforce one superadmin user globally."""

from collections.abc import Sequence

import sqlalchemy as sa
from vora_shared import messages as msg
from vora_shared.roles import ROLE_SUPERADMIN, SUPERADMIN_UNIQUE_INDEX_NAME

from alembic import op

revision: str = "b51f6a8c9d21"
down_revision: str | Sequence[str] | None = "4716b20601da"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    duplicate_count = (
        op.get_bind()
        .execute(
            sa.text('SELECT count(*) FROM "users" WHERE "role" = :role'),
            {"role": ROLE_SUPERADMIN},
        )
        .scalar_one()
    )
    if duplicate_count > 1:
        raise RuntimeError(msg.USER_MESSAGES["SUPERADMIN_DUPLICATES_MIGRATION_BLOCKED"])

    role_filter = sa.column("role") == ROLE_SUPERADMIN
    op.create_index(
        SUPERADMIN_UNIQUE_INDEX_NAME,
        "users",
        ["role"],
        unique=True,
        postgresql_where=role_filter,
        sqlite_where=role_filter,
    )


def downgrade() -> None:
    op.drop_index(SUPERADMIN_UNIQUE_INDEX_NAME, table_name="users")
