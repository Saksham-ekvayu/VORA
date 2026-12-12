"""Gap Analysis service HTTP routes (Postgres, no RabbitMQ)."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from vora_shared import messages as msg
from vora_shared.database import session_scope
from vora_shared.models import PackageGapAnalysis
from vora_shared.query_builder import build_pagination_meta, clamp_limit, clamp_page
from vora_shared.responses import error, not_found, paginated, server_error, success

from app.helpers.analysis_helper import (
    filter_gap_results_by_status,
    iso_now,
    unlink_package_reference,
    upsert_gap_record,
    validate_package_and_assignment,
)
from app.services.gap_runner import run_gap

logger = logging.getLogger(__name__)
router = APIRouter(tags=["gap"])

_background_tasks = set()  # type: ignore


class GapAnalysisRequest(BaseModel):
    """Request model for starting gap analysis."""

    deployment_framework_id: str
    package_version: str


# ---------------------------------------------------------------------------
# POST /deployment-gap/start — Start gap analysis (background)
# ---------------------------------------------------------------------------


@router.post("/start")
async def start_gap_analysis(request: GapAnalysisRequest):
    """
    Start gap analysis between deployment framework package and assigned framework.
    Flow: deployment_framework_id → resolve framework_assignment_id → start analysis

    Args:
        deployment_framework_id: ID of the deployment framework
        package_version: Version of the package to analyze

    Returns:
        Gap analysis job with resolved framework_assignment_id, deployment_framework_id, package_version
    """
    try:
        deployment_framework_id = str(request.deployment_framework_id).strip()
        package_version = str(request.package_version).strip()

        if not deployment_framework_id or not package_version:
            return error(msg.AI_ANALYSIS_MESSAGES["INVALID_FRAMEWORK_OR_PACKAGE"])

        logger.info(
            "[GAP-START] Gap analysis requested | df_id=%s | pkg_ver=%s",
            deployment_framework_id,
            package_version,
        )

        framework_assignment_id, package_info, validation_error = await validate_package_and_assignment(
            deployment_framework_id, package_version, "GAP"
        )
        if validation_error or package_info is None:
            return validation_error

        gap_id = await upsert_gap_record(
            package_info.get("gapAnalysis"),
            deployment_framework_id,
            framework_assignment_id,
            package_version,
        )

        logger.info("[GAP] Queueing background task...")
        task = asyncio.create_task(
            run_gap(deployment_framework_id, package_version, framework_assignment_id, gap_id)
        )
        _background_tasks.add(task)
        task.add_done_callback(_background_tasks.discard)
        logger.info("[GAP] Gap analysis task queued")

        return success(
            message=msg.AI_ANALYSIS_MESSAGES["GAP_ANALYSIS_STARTED_SUCCESS"],
            data={
                "gap_id": gap_id,
                "deployment_framework_id": deployment_framework_id,
                "framework_assignment_id": framework_assignment_id,
                "package_version": package_version,
                "status": "processing",
                "timestamp": iso_now(),
            },
        )

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[GAP-START] Error")
        return server_error(str(exc))


# ---------------------------------------------------------------------------
# GET /deployment-gap/{gap_id} — Get gap analysis result
# ---------------------------------------------------------------------------


@router.get("/{gap_id}")
async def get_gap_analysis(gap_id: str, implementation_status: str | None = None):
    """
    Get gap analysis result by ID.

    Args:
        gap_id: ID of the gap analysis
        implementation_status: Optional filter by implementation status

    Returns:
        Gap analysis data with results, status, and metadata
    """
    try:
        gap_id = str(gap_id).strip()
        if not gap_id:
            return error(msg.AI_ANALYSIS_MESSAGES["INVALID_GAP_ID"])

        async with session_scope() as session:
            # Refresh from database to get latest data
            gap_analysis = await session.get(PackageGapAnalysis, gap_id)
            if not gap_analysis:
                return not_found(f"Gap analysis not found: {gap_id}")

            # Ensure we get fresh data
            await session.refresh(gap_analysis)

            gap_data = gap_analysis.gapAnalysis or {}

            gap_results = filter_gap_results_by_status(
                gap_data.get("deployment_gap_results", []), implementation_status
            )

            return success(
                message=msg.AI_ANALYSIS_MESSAGES["GAP_ANALYSIS_RETRIEVED_SUCCESS"],
                data={
                    "id": gap_analysis.id,
                    "deployment_framework_id": gap_data.get("deployment_framework_id"),
                    "framework_assignment_id": gap_data.get("framework_assignment_id"),
                    "package_version": gap_data.get("package_version"),
                    "status": gap_data.get("status", "pending"),
                    "message": gap_data.get("message"),
                    "timestamp": gap_data.get("timestamp"),
                    "deployment_gap_results": gap_results,
                    "gap_time_seconds": gap_data.get("gap_time_seconds"),
                    "createdAt": (gap_analysis.createdAt.isoformat() if gap_analysis.createdAt else None),
                    "updatedAt": (gap_analysis.updatedAt.isoformat() if gap_analysis.updatedAt else None),
                },
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("get_gap_analysis error")
        return server_error(str(exc))


# ---------------------------------------------------------------------------
# GET /deployment-gap/list/all — List all gap analyses (paginated)
# ---------------------------------------------------------------------------


@router.get("/list/all")
async def list_gap_analyses(page: int = 1, page_size: int = 10):
    """
    List all gap analyses with pagination.

    Args:
        page: Page number (default 1)
        page_size: Results per page (default 10)

    Returns:
        Paginated list of gap analyses
    """
    try:
        page = clamp_page(page)
        page_size = clamp_limit(page_size, default=10)

        async with session_scope() as session:
            # Get fresh session without any cached objects
            total = (await session.execute(select(func.count()).select_from(PackageGapAnalysis))).scalar_one()

            rows = (
                (
                    await session.execute(
                        select(PackageGapAnalysis)
                        .order_by(PackageGapAnalysis.createdAt.desc())
                        .offset((page - 1) * page_size)
                        .limit(page_size)
                    )
                )
                .scalars()
                .all()
            )

            items = []
            for gap in rows:
                gap_data = gap.gapAnalysis or {}
                results = gap_data.get("deployment_gap_results", [])
                items.append(
                    {
                        "id": gap.id,
                        "deployment_framework_id": gap_data.get("deployment_framework_id"),
                        "framework_assignment_id": gap_data.get("framework_assignment_id"),
                        "package_version": gap_data.get("package_version"),
                        "status": gap_data.get("status", "pending"),
                        "gap_results_count": (
                            sum(len(match.get("dp_matches", [])) for match in results)
                            if isinstance(results, list)
                            else 0
                        ),
                        "gap_time_seconds": gap_data.get("gap_time_seconds"),
                        "createdAt": gap.createdAt.isoformat() if gap.createdAt else None,
                    }
                )

            return paginated(
                data=items,
                pagination=build_pagination_meta(page, page_size, total),
                message=msg.format_message(
                    msg.AI_ANALYSIS_MESSAGES["RETRIEVED_N_GAP_ANALYSES"],
                    count=len(items),
                ),
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("list_gap_analyses error")
        return server_error(str(exc))


# ---------------------------------------------------------------------------
# DELETE /deployment-gap/{gap_id} — Delete gap analysis
# ---------------------------------------------------------------------------


@router.delete("/{gap_id}")
async def delete_gap_analysis(gap_id: str):
    """
    Delete a gap analysis record by ID.

    Args:
        gap_id: ID of the gap analysis to delete

    Returns:
        Success message
    """
    try:
        gap_id = str(gap_id).strip()
        if not gap_id:
            return error(msg.AI_ANALYSIS_MESSAGES["INVALID_GAP_ID"])

        logger.info("[GAP-DELETE] Deleting gap analysis | id=%s", gap_id)

        async with session_scope() as session:
            gap_analysis = await session.get(PackageGapAnalysis, gap_id)
            if not gap_analysis:
                logger.warning("[GAP-DELETE] Gap analysis not found: %s", gap_id)
                return not_found(f"Gap analysis not found: {gap_id}")

            gap_data = gap_analysis.gapAnalysis or {}
            df_id = gap_data.get("deployment_framework_id") or gap_analysis.deploymentFrameworkId
            pkg_ver = gap_data.get("package_version")

            await unlink_package_reference(session, df_id, "gapAnalysis", gap_id)

            await session.delete(gap_analysis)
            await session.commit()

            logger.info("  [GAP-DELETE]  Deleted successfully")
            logger.info("  Deployment Framework ID: %s", df_id)
            logger.info("  Package Version: %s", pkg_ver)

            return success(
                message=msg.AI_ANALYSIS_MESSAGES["GAP_ANALYSIS_DELETED_SUCCESS"],
                data={
                    "id": gap_id,
                    "deployment_framework_id": df_id,
                    "package_version": pkg_ver,
                },
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("delete_gap_analysis error")
        return server_error(str(exc))
