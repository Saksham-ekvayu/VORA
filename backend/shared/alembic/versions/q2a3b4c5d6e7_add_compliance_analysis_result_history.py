"""Add baseline child result snapshots for existing compliance analyses.

Revision ID: q2a3b4c5d6e7
Revises: p1f2a3b4c5d6
Create Date: 2026-12-08 15:40:00.000000

This migration restores the revision already referenced by deployed databases.
The finalized result schema is applied by the following forward migration.
"""

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "q2a3b4c5d6e7"
down_revision: str | Sequence[str] | None = "p1f2a3b4c5d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PERCENTAGE_SCALE = 100.0


def _is_requires_attention(dp_status: str, llm_analysis: dict[str, Any]) -> bool:
    recommendation = str(llm_analysis.get("recommendation") or "").lower()
    confidence = str(llm_analysis.get("confidence") or "unknown").lower()
    return (
        confidence in ("low", "medium")
        or any(
            phrase in recommendation for phrase in ("action required", "needs review", "requires attention")
        )
        or dp_status.lower() == "not-compliant"
    )


_STATUS_COUNT_KEYS = {
    "compliant": "compliantCount",
    "not-compliant": "notCompliantCount",
}


def _accumulate_point_metrics(point: dict[str, Any], counts: dict[str, Any]) -> float:
    counts["totalDeploymentPoints"] += 1
    status = str(point.get("compliance_status") or "not-assessed").lower()
    count_key = _STATUS_COUNT_KEYS.get(status, "notAssessedCount")
    counts[count_key] += 1
    if _is_requires_attention(status, point.get("llm_analysis") or {}):
        counts["requiresAttentionCount"] += 1
    return float(point.get("compliance_score") or 0.0)


def _compute_backfill_metrics(sections: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, Any] = {
        "totalControls": 0,
        "totalDeploymentPoints": 0,
        "compliantCount": 0,
        "notCompliantCount": 0,
        "notAssessedCount": 0,
        "requiresAttentionCount": 0,
    }
    controls = [control for section in sections for control in (section.get("controls") or [])]
    counts["totalControls"] = len(controls)
    points = [point for control in controls for point in (control.get("deployment_points") or [])]
    score_sum = sum(_accumulate_point_metrics(point, counts) for point in points)

    total_points = counts["totalDeploymentPoints"]
    return {
        **counts,
        "compliancePercentage": (
            round(counts["compliantCount"] / total_points * _PERCENTAGE_SCALE, 2) if total_points else 0.0
        ),
        "averageComplianceScore": round(score_sum / total_points, 2) if total_points else 0.0,
    }


def _backfill_baseline_results(connection: sa.engine.Connection) -> None:
    rows = connection.execute(sa.text("""SELECT id, "analysisResults", "createdAt", "updatedAt"
            FROM deployment_compliance_analysis
            WHERE status = 'processed'""")).mappings()

    for row_number, row in enumerate(rows, start=1):
        results = row["analysisResults"]
        if isinstance(results, str):
            results = json.loads(results)
        sections = results.get("sections") or [] if isinstance(results, dict) else []
        if not sections:
            continue

        result_id = f"bfr{row_number:06d}{row['id']}"[:24]
        started_at = row["createdAt"] or datetime.now(UTC)
        completed_at = row["updatedAt"] or started_at
        metrics = _compute_backfill_metrics(sections)
        if metrics["totalDeploymentPoints"] == 0:
            continue

        connection.execute(
            sa.text("""INSERT INTO deployment_compliance_analysis_results (
                    id, status, "isImmutable", "totalControls", "totalDeploymentPoints",
                    "compliantCount", "notCompliantCount", "notAssessedCount",
                    "requiresAttentionCount", "compliancePercentage", "averageComplianceScore",
                    "snapshotData", "createdAt", "updatedAt"
                ) VALUES (
                    :id, 'completed', true, :totalControls, :totalDeploymentPoints,
                    :compliantCount, :notCompliantCount, :notAssessedCount,
                    :requiresAttentionCount, :compliancePercentage, :averageComplianceScore,
                    CAST(:snapshotData AS jsonb), :createdAt, :updatedAt
                )"""),
            {
                "id": result_id,
                **metrics,
                "snapshotData": json.dumps({"sections": sections}),
                "createdAt": started_at,
                "updatedAt": completed_at,
            },
        )

        updated_results = dict(results)
        updated_results["latestResultId"] = result_id
        updated_results["resultHistory"] = [
            {
                "resultId": result_id,
                "status": "completed",
                "triggerSource": "backfill",
                "startedAt": started_at.isoformat(),
                "completedAt": completed_at.isoformat(),
            }
        ]
        connection.execute(
            sa.text(
                "UPDATE deployment_compliance_analysis "
                'SET "analysisResults" = CAST(:results AS jsonb) WHERE id = :analysis_id'
            ),
            {"results": json.dumps(updated_results), "analysis_id": row["id"]},
        )


def upgrade() -> None:
    """Create the interim child table and preserve currently stored snapshots."""
    op.create_table(
        "deployment_compliance_analysis_results",
        sa.Column("id", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("isImmutable", sa.Boolean(), nullable=False),
        sa.Column("totalControls", sa.Integer(), nullable=False),
        sa.Column("totalDeploymentPoints", sa.Integer(), nullable=False),
        sa.Column("compliantCount", sa.Integer(), nullable=False),
        sa.Column("notCompliantCount", sa.Integer(), nullable=False),
        sa.Column("notAssessedCount", sa.Integer(), nullable=False),
        sa.Column("requiresAttentionCount", sa.Integer(), nullable=False),
        sa.Column("compliancePercentage", sa.Float(), nullable=False),
        sa.Column("averageComplianceScore", sa.Float(), nullable=False),
        sa.Column(
            "snapshotData",
            postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite"),
            nullable=False,
        ),
        sa.Column("createdAt", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updatedAt", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_dcar_status_created",
        "deployment_compliance_analysis_results",
        ["status", "createdAt"],
        unique=False,
    )
    _backfill_baseline_results(op.get_bind())


def downgrade() -> None:
    """Drop the interim child result table."""
    op.drop_index("ix_dcar_status_created", table_name="deployment_compliance_analysis_results")
    op.drop_table("deployment_compliance_analysis_results")
