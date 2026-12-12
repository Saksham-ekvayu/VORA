"""Comparison service HTTP + WebSocket routes (Postgres, no RabbitMQ)."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from vora_shared import messages as msg
from vora_shared.database import session_scope
from vora_shared.models import PackageComparison
from vora_shared.query_builder import build_pagination_meta, clamp_limit, clamp_page
from vora_shared.responses import error, not_found, paginated, server_error, success

from app.helpers.analysis_helper import (
    iso_now,
    unlink_package_reference,
    upsert_comparison_record,
    validate_package_and_assignment,
)
from app.services.comparison_runner import run_comparison

logger = logging.getLogger(__name__)
router = APIRouter(tags=["comparison"])

_background_tasks = set()  # type: ignore


class ComparisonRequest(BaseModel):
    """Request model for starting comparison."""

    deployment_framework_id: str
    package_version: str


# ---------------------------------------------------------------------------
# POST /comparison/start — Start comparison (background)
# ---------------------------------------------------------------------------


@router.post("/start")
async def start_comparison(request: ComparisonRequest):
    """
    Start comparison between deployment framework package and assigned framework.
    Flow: deployment_framework_id → resolve framework_assignment_id → start comparison

    Args:
        deployment_framework_id: ID of the deployment framework
        package_version: Version of the package to compare

    Returns:
        Comparison job with resolved framework_assignment_id, deployment_framework_id, package_version
    """
    try:
        deployment_framework_id = str(request.deployment_framework_id).strip()
        package_version = str(request.package_version).strip()

        if not deployment_framework_id or not package_version:
            logger.error("Invalid deployment_framework_id or package_version")
            return error(msg.AI_ANALYSIS_MESSAGES["INVALID_FRAMEWORK_OR_PACKAGE"])

        framework_assignment_id, _, validation_error = await validate_package_and_assignment(
            deployment_framework_id, package_version, "COMPARISON"
        )
        if validation_error:
            return validation_error

        comparison_id = await upsert_comparison_record(
            deployment_framework_id, framework_assignment_id, package_version
        )

        # ===== Queue comparison as background task =====
        logger.info("[COMPARISON] Queueing background task...")
        task = asyncio.create_task(
            run_comparison(deployment_framework_id, package_version, framework_assignment_id, comparison_id)
        )
        _background_tasks.add(task)
        task.add_done_callback(_background_tasks.discard)
        logger.info("[COMPARISON] Comparison task queued")

        return success(
            message=msg.AI_ANALYSIS_MESSAGES["COMPARISON_STARTED_SUCCESS"],
            data={
                "comparison_id": comparison_id,
                "deployment_framework_id": deployment_framework_id,
                "framework_assignment_id": framework_assignment_id,
                "package_version": package_version,
                "status": "processing",
                "timestamp": iso_now(),
            },
        )

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[COMPARISON-START] Error")
        return server_error(str(exc))


# ---------------------------------------------------------------------------
# GET /comparison/{comparison_id} — Get comparison result
# ---------------------------------------------------------------------------


@router.get("/{comparison_id}")
async def get_comparison(comparison_id: str):
    """
    Get comparison result by ID.

    Args:
        comparison_id: ID of the comparison

    Returns:
        Comparison data with results, status, and metadata
    """
    try:
        comparison_id = str(comparison_id).strip()
        if not comparison_id:
            return error(msg.AI_ANALYSIS_MESSAGES["INVALID_COMPARISON_ID"])

        async with session_scope() as session:
            # Refresh from database to get latest data
            comparison = await session.get(PackageComparison, comparison_id)
            if not comparison:
                return not_found(f"Comparison not found: {comparison_id}")

            # Ensure we get fresh data
            await session.refresh(comparison)

            comp_data = comparison.comparison or {}

            return success(
                message=msg.AI_ANALYSIS_MESSAGES["COMPARISON_RETRIEVED_SUCCESS"],
                data={
                    "id": comparison.id,
                    "deployment_framework_id": comp_data.get("deployment_framework_id"),
                    "framework_assignment_id": comp_data.get("framework_assignment_id"),
                    "package_version": comp_data.get("package_version"),
                    "status": comp_data.get("status", "pending"),
                    "message": comp_data.get("message"),
                    "timestamp": comp_data.get("timestamp"),
                    "comparison_result": comp_data.get("comparison_result", []),
                    "comparison_time_seconds": comp_data.get("comparison_time_seconds"),
                    "createdAt": comparison.createdAt.isoformat() if comparison.createdAt else None,
                    "updatedAt": comparison.updatedAt.isoformat() if comparison.updatedAt else None,
                },
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("get_comparison error")
        return server_error(str(exc))


# ---------------------------------------------------------------------------
# GET /comparison/list/all — List all comparisons (paginated)
# ---------------------------------------------------------------------------


@router.get("/list/all")
async def list_comparisons(page: int = 1, page_size: int = 10):
    """
    List all comparisons with pagination.

    Args:
        page: Page number (default 1)
        page_size: Results per page (default 10)

    Returns:
        Paginated list of comparisons
    """
    try:
        page = clamp_page(page)
        page_size = clamp_limit(page_size, default=10)

        async with session_scope() as session:
            # Get fresh session without any cached objects
            total = (await session.execute(select(func.count()).select_from(PackageComparison))).scalar_one()

            rows = (
                (
                    await session.execute(
                        select(PackageComparison)
                        .order_by(PackageComparison.createdAt.desc())
                        .offset((page - 1) * page_size)
                        .limit(page_size)
                    )
                )
                .scalars()
                .all()
            )

            items = []
            for comp in rows:
                comp_data = comp.comparison or {}
                result = comp_data.get("comparison_result", [])
                items.append(
                    {
                        "id": comp.id,
                        "deployment_framework_id": comp_data.get("deployment_framework_id"),
                        "framework_assignment_id": comp_data.get("framework_assignment_id"),
                        "package_version": comp_data.get("package_version"),
                        "status": comp_data.get("status", "pending"),
                        "comparison_sections": len(result) if isinstance(result, list) else 0,
                        "comparison_time_seconds": comp_data.get("comparison_time_seconds"),
                        "createdAt": comp.createdAt.isoformat() if comp.createdAt else None,
                    }
                )

            return paginated(
                data=items,
                pagination=build_pagination_meta(page, page_size, total),
                message=msg.format_message(
                    msg.AI_ANALYSIS_MESSAGES["RETRIEVED_N_COMPARISONS"],
                    count=len(items),
                ),
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("list_comparisons error")
        return server_error(str(exc))


# ---------------------------------------------------------------------------
# DELETE /comparison/{comparison_id} — Delete comparison
# ---------------------------------------------------------------------------


@router.delete("/{comparison_id}")
async def delete_comparison(comparison_id: str):
    """
    Delete a comparison record by ID.

    Args:
        comparison_id: ID of the comparison to delete

    Returns:
        Success message
    """
    try:
        comparison_id = str(comparison_id).strip()
        if not comparison_id:
            return error(msg.AI_ANALYSIS_MESSAGES["INVALID_COMPARISON_ID"])

        logger.info("[COMPARISON-DELETE] Deleting comparison | id=%s", comparison_id)

        async with session_scope() as session:
            comparison = await session.get(PackageComparison, comparison_id)
            if not comparison:
                logger.warning("[COMPARISON-DELETE] Comparison not found: %s", comparison_id)
                return not_found(f"Comparison not found: {comparison_id}")

            comp_data = comparison.comparison or {}
            df_id = comp_data.get("deployment_framework_id") or comparison.deploymentFrameworkId
            pkg_ver = comp_data.get("package_version")

            await unlink_package_reference(session, df_id, "comparison", comparison_id)

            await session.delete(comparison)
            await session.commit()

            logger.info("  [COMPARISON-DELETE]  Deleted successfully")
            logger.info("  Deployment Framework ID: %s", df_id)
            logger.info("  Package Version: %s", pkg_ver)

            return success(
                message=msg.AI_ANALYSIS_MESSAGES["COMPARISON_DELETED_SUCCESS"],
                data={
                    "id": comparison_id,
                    "deployment_framework_id": df_id,
                    "package_version": pkg_ver,
                },
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("delete_comparison error")
        return server_error(str(exc))
