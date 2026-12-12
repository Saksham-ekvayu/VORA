"""Helpers for lifecycle operations on compliance result history."""

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared.models import DeploymentComplianceAnalysis, DeploymentComplianceAnalysisResult


async def delete_compliance_results_for_parents(
    session: AsyncSession,
    parents: list[DeploymentComplianceAnalysis],
) -> None:
    """Delete child snapshots referenced by parent history before deleting parents."""
    result_ids = {entry["resulthistoryId"] for parent in parents for entry in (parent.resultHistory or [])}
    if result_ids:
        await session.execute(
            delete(DeploymentComplianceAnalysisResult).where(
                DeploymentComplianceAnalysisResult.id.in_(result_ids)
            )
        )
