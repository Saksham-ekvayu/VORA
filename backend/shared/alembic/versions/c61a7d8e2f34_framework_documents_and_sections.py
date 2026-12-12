"""add documents and mergeId to frameworks, sections and documents to framework_assignments.

Revision ID: c61a7d8e2f34
Revises: b51f6a8c9d21
Create Date: 2026-11-03 11:15:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c61a7d8e2f34"
down_revision: str | Sequence[str] | None = "b51f6a8c9d21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _get_columns(bind, table_name: str) -> set[str]:
    inspector = sa.inspect(bind)
    return {c["name"] for c in inspector.get_columns(table_name)}


def upgrade() -> None:
    bind = op.get_bind()
    fw_cols = _get_columns(bind, "frameworks")

    # 1. Update frameworks table
    if "documents" not in fw_cols:
        op.add_column(
            "frameworks",
            sa.Column(
                "documents",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=sa.text("'[]'::jsonb"),
            ),
        )
    if "mergeId" not in fw_cols:
        op.add_column(
            "frameworks",
            sa.Column("mergeId", sa.String(length=24), nullable=True),
        )

    # Migrate fileVersions to documents on frameworks if fileVersions column exists
    if "fileVersions" in fw_cols:
        bind.execute(sa.text("""
                UPDATE frameworks
                SET documents = COALESCE(
                    (
                        SELECT jsonb_agg(
                            jsonb_build_object(
                                'fileId', COALESCE(elem->>'id', elem->>'fileId', md5(random()::text || clock_timestamp()::text)),
                                'originalFileName', COALESCE(elem->>'originalFileName', elem->>'customFileName', 'document'),
                                'fileUrl', COALESCE(elem->>'fileUrl', ''),
                                'fileHash', COALESCE(elem->>'fileHash', ''),
                                'fileSize', COALESCE((elem->>'fileSize')::bigint, 0),
                                'fileType', COALESCE(elem->>'fileType', 'application/octet-stream'),
                                'aiExtractionId', elem->>'aiExtractionId',
                                'uploadedAt', COALESCE(elem->>'uploadedAt', to_char(now(), 'YYYY-MM-DD"T"HH24:MI:SS"Z"'))
                            )
                        )
                        FROM jsonb_array_elements(
                            CASE WHEN jsonb_typeof("fileVersions") = 'array' THEN "fileVersions" ELSE '[]'::jsonb END
                        ) AS elem
                    ),
                    '[]'::jsonb
                )
                WHERE (documents IS NULL OR documents = '[]'::jsonb)
                  AND "fileVersions" IS NOT NULL
                  AND jsonb_typeof("fileVersions") = 'array'
                  AND jsonb_array_length("fileVersions") > 0;
                """))

    # 2. Update framework_assignments table
    fa_cols = _get_columns(bind, "framework_assignments")
    if "sections" not in fa_cols:
        op.add_column(
            "framework_assignments",
            sa.Column(
                "sections",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=sa.text("'[]'::jsonb"),
            ),
        )
    if "documents" not in fa_cols:
        op.add_column(
            "framework_assignments",
            sa.Column(
                "documents",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=sa.text("'[]'::jsonb"),
            ),
        )

    # Migrate fileVersions to sections / documents on framework_assignments if fileVersions column exists
    if "fileVersions" in fa_cols:
        bind.execute(sa.text("""
                UPDATE framework_assignments
                SET sections = COALESCE(
                    (
                        SELECT elem->'aiExtraction'
                        FROM jsonb_array_elements(
                            CASE WHEN jsonb_typeof("fileVersions") = 'array' THEN "fileVersions" ELSE '[]'::jsonb END
                        ) AS elem
                        WHERE elem->'aiExtraction' IS NOT NULL
                          AND jsonb_typeof(elem->'aiExtraction') = 'array'
                        LIMIT 1
                    ),
                    '[]'::jsonb
                )
                WHERE (sections IS NULL OR sections = '[]'::jsonb)
                  AND "fileVersions" IS NOT NULL
                  AND jsonb_typeof("fileVersions") = 'array'
                  AND jsonb_array_length("fileVersions") > 0;
                """))
        bind.execute(sa.text("""
                UPDATE framework_assignments
                SET documents = COALESCE(
                    (
                        SELECT jsonb_agg(
                            jsonb_build_object(
                                'fileId', COALESCE(elem->>'id', elem->>'fileId', md5(random()::text || clock_timestamp()::text)),
                                'originalFileName', COALESCE(elem->>'originalFileName', elem->>'customFileName', 'document'),
                                'fileUrl', COALESCE(elem->>'fileUrl', ''),
                                'fileHash', COALESCE(elem->>'fileHash', ''),
                                'fileSize', COALESCE((elem->>'fileSize')::bigint, 0),
                                'fileType', COALESCE(elem->>'fileType', 'application/octet-stream'),
                                'uploadedAt', COALESCE(elem->>'uploadedAt', to_char(now(), 'YYYY-MM-DD"T"HH24:MI:SS"Z"'))
                            )
                        )
                        FROM jsonb_array_elements(
                            CASE WHEN jsonb_typeof("fileVersions") = 'array' THEN "fileVersions" ELSE '[]'::jsonb END
                        ) AS elem
                    ),
                    '[]'::jsonb
                )
                WHERE (documents IS NULL OR documents = '[]'::jsonb)
                  AND "fileVersions" IS NOT NULL
                  AND jsonb_typeof("fileVersions") = 'array'
                  AND jsonb_array_length("fileVersions") > 0;
                """))


def downgrade() -> None:
    bind = op.get_bind()
    fw_cols = _get_columns(bind, "frameworks")
    if "documents" in fw_cols:
        op.drop_column("frameworks", "documents")
    if "mergeId" in fw_cols:
        op.drop_column("frameworks", "mergeId")

    fa_cols = _get_columns(bind, "framework_assignments")
    if "sections" in fa_cols:
        op.drop_column("framework_assignments", "sections")
    if "documents" in fa_cols:
        op.drop_column("framework_assignments", "documents")
