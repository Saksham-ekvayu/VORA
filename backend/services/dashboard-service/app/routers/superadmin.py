import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.exc import SQLAlchemyError
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.responses import error, success

from app.helpers.common import to_naive_utc
from app.helpers.superadmin import (
    build_admin_dashboard_data,
)

router = APIRouter(tags=["admin-dashboard"])
logger = logging.getLogger(__name__)


@router.get("/analytics")
async def get_admin_dashboard_analytics(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    start_date: Annotated[datetime | None, Query(alias="startDate")] = None,
    end_date: Annotated[datetime | None, Query(alias="endDate")] = None,
):
    try:
        logger.info(
            "[ADMIN-ANALYTICS] Dashboard request | user_id=%s | start_date=%s | end_date=%s",
            auth.user.id,
            start_date,
            end_date,
        )

        start_date_utc = to_naive_utc(start_date)
        end_date_utc = to_naive_utc(end_date)

        response_data = await build_admin_dashboard_data(auth.user.id, start_date_utc, end_date_utc)

        logger.info(
            "[ADMIN-ANALYTICS] Dashboard loaded | users=%s | organizations=%s | frameworks=%s",
            response_data["stats"]["totalUsers"],
            len(response_data["organizations"]),
            response_data["stats"]["totalFrameworks"],
        )
        return success(response_data, msg.DASHBOARD_MESSAGES["DASHBOARD_ANALYTICS_SUCCESS"])
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("[ADMIN-ANALYTICS] Dashboard analytics error")
        return error(msg.DASHBOARD_MESSAGES["DASHBOARD_ANALYTICS_FAILED"], 500)
