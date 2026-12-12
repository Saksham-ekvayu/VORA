"""Gap Analysis Configuration API — CRUD for thresholds and settings."""

from __future__ import annotations

import logging

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from vora_shared import messages as msg
from vora_shared.data_format import utcnow
from vora_shared.database import session_scope
from vora_shared.ids import new_id
from vora_shared.models import GapThresholdConfig
from vora_shared.responses import error, not_found, server_error, success

logger = logging.getLogger(__name__)
router = APIRouter(tags=["config"])


class ThresholdsRequest(BaseModel):
    """Request model for updating thresholds."""

    implemented_threshold: float = 75.0
    partially_implemented_threshold: float = 50.0
    implemented_label: str = "Implemented"
    partially_implemented_label: str = "Partially Implemented"
    not_implemented_label: str = "Not Implemented"
    description: str | None = None


class ThresholdsResponse(BaseModel):
    """Response model for thresholds data."""

    id: str
    implemented_threshold: float
    partially_implemented_threshold: float
    not_implemented_threshold: float
    implemented_label: str
    partially_implemented_label: str
    not_implemented_label: str
    description: str | None = None
    is_active: bool
    createdAt: str | None = None
    updatedAt: str | None = None


# ---------------------------------------------------------------------------
# GET /config/thresholds — Get current active thresholds
# ---------------------------------------------------------------------------


@router.get("/thresholds")
async def get_thresholds():
    """Get current active gap analysis thresholds."""
    try:
        logger.info("[GET-THRESHOLDS] Fetching active thresholds")
        async with session_scope() as session:
            config = (
                await session.execute(
                    select(GapThresholdConfig).where(GapThresholdConfig.is_active.is_(True))
                )
            ).scalar_one_or_none()

            if not config:
                logger.info("[GET-THRESHOLDS] No custom config found, returning defaults")
                # Return defaults if not configured
                return success(
                    message=msg.AI_ANALYSIS_MESSAGES["THRESHOLDS_DEFAULT"],
                    data={
                        "implemented_threshold": 75.0,
                        "partially_implemented_threshold": 50.0,
                        "not_implemented_threshold": 0.0,
                        "implemented_label": "Implemented",
                        "partially_implemented_label": "Partially Implemented",
                        "not_implemented_label": "Not Implemented",
                        "is_active": True,
                        "isDefault": True,
                    },
                )

            logger.info("[GET-THRESHOLDS] Retrieved active config | id=%s", config.id)
            return success(
                message=msg.AI_ANALYSIS_MESSAGES["THRESHOLDS_RETRIEVED_SUCCESS"],
                data={
                    "id": config.id,
                    "implemented_threshold": config.implemented_threshold,
                    "partially_implemented_threshold": config.partially_implemented_threshold,
                    "not_implemented_threshold": config.not_implemented_threshold,
                    "implemented_label": config.implemented_label,
                    "partially_implemented_label": config.partially_implemented_label,
                    "not_implemented_label": config.not_implemented_label,
                    "description": config.description,
                    "is_active": config.is_active,
                    "createdAt": config.createdAt.isoformat() if config.createdAt else None,
                    "updatedAt": config.updatedAt.isoformat() if config.updatedAt else None,
                    "isDefault": False,
                },
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[GET-THRESHOLDS] Error")
        logger.exception("get_thresholds error")
        return server_error(str(exc))


# ---------------------------------------------------------------------------
# POST /config/thresholds — Create thresholds
# ---------------------------------------------------------------------------


@router.post("/thresholds")
async def create_thresholds(request: ThresholdsRequest):
    """Create gap analysis thresholds configuration."""
    try:
        logger.info(
            "[CREATE-THRESHOLDS] Creating new threshold config | high=%s | medium=%s",
            request.implemented_threshold,
            request.partially_implemented_threshold,
        )
        async with session_scope() as session:
            # Deactivate any existing active config
            existing_active = (
                await session.execute(
                    select(GapThresholdConfig).where(GapThresholdConfig.is_active.is_(True))
                )
            ).scalar_one_or_none()

            if existing_active:
                logger.info("[CREATE-THRESHOLDS] Deactivating existing config: %s", existing_active.id)
                existing_active.is_active = False
                session.add(existing_active)

            config = GapThresholdConfig(
                id=new_id(),
                is_active=True,
                implemented_threshold=float(request.implemented_threshold),
                partially_implemented_threshold=float(request.partially_implemented_threshold),
                implemented_label=request.implemented_label,
                partially_implemented_label=request.partially_implemented_label,
                not_implemented_label=request.not_implemented_label,
                description=request.description,
            )
            session.add(config)
            await session.commit()

            logger.info(
                "[CREATE-THRESHOLDS] Successfully created config | id=%s | high=%s | medium=%s",
                config.id,
                request.implemented_threshold,
                request.partially_implemented_threshold,
            )

            return success(
                message=msg.AI_ANALYSIS_MESSAGES["THRESHOLDS_CREATED_SUCCESS"],
                data={
                    "id": config.id,
                    "implemented_threshold": config.implemented_threshold,
                    "partially_implemented_threshold": config.partially_implemented_threshold,
                    "not_implemented_threshold": config.not_implemented_threshold,
                    "implemented_label": config.implemented_label,
                    "partially_implemented_label": config.partially_implemented_label,
                    "not_implemented_label": config.not_implemented_label,
                    "description": config.description,
                    "is_active": config.is_active,
                    "createdAt": config.createdAt.isoformat(),
                },
                status_code=201,
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[CREATE-THRESHOLDS] Error")
        logger.exception("create_thresholds error")
        return server_error(str(exc))


# ---------------------------------------------------------------------------
# PUT /config/thresholds/{config_id} — Update thresholds
# ---------------------------------------------------------------------------


@router.put("/thresholds/{config_id}")
async def update_thresholds(config_id: str, request: ThresholdsRequest):
    """Update gap analysis thresholds configuration."""
    try:
        logger.info("[UPDATE-THRESHOLDS] Updating config | id=%s", config_id)
        async with session_scope() as session:
            config = await session.get(GapThresholdConfig, config_id)

            if not config:
                logger.warning("[UPDATE-THRESHOLDS] Config not found: %s", config_id)
                return not_found(msg.AI_ANALYSIS_MESSAGES["THRESHOLDS_NOT_FOUND"])

            old_high = config.implemented_threshold
            old_medium = config.partially_implemented_threshold

            config.implemented_threshold = float(request.implemented_threshold)
            config.partially_implemented_threshold = float(request.partially_implemented_threshold)
            config.implemented_label = request.implemented_label
            config.partially_implemented_label = request.partially_implemented_label
            config.not_implemented_label = request.not_implemented_label
            config.description = request.description
            config.updatedAt = utcnow()
            session.add(config)
            await session.commit()

            logger.info(
                "[UPDATE-THRESHOLDS] Successfully updated | id=%s | high=%s→%s | medium=%s→%s",
                config_id,
                old_high,
                request.implemented_threshold,
                old_medium,
                request.partially_implemented_threshold,
            )

            return success(
                message=msg.AI_ANALYSIS_MESSAGES["THRESHOLDS_UPDATED_SUCCESS"],
                data={
                    "id": config.id,
                    "implemented_threshold": config.implemented_threshold,
                    "partially_implemented_threshold": config.partially_implemented_threshold,
                    "not_implemented_threshold": config.not_implemented_threshold,
                    "implemented_label": config.implemented_label,
                    "partially_implemented_label": config.partially_implemented_label,
                    "not_implemented_label": config.not_implemented_label,
                    "description": config.description,
                    "is_active": config.is_active,
                    "updatedAt": config.updatedAt.isoformat(),
                },
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[UPDATE-THRESHOLDS] Error updating config %s", config_id)
        logger.exception("update_thresholds error")
        return server_error(str(exc))


# ---------------------------------------------------------------------------
# DELETE /config/thresholds/{config_id} — Delete thresholds config
# ---------------------------------------------------------------------------


@router.delete("/thresholds/{config_id}")
async def delete_thresholds(config_id: str):
    """Delete thresholds configuration."""
    try:
        logger.info("[DELETE-THRESHOLDS] Deleting config | id=%s", config_id)
        async with session_scope() as session:
            config = await session.get(GapThresholdConfig, config_id)

            if not config:
                logger.warning("[DELETE-THRESHOLDS] Config not found: %s", config_id)
                return error(msg.AI_ANALYSIS_MESSAGES["THRESHOLDS_NOT_FOUND"])

            await session.delete(config)
            await session.commit()

            logger.info("[DELETE-THRESHOLDS] Successfully deleted config: %s", config_id)

            return success(message=msg.AI_ANALYSIS_MESSAGES["THRESHOLDS_DELETED_SUCCESS"])
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[DELETE-THRESHOLDS] Error deleting config %s", config_id)
        logger.exception("delete_thresholds error")
        return server_error(str(exc))


# ---------------------------------------------------------------------------
# GET /config/thresholds/list/all — List all threshold configs
# ---------------------------------------------------------------------------


@router.get("/thresholds/list/all")
async def list_thresholds():
    """List all threshold configurations."""
    try:
        logger.info("[LIST-THRESHOLDS] Fetching all threshold configurations")
        async with session_scope() as session:
            configs = (
                (
                    await session.execute(
                        select(GapThresholdConfig).order_by(GapThresholdConfig.createdAt.desc())
                    )
                )
                .scalars()
                .all()
            )

            items = []
            for config in configs:
                items.append(
                    {
                        "id": config.id,
                        "implemented_threshold": config.implemented_threshold,
                        "partially_implemented_threshold": config.partially_implemented_threshold,
                        "not_implemented_threshold": config.not_implemented_threshold,
                        "implemented_label": config.implemented_label,
                        "partially_implemented_label": config.partially_implemented_label,
                        "not_implemented_label": config.not_implemented_label,
                        "description": config.description,
                        "is_active": config.is_active,
                        "createdAt": config.createdAt.isoformat() if config.createdAt else None,
                        "updatedAt": config.updatedAt.isoformat() if config.updatedAt else None,
                    }
                )

            logger.info("[LIST-THRESHOLDS] Retrieved %s threshold configurations", len(items))
            return success(
                message=f"Retrieved {len(items)} threshold configurations",
                data=items,
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[LIST-THRESHOLDS] Error")
        logger.exception("list_thresholds error")
        return server_error(str(exc))
