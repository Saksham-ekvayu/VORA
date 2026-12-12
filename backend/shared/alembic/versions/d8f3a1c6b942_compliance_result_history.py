"""Persist compliance execution snapshots separately from analysis masters."""

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "d8f3a1c6b942"
down_revision: str | Sequence[str] | None = "q2a3b4c5d6e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _ensure_result_schema_ready() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    result_table = "deployment_compliance_analysis_results"
    if result_table not in inspector.get_table_names():
        # Accommodate databases that recorded q2 but never created its interim table.
        op.create_table(
            result_table,
            sa.Column("id", sa.String(24), primary_key=True),
            sa.Column("status", sa.String(32), nullable=False, server_default="completed"),
            sa.Column("isImmutable", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("totalControls", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("totalDeploymentPoints", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("compliantCount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("notCompliantCount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("notAssessedCount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("requiresAttentionCount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("compliancePercentage", sa.Float(), nullable=False, server_default="0"),
            sa.Column("averageComplianceScore", sa.Float(), nullable=False, server_default="0"),
            sa.Column("resultData", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
            sa.Column("createdAt", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updatedAt", sa.DateTime(timezone=True), nullable=False),
        )
        inspector = sa.inspect(op.get_bind())

    result_columns = {column["name"] for column in inspector.get_columns(result_table)}
    if "snapshotData" in result_columns and "resultData" not in result_columns:
        op.alter_column(result_table, "snapshotData", new_column_name="resultData")
    existing_indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(result_table)}
    if "ix_dcar_status_created" not in existing_indexes:
        op.create_index("ix_dcar_status_created", result_table, ["status", "createdAt"])
    if "ix_dcar_created" not in existing_indexes:
        op.create_index("ix_dcar_created", result_table, ["createdAt"])

    parent_columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("deployment_compliance_analysis")
    }
    if "resultHistory" not in parent_columns:
        op.add_column(
            "deployment_compliance_analysis",
            sa.Column(
                "resultHistory", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"
            ),
        )
    return parent_columns


def _parse_parent_data(raw_results: object) -> dict:
    data = raw_results or {"sections": []}
    if isinstance(data, str):
        data = json.loads(data)
    return data if isinstance(data, dict) else {"sections": []}


def _try_backfill_prior_history(connection, parent, data: dict) -> bool:
    prior_history = data.get("resultHistory") or []
    if not isinstance(prior_history, list) or not prior_history:
        return False
    normalized_history = [
        {
            "resulthistoryId": entry.get("resultId"),
            "createdAt": entry.get("completedAt")
            or entry.get("startedAt")
            or parent["createdAt"].isoformat(),
        }
        for entry in prior_history
        if isinstance(entry, dict) and entry.get("resultId")
    ]
    if not normalized_history:
        return False
    connection.execute(
        sa.text(
            'UPDATE deployment_compliance_analysis SET "resultHistory" = '
            "CAST(:history AS jsonb) WHERE id = :parent_id"
        ),
        {"history": json.dumps(normalized_history), "parent_id": parent["id"]},
    )
    return True


def _try_backfill_latest_result(connection, parent, data: dict) -> bool:
    latest_result_id = data.get("latestResultId")
    if not latest_result_id:
        return False
    existing_result = connection.execute(
        sa.text("SELECT id FROM deployment_compliance_analysis_results WHERE id = :result_id"),
        {"result_id": latest_result_id},
    ).first()
    if not existing_result:
        return False
    connection.execute(
        sa.text(
            'UPDATE deployment_compliance_analysis SET "resultHistory" = '
            "CAST(:history AS jsonb) WHERE id = :parent_id"
        ),
        {
            "history": json.dumps(
                [{"resulthistoryId": latest_result_id, "createdAt": parent["updatedAt"].isoformat()}]
            ),
            "parent_id": parent["id"],
        },
    )
    return True


def _insert_legacy_snapshot(connection, parent, data: dict) -> None:
    sections = data.get("sections", [])
    controls = [control for section in sections for control in section.get("controls", [])]
    points = [point for control in controls for point in control.get("deployment_points", [])]
    statuses = [point.get("compliance_status") for point in points]
    requires_attention = sum(
        point.get("compliance_status") == "not-compliant"
        or str((point.get("llm_analysis") or {}).get("confidence") or "").lower() in ("low", "medium")
        or any(
            phrase in str((point.get("llm_analysis") or {}).get("recommendation") or "").lower()
            for phrase in ("action required", "needs review", "requires attention")
        )
        for point in points
    )
    scores = [float(point.get("compliance_score") or 0) for point in points]
    created_at = parent["createdAt"] or datetime.now(UTC)
    result_id = uuid4().hex[:24]
    connection.execute(
        sa.text("""INSERT INTO deployment_compliance_analysis_results
            (id, status, "isImmutable", "totalControls", "totalDeploymentPoints", "compliantCount",
             "notCompliantCount", "notAssessedCount", "requiresAttentionCount", "compliancePercentage",
             "averageComplianceScore", "resultData", "createdAt", "updatedAt")
            VALUES (:id, 'completed', true, :controls, :points, :compliant, :non_compliant,
                    :not_assessed, :requires_attention, :percentage, :average,
                    CAST(:data AS jsonb), :created, :updated)"""),
        {
            "id": result_id,
            "controls": len(controls),
            "points": len(points),
            "compliant": statuses.count("compliant"),
            "non_compliant": statuses.count("not-compliant"),
            "not_assessed": statuses.count("not-assessed"),
            "requires_attention": requires_attention,
            "percentage": statuses.count("compliant") * 100 / len(points) if points else 0,
            "average": sum(scores) / len(scores) if scores else 0,
            "data": json.dumps(data),
            "created": created_at,
            "updated": parent["updatedAt"] or created_at,
        },
    )
    connection.execute(
        sa.text(
            'UPDATE deployment_compliance_analysis SET "resultHistory" = '
            "COALESCE(\"resultHistory\", '[]'::jsonb) || CAST(:entry AS jsonb) WHERE id = :parent_id"
        ),
        {
            "entry": json.dumps([{"resulthistoryId": result_id, "createdAt": created_at.isoformat()}]),
            "parent_id": parent["id"],
        },
    )


def upgrade() -> None:
    """Finalize the result schema, preserving snapshots from the interim revision."""
    parent_columns = _ensure_result_schema_ready()
    if "analysisResults" not in parent_columns:
        return

    connection = op.get_bind()
    parents = connection.execute(
        sa.text('SELECT id, "analysisResults", "createdAt", "updatedAt" FROM deployment_compliance_analysis')
    ).mappings()
    for parent in parents:
        data = _parse_parent_data(parent["analysisResults"])
        if _try_backfill_prior_history(connection, parent, data):
            continue
        if _try_backfill_latest_result(connection, parent, data):
            continue
        _insert_legacy_snapshot(connection, parent, data)
    op.drop_column("deployment_compliance_analysis", "analysisResults")


def downgrade() -> None:
    """Restore the most recent available result into the legacy parent column."""
    op.add_column(
        "deployment_compliance_analysis",
        sa.Column(
            "analysisResults", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"
        ),
    )
    op.execute(sa.text("""UPDATE deployment_compliance_analysis AS parent
            SET "analysisResults" = COALESCE((
                SELECT result."resultData"
                FROM deployment_compliance_analysis_results AS result
                WHERE result.id = (
                    SELECT history.history_entry->>'resulthistoryId'
                    FROM jsonb_array_elements(COALESCE(parent."resultHistory", '[]'::jsonb))
                        AS history(history_entry)
                    ORDER BY history.history_entry->>'createdAt' DESC
                    LIMIT 1
                )
            ), '{}'::jsonb)"""))
    op.drop_index("ix_dcar_created", table_name="deployment_compliance_analysis_results")
    op.drop_index("ix_dcar_status_created", table_name="deployment_compliance_analysis_results")
    op.drop_table("deployment_compliance_analysis_results")
    op.drop_column("deployment_compliance_analysis", "resultHistory")
