"""Role-aware Workspace Inbox endpoints backed by WorkflowTask, WorkflowEvent & Notification."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, or_, select
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.database import session_scope
from vora_shared.messages import INBOX_MESSAGES
from vora_shared.models import Notification, WorkflowEvent, WorkflowTask
from vora_shared.models.workflow import (
    ACTIVE_WORKFLOW_TASK_STATUSES,
    WORKFLOW_TASK_STATUS_CANCELLED,
    WORKFLOW_TASK_STATUS_IN_PROGRESS,
    WORKFLOW_TASK_STATUS_PENDING,
)
from vora_shared.query_builder import apply_search_filter, build_pagination_meta, paginate_stmt
from vora_shared.responses import error, paginated, success
from vora_shared.roles import ROLE_GLOBAL_EXPERT, ROLE_SUPERADMIN
from vora_shared.workflow import transition_task_status

from app.helpers.framework_tracking_helper import load_assignment_items, load_official_items
from app.helpers.inbox_helper import (
    DISMISSIBLE_TASK_TYPES,
    build_inbox_task_stmt,
    event_visibility_filter,
    fetch_all_tab_combined,
    load_enrichment_context,
    serialize_event,
    serialize_tasks_payload,
    sync_expired_subscription_tasks,
    task_assignee_filter,
    task_visibility_filter,
    user_role,
)

router = APIRouter(tags=["inbox"])


class InboxTaskFilters(BaseModel):
    status: str | None = None
    priority: str | None = None
    query_text: str | None = Field(default=None, alias="q")
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=50)


class InboxRequestFilters(InboxTaskFilters):
    direction: str | None = None


class InboxItemFilters(InboxRequestFilters):
    tab: str = "all"


@router.get("/summary")
async def get_inbox_summary(auth: Annotated[AuthenticatedUser, Depends(authenticate)]):
    user_id = str(auth.user.id)
    vis = task_visibility_filter(auth)
    assignee_vis = task_assignee_filter(auth)

    async with session_scope() as session:
        await sync_expired_subscription_tasks(session, auth)
        action_required = await session.scalar(
            select(func.count())
            .select_from(WorkflowTask)
            .where(assignee_vis, WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES))
        )
        incoming_requests = await session.scalar(
            select(func.count())
            .select_from(WorkflowTask)
            .where(
                vis,
                WorkflowTask.itemType == "request",
                WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES),
                or_(WorkflowTask.requesterUserId.is_(None), WorkflowTask.requesterUserId != user_id),
            )
        )
        unread_updates = await session.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.recipientUserId == user_id, Notification.readAt.is_(None))
        )
        role = user_role(auth)
        tracked_frameworks = 0
        if role in {ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT}:
            tracked_frameworks += len(await load_official_items(session, auth))
        if role != ROLE_GLOBAL_EXPERT:
            tracked_frameworks += len(await load_assignment_items(session, auth))

    return success(
        {
            "actionRequired": action_required or 0,
            "incomingRequests": incoming_requests or 0,
            "unreadUpdates": unread_updates or 0,
            "trackedFrameworks": tracked_frameworks,
        },
        INBOX_MESSAGES["SUMMARY_RETRIEVED"],
    )


@router.get("/tasks")
async def get_inbox_tasks(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    filters: Annotated[InboxTaskFilters, Query()],
):
    stmt = select(WorkflowTask).where(task_visibility_filter(auth)).order_by(desc(WorkflowTask.createdAt))
    if filters.status and filters.status != "all":
        stmt = stmt.where(WorkflowTask.status == filters.status)
    if filters.priority and filters.priority != "all":
        stmt = stmt.where(WorkflowTask.priority == filters.priority)
    if filters.query_text and filters.query_text.strip():
        stmt = apply_search_filter(
            WorkflowTask,
            filters.query_text.strip(),
            ["title", "description", "frameworkName", "organizationName"],
            stmt,
        )

    async with session_scope() as session:
        tasks, meta = await paginate_stmt(session, stmt, page=filters.page, limit=filters.limit)
        payload = await serialize_tasks_payload(session, list(tasks), auth)

    return paginated(payload, meta, INBOX_MESSAGES["TASKS_RETRIEVED"])


@router.get("/requests")
async def get_inbox_requests(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    filters: Annotated[InboxRequestFilters, Query()],
):
    user_id = str(auth.user.id)
    stmt = (
        select(WorkflowTask)
        .where(task_visibility_filter(auth), WorkflowTask.itemType == "request")
        .order_by(desc(WorkflowTask.createdAt))
    )
    if filters.direction == "outgoing":
        stmt = stmt.where(WorkflowTask.requesterUserId == user_id)
    elif filters.direction == "incoming":
        stmt = stmt.where(
            or_(WorkflowTask.requesterUserId.is_(None), WorkflowTask.requesterUserId != user_id)
        )
    if filters.status and filters.status != "all":
        stmt = stmt.where(WorkflowTask.status == filters.status)
    if filters.priority and filters.priority != "all":
        stmt = stmt.where(WorkflowTask.priority == filters.priority)
    if filters.query_text and filters.query_text.strip():
        stmt = apply_search_filter(
            WorkflowTask,
            filters.query_text.strip(),
            ["title", "description", "frameworkName", "organizationName"],
            stmt,
        )

    async with session_scope() as session:
        tasks, meta = await paginate_stmt(session, stmt, page=filters.page, limit=filters.limit)
        payload = await serialize_tasks_payload(session, list(tasks), auth)

    return paginated(payload, meta, INBOX_MESSAGES["REQUESTS_RETRIEVED"])


@router.get("/activity")
async def get_inbox_activity(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    query_text: Annotated[str | None, Query(alias="q")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
):
    stmt = select(WorkflowEvent).where(event_visibility_filter(auth)).order_by(desc(WorkflowEvent.createdAt))
    if query_text and query_text.strip():
        stmt = apply_search_filter(
            WorkflowEvent, query_text.strip(), ["title", "description", "remarks"], stmt
        )

    async with session_scope() as session:
        events, meta = await paginate_stmt(session, stmt, page=page, limit=limit)
        _, asgn_map, fw_map, org_map, _ = await load_enrichment_context(session, [], list(events))
        payload = [serialize_event(event, user_role(auth), asgn_map, fw_map, org_map) for event in events]

    return paginated(payload, meta, INBOX_MESSAGES["ACTIVITY_RETRIEVED"])


@router.get("/items")
async def get_inbox_items(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    filters: Annotated[InboxItemFilters, Query()],
):
    if filters.tab == "requests":
        return await get_inbox_requests(
            auth=auth,
            filters=InboxRequestFilters(
                direction=filters.direction,
                status=filters.status,
                priority=filters.priority,
                q=filters.query_text,
                page=filters.page,
                limit=filters.limit,
            ),
        )
    if filters.tab == "activity":
        return await get_inbox_activity(
            auth=auth, query_text=filters.query_text, page=filters.page, limit=filters.limit
        )

    task_stmt = build_inbox_task_stmt(auth, filters.tab, filters.status, filters.priority, filters.query_text)

    if filters.tab == "action-required":
        async with session_scope() as session:
            await sync_expired_subscription_tasks(session, auth)
            tasks, meta = await paginate_stmt(session, task_stmt, page=filters.page, limit=filters.limit)
            payload = await serialize_tasks_payload(session, list(tasks), auth)
        return paginated(payload, meta, INBOX_MESSAGES["ITEMS_RETRIEVED"])

    include_events = (not filters.status or filters.status in {"all", "completed"}) and (
        not filters.priority or filters.priority in {"all", "low"}
    )
    async with session_scope() as session:
        await sync_expired_subscription_tasks(session, auth)
        combined = await fetch_all_tab_combined(
            session,
            auth,
            task_stmt,
            include_events,
            filters.query_text,
            filters.page * filters.limit,
        )

    start = (filters.page - 1) * filters.limit
    meta = build_pagination_meta(total=len(combined), page=filters.page, limit=filters.limit)
    return paginated(combined[start : start + filters.limit], meta, INBOX_MESSAGES["ITEMS_RETRIEVED"])


@router.get("/tasks/{task_id}")
async def get_inbox_task_detail(
    task_id: str,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        task = await session.scalar(
            select(WorkflowTask).where(WorkflowTask.id == task_id, task_visibility_filter(auth))
        )
        if not task:
            return error(INBOX_MESSAGES["TASK_NOT_FOUND"], 404)
        payload = (await serialize_tasks_payload(session, [task], auth))[0]
    return success(payload, INBOX_MESSAGES["TASK_RETRIEVED"])


@router.post("/tasks/{task_id}/start")
async def start_inbox_task(
    task_id: str,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    user_id = str(auth.user.id)
    async with session_scope() as session:
        task = await session.scalar(
            select(WorkflowTask).where(WorkflowTask.id == task_id, task_visibility_filter(auth))
        )
        if not task:
            return error(INBOX_MESSAGES["TASK_NOT_FOUND"], 404)
        if task.status != WORKFLOW_TASK_STATUS_PENDING:
            return error(INBOX_MESSAGES["TASK_INVALID_TRANSITION"], 409)
        transition_task_status(task, WORKFLOW_TASK_STATUS_IN_PROGRESS, actor_user_id=user_id)
        payload = (await serialize_tasks_payload(session, [task], auth))[0]
    return success(payload, INBOX_MESSAGES["TASK_STARTED"])


@router.post("/tasks/{task_id}/dismiss")
async def dismiss_inbox_task(
    task_id: str,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    user_id = str(auth.user.id)
    async with session_scope() as session:
        task = await session.scalar(
            select(WorkflowTask).where(WorkflowTask.id == task_id, task_visibility_filter(auth))
        )
        if not task:
            return error(INBOX_MESSAGES["TASK_NOT_FOUND"], 404)
        if task.taskType not in DISMISSIBLE_TASK_TYPES:
            return error(INBOX_MESSAGES["TASK_NOT_DISMISSIBLE"], 403)
        if task.status not in ACTIVE_WORKFLOW_TASK_STATUSES:
            return error(INBOX_MESSAGES["TASK_INVALID_TRANSITION"], 409)
        transition_task_status(
            task,
            WORKFLOW_TASK_STATUS_CANCELLED,
            actor_user_id=user_id,
            reason="Dismissed by user",
        )
        payload = (await serialize_tasks_payload(session, [task], auth))[0]
    return success(payload, INBOX_MESSAGES["TASK_DISMISSED"])
