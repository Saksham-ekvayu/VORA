"""assignment history and processed_files framework id

- framework_assignments: replace the `assignment` / `revocation` JSONB columns with
  an `assignmentHistory` JSONB list (existing values are converted, not dropped)
- processed_files: add `deployment_framework_id`; a file path is unique per framework
- deployment_compliance_analysis.deployment_document_id: VARCHAR(24) -> TEXT

Revision ID: 24f6a1e4468c
Revises: caac050d989e
Create Date: 2026-09-24 12:47:06.630577

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "24f6a1e4468c"
down_revision: str | Sequence[str] | None = "caac050d989e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column(
        "deployment_compliance_analysis",
        "deployment_document_id",
        existing_type=sa.VARCHAR(length=24),
        type_=sa.Text(),
        existing_nullable=False,
    )

    # The other branch (494d65d4aec5 / 0c79a4850cfd, merged in 14cda5d19208) makes
    # the same framework_assignments change; guard each step so either order works.
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("framework_assignments")}
    if "assignmentHistory" not in columns:
        op.add_column(
            "framework_assignments",
            sa.Column(
                "assignmentHistory",
                postgresql.JSONB(astext_type=sa.Text()),
                server_default="[]",
                nullable=False,
            ),
        )
    if {"assignment", "revocation"} <= columns:
        _convert_and_drop_old_columns()

    op.add_column(
        "processed_files",
        sa.Column("deployment_framework_id", sa.String(length=24), nullable=True),
    )
    op.drop_constraint(op.f("processed_files_file_path_key"), "processed_files", type_="unique")
    op.create_unique_constraint(
        "uq_processed_files_path_framework",
        "processed_files",
        ["file_path", "deployment_framework_id"],
    )


def _convert_and_drop_old_columns() -> None:
    # Convert the old single assignment / revocation records into history events
    # ({"action", "by", "date", "details"}) before the old columns are dropped.
    op.execute("""
        UPDATE framework_assignments SET "assignmentHistory" =
            CASE
                WHEN assignment ->> 'assignedAt' IS NOT NULL OR assignment ->> 'assignedBy' IS NOT NULL
                THEN jsonb_build_array(jsonb_build_object(
                    'action', 'assigned',
                    'by', assignment -> 'assignedBy',
                    'date', COALESCE(assignment -> 'assignedAt', to_jsonb("createdAt")),
                    'details', '{}'::jsonb))
                ELSE '[]'::jsonb
            END
            ||
            CASE
                WHEN revocation ->> 'revokedAt' IS NOT NULL OR revocation ->> 'revokedBy' IS NOT NULL
                THEN jsonb_build_array(jsonb_build_object(
                    'action', 'revoked',
                    'by', revocation -> 'revokedBy',
                    'date', COALESCE(revocation -> 'revokedAt', to_jsonb("updatedAt"), to_jsonb("createdAt")),
                    'details', '{}'::jsonb))
                ELSE '[]'::jsonb
            END
        """)
    op.drop_column("framework_assignments", "revocation")
    op.drop_column("framework_assignments", "assignment")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("uq_processed_files_path_framework", "processed_files", type_="unique")
    op.create_unique_constraint(
        op.f("processed_files_file_path_key"),
        "processed_files",
        ["file_path"],
        postgresql_nulls_not_distinct=False,
    )
    op.drop_column("processed_files", "deployment_framework_id")

    op.add_column(
        "framework_assignments",
        sa.Column(
            "assignment",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
    )
    op.add_column(
        "framework_assignments",
        sa.Column(
            "revocation",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
    )
    # Restore the latest assigned / revoked event into the old single-record columns
    op.execute("""
        UPDATE framework_assignments fa SET
            assignment = COALESCE((
                SELECT jsonb_build_object('assignedBy', e -> 'by', 'assignedAt', e -> 'date')
                FROM jsonb_array_elements(fa."assignmentHistory") e
                WHERE e ->> 'action' = 'assigned'
                ORDER BY e ->> 'date' DESC LIMIT 1), '{}'::jsonb),
            revocation = COALESCE((
                SELECT jsonb_build_object('revokedBy', e -> 'by', 'revokedAt', e -> 'date')
                FROM jsonb_array_elements(fa."assignmentHistory") e
                WHERE e ->> 'action' = 'revoked'
                ORDER BY e ->> 'date' DESC LIMIT 1), '{}'::jsonb)
        """)
    op.drop_column("framework_assignments", "assignmentHistory")

    op.alter_column(
        "deployment_compliance_analysis",
        "deployment_document_id",
        existing_type=sa.Text(),
        type_=sa.VARCHAR(length=24),
        existing_nullable=False,
    )
