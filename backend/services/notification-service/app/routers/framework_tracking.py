"""Role-aware Framework Tracking & Lifecycle Timeline endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.database import session_scope
from vora_shared.messages import FRAMEWORK_TRACKING_MESSAGES
from vora_shared.responses import success
from vora_shared.roles import ROLE_GLOBAL_EXPERT, ROLE_SUPERADMIN

from app.helpers.framework_tracking_helper import (
    get_assignment_detail,
    get_official_detail,
    load_assignment_items,
    load_official_items,
    matches_tracking_filters,
)

router = APIRouter(tags=["framework-tracking"])


@router.get("")
async def list_tracked_frameworks(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    q: Annotated[str | None, Query()] = None,
    stage: Annotated[str | None, Query()] = None,
    sub: Annotated[str | None, Query()] = None,
):
    role = str(auth.user.role or "").lower()
    async with session_scope() as session:
        items: list[dict[str, Any]] = []
        if role in {ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT}:
            items.extend(await load_official_items(session, auth))
        if role != ROLE_GLOBAL_EXPERT:
            items.extend(await load_assignment_items(session, auth))

    query_text = (q or "").strip().lower()
    filtered = [item for item in items if matches_tracking_filters(item, query_text, stage, sub)]
    return success(filtered, FRAMEWORK_TRACKING_MESSAGES["LIST_RETRIEVED"])


@router.get("/{tracking_id}")
async def get_tracked_framework_detail(
    tracking_id: str,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    role = str(auth.user.role or "").lower()
    async with session_scope() as session:
        if tracking_id.startswith("framework:"):
            return await get_official_detail(session, tracking_id, role, auth)
        return await get_assignment_detail(session, tracking_id, role, auth)
