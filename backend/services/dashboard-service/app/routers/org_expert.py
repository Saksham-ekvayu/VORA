from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.database import session_scope
from vora_shared.responses import success

from app.helpers.org_expert import (
    build_internal_expert_dashboard_data,
)

router = APIRouter(tags=["org-expert-dashboard"])
logger = logging.getLogger(__name__)


@router.get("/analytics")
async def get_internal_expert_dashboard_analytics(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    start_date: Annotated[str | None, Query(alias="startDate")] = None,
    end_date: Annotated[str | None, Query(alias="endDate")] = None,
):
    logger.info(
        "[INTERNAL-EXPERT-ANALYTICS] Dashboard request | user_id=%s | start_date=%s | end_date=%s",
        auth.user.id,
        start_date,
        end_date,
    )

    user = auth.user

    async with session_scope() as session:
        response_data = await build_internal_expert_dashboard_data(session, user, start_date, end_date)

    return success(
        response_data,
        msg.DASHBOARD_MESSAGES["DASHBOARD_ANALYTICS_SUCCESS"],
    )
