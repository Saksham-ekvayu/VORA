"""Port of expert-dashboard.controller.js."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.database import session_scope
from vora_shared.responses import success

from app.helpers.global_expert import (
    build_global_expert_dashboard_data,
)

router = APIRouter(tags=["expert-dashboard"])
logger = logging.getLogger(__name__)


@router.get("/analytics")
async def get_expert_dashboard_analytics(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    start_date: Annotated[str | None, Query(alias="startDate")] = None,
    end_date: Annotated[str | None, Query(alias="endDate")] = None,
):
    logger.info(
        "[EXPERT-ANALYTICS] Dashboard request | user_id=%s | start_date=%s | end_date=%s",
        auth.user.id,
        start_date,
        end_date,
    )

    user = auth.user

    async with session_scope() as session:
        response_data = await build_global_expert_dashboard_data(session, user.id, start_date, end_date)

    logger.info(
        "[EXPERT-ANALYTICS] Dashboard loaded | uploads=%s | approved=%s | progress=%s%%",
        response_data["stats"]["totalUploads"],
        response_data["stats"]["approvedUploads"],
        response_data["stats"]["approvalProgress"],
    )
    return success(response_data, "Expert dashboard data retrieved successfully")
