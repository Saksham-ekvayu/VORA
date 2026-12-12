"""Port of deployment-framework-service dashboard routes/controllers."""

import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.exc import SQLAlchemyError
from vora_shared import messages as msg
from vora_shared.database import session_scope
from vora_shared.responses import server_error, success
from vora_shared.security import RequestContext, get_context

from app.helpers.common import to_naive_utc
from app.helpers.org_admin import (
    build_organization_dashboard_response,
    load_organization_dashboard_records,
)

router = APIRouter(tags=["org-admin-dashboard"])
logger = logging.getLogger(__name__)


@router.get("/analytics")
async def get_organization_admin_dashboard(
    ctx: Annotated[RequestContext, Depends(get_context)],
    start_date: Annotated[datetime | None, Query(alias="startDate")] = None,
    end_date: Annotated[datetime | None, Query(alias="endDate")] = None,
):
    try:
        logger.info(
            "[ORGANIZATION-ANALYTICS] Dashboard request | tenant_id=%s | user_id=%s | start_date=%s | end_date=%s",
            ctx.tenant_id,
            ctx.user.id,
            start_date,
            end_date,
        )
        start_date_utc = to_naive_utc(start_date)
        end_date_utc = to_naive_utc(end_date)

        async with session_scope() as session:
            records = await load_organization_dashboard_records(
                session, ctx.tenant_id, ctx.user, start_date_utc, end_date_utc
            )
            response_data = build_organization_dashboard_response(records, start_date_utc, end_date_utc)

        logger.info(
            "[ORGANIZATION-ANALYTICS] Dashboard loaded | users=%s | dfs=%s | assignments=%s | controls=%s/%s",
            len(records.users),
            len(records.deployment_frameworks),
            response_data["stats"]["assignedFrameworks"],
            response_data["stats"]["controlsConfigured"],
            response_data["stats"]["controlsTotal"],
        )
        return success(response_data, msg.DASHBOARD_MESSAGES["ORGANIZATION_ANALYTICS_SUCCESS"])
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError):
        logger.exception("[ORGANIZATION-ANALYTICS] Error fetching organization admin dashboard data")
        return server_error(msg.DASHBOARD_MESSAGES["ORGANIZATION_ANALYTICS_FAILED"])
