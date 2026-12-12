import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Path, Query, Request
from pydantic import BaseModel, Field
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.database import session_scope
from vora_shared.ids import is_valid_id
from vora_shared.models import FrameworkAccess, FrameworkCategory, User
from vora_shared.notifications import NotificationContent, schedule_notification, schedule_notifications
from vora_shared.responses import error, paginated, success

from app.helpers.access_read_helpers import batch_format_access_records as _batch_format
from app.helpers.access_read_helpers import build_request_access_response as _build_request_access_response
from app.helpers.access_read_helpers import get_access_list_message as _get_access_list_message
from app.helpers.access_read_helpers import (
    get_access_page,
    get_my_access_page,
    get_user_access_page,
)
from app.helpers.access_read_helpers import validate_access_status as _validate_status
from app.helpers.access_read_helpers import validate_expert_id as _validate_expert_id
from app.helpers.access_workflow_helper import (
    assign_access_to_categories,
    record_access_assigned_workflow,
    record_access_decision_workflow,
    record_access_request_workflow,
    record_access_revoked_workflow,
    request_category_access_by_id,
    revoke_access_record,
    update_pending_access,
)
from app.helpers.category_delete_helper import (
    build_dependency_conflict_reasons,
    check_access_dependencies,
)
from app.validations.validation import FieldError, validate_assign_access

router = APIRouter(tags=["framework-access"])
logger = logging.getLogger(__name__)

_ACCESS_DEPENDENCY_LABELS = [
    ("frameworks", "industry framework", " uploaded in this category"),
    ("assigned_reviews", "assigned package review", " in this category"),
]


class FrameworkAccessListQuery(BaseModel):
    page: int | None = None
    limit: int | None = None
    status: str = "all"
    expert_id: str | None = Field(default=None, alias="expertId")
    framework_code: str | None = Field(default=None, alias="frameworkCode")
    search: str | None = None
    sort_by: str | None = Field(default=None, alias="sortBy")
    sort_order: str | None = Field(default=None, alias="sortOrder")


class UserFrameworkAccessQuery(BaseModel):
    page: int | None = None
    limit: int | None = None
    status: str | None = None
    search: str | None = None
    sort_by: str | None = Field(default=None, alias="sortBy")
    sort_order: str | None = Field(default=None, alias="sortOrder")


class MyFrameworkAccessQuery(BaseModel):
    page: int = 1
    limit: int = 10
    status: str | None = None
    framework_category_id: str | None = None
    search: str | None = None
    sort_by: str | None = None
    sort_order: str | None = None


@router.get("", dependencies=[Depends(authenticate)])
async def get_framework_access_list(
    query: Annotated[FrameworkAccessListQuery, Query()],
):
    # Validate parameters
    is_valid, error_msg = _validate_status(query.status)
    if not is_valid:
        return error(error_msg, 400)

    is_valid, error_msg = _validate_expert_id(query.expert_id)
    if not is_valid:
        return error(error_msg, 400)

    async with session_scope() as session:
        documents, pagination = await get_access_page(
            session,
            query.status,
            query.expert_id,
            query.framework_code,
            query.search,
            query.sort_by,
            query.sort_order,
            query.page,
            query.limit,
        )

    data = await _batch_format(documents)
    message = _get_access_list_message(
        data, query.search, query.status, query.expert_id, query.framework_code
    )

    return paginated(data, pagination, message)


@router.get("/user/{user_id}", dependencies=[Depends(authenticate)])
async def get_framework_access_by_user_id(
    user_id: str,
    query: Annotated[UserFrameworkAccessQuery, Query()],
):
    if not is_valid_id(user_id):
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["EXPERT_NOT_FOUND"], 404)

    is_valid, error_message = _validate_status(query.status or "all")
    if not is_valid:
        return error(error_message, 400)

    async with session_scope() as session:
        expert = await session.get(User, user_id)
        if not expert:
            return error(msg.FRAMEWORK_CATEGORY_MESSAGES["EXPERT_NOT_FOUND"], 404)
        documents, pagination = await get_user_access_page(
            session,
            user_id,
            query.status,
            query.search,
            query.sort_by,
            query.sort_order,
            query.page,
            query.limit,
        )

    data = await _batch_format(documents)
    message = (
        msg.FRAMEWORK_CATEGORY_MESSAGES["NO_ACCESS_EXPERT"]
        if not data
        else msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_SUCCESS"]
    )

    return paginated(data, pagination, message)


@router.post("/{framework_category_id}/request")
async def request_framework_access(
    framework_category_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info(
        "[REQUEST-ACCESS] Request started | user_id=%s | category_id=%s", ctx.user.id, framework_category_id
    )
    user = ctx.user

    async with session_scope() as session:
        access_request, request_error, status_code, outcome = await request_category_access_by_id(
            session, str(user.id), framework_category_id
        )
        if request_error:
            if request_error == msg.FRAMEWORK_CATEGORY_MESSAGES["ALREADY_HAS_ACCESS"]:
                logger.warning(
                    "[REQUEST-ACCESS] Already has access | user_id=%s | category_id=%s",
                    user.id,
                    framework_category_id,
                )
            else:
                logger.warning(
                    "[REQUEST-ACCESS] Request rejected | user_id=%s | category_id=%s",
                    user.id,
                    framework_category_id,
                )
            return error(request_error, status_code)

        category = await session.get(FrameworkCategory, framework_category_id)
        category_name = category.frameworkCategoryName if category else None
        if outcome == "resubmitted":
            logger.info(
                "[REQUEST-ACCESS] Resubmitted | user_id=%s | category_id=%s | old_status=%s",
                user.id,
                framework_category_id,
                access_request.status,
            )
        else:
            logger.info(
                "[REQUEST-ACCESS] New request created | user_id=%s | category_id=%s",
                user.id,
                framework_category_id,
            )

    superadmin_ids = await record_access_request_workflow(str(access_request.id), category_name, user)

    if category_name:
        schedule_notifications(
            background_tasks,
            request,
            (str(superadmin_id) for superadmin_id in superadmin_ids),
            NotificationContent(
                event_type="framework_category.access.requested",
                title="Framework category access requested",
                message=f"{user.name} requested access to {category_name}.",
            ),
        )

    return success(
        _build_request_access_response(access_request),
        msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_ASSIGNED"],
    )


@router.get("/my-access")
async def get_my_framework_access(
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    query: Annotated[MyFrameworkAccessQuery, Query()],
):
    async with session_scope() as session:
        data, pagination, message = await get_my_access_page(
            session,
            str(ctx.user.id),
            query.status,
            query.framework_category_id,
            query.search,
            query.sort_by,
            query.sort_order,
            query.page,
            query.limit,
        )
    return paginated(data, pagination, message)


@router.get("/{id}")
async def get_framework_access_by_id(
    item_id: Annotated[str, Path(alias="id")],
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info("[GET-ACCESS] Request started | user_id=%s | access_id=%s", auth.user.id, item_id)
    if not is_valid_id(item_id):
        logger.warning("[GET-ACCESS] Invalid ID | access_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_NOT_FOUND"], 404)

    async with session_scope() as session:
        record = await session.get(FrameworkAccess, item_id)
        if not record:
            logger.warning("[GET-ACCESS] Not found | access_id=%s", item_id)
            return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_NOT_FOUND"], 404)

    formatted = (await _batch_format([record]))[0]
    logger.info(
        "[GET-ACCESS] Retrieved | access_id=%s | status=%s | user_id=%s", item_id, record.status, auth.user.id
    )
    return success(formatted, msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_RECORD_SUCCESS"])


@router.post("/assign")
async def assign_framework_access(
    request: Request,
    background_tasks: BackgroundTasks,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    body: Annotated[dict | None, Body()] = None,
):
    if body is None:
        body = {}
    try:
        expert_id_raw, framework_category_ids_raw = validate_assign_access(body)  # type: ignore
    except FieldError as exc:
        return error(exc.message, 400)

    async with session_scope() as session:
        response_data, success_message, error_message, status_code = await assign_access_to_categories(
            session,
            expert_id_raw,
            framework_category_ids_raw,
            str(auth.user.id),
            datetime.now(UTC),
        )
    if error_message:
        return error(error_message, status_code)
    assigned_categories = [result for result in response_data["results"] if result["status"] == "assigned"]
    await record_access_assigned_workflow(assigned_categories, expert_id_raw, auth.user)
    for category in assigned_categories:
        schedule_notification(
            background_tasks,
            request,
            expert_id_raw,
            NotificationContent(
                event_type="framework_category.access.granted",
                title="Framework category access granted",
                message=f"You have been granted access to {category['frameworkCategoryName']}.",
            ),
        )
    return success(response_data, success_message)


@router.put("/approve/{id}")
async def approve_framework_access(
    item_id: Annotated[str, Path(alias="id")],
    request: Request,
    background_tasks: BackgroundTasks,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info("[APPROVE-ACCESS] Request started | user_id=%s | access_id=%s", auth.user.id, item_id)
    if not is_valid_id(item_id):
        logger.warning("[APPROVE-ACCESS] Invalid ID | access_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_REQUEST_NOT_FOUND"], 404)

    async with session_scope() as session:
        record, failure = await update_pending_access(
            session, item_id, "approve", str(auth.user.id), datetime.now(UTC)
        )
        category = (
            await session.get(FrameworkCategory, record.frameworkCategoryId)
            if record and not failure
            else None
        )
        if record and not failure:
            await record_access_decision_workflow(session, record, category, "approve", auth.user)
    if failure == "not_found":
        logger.warning("[APPROVE-ACCESS] Not found | access_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_REQUEST_NOT_FOUND"], 404)
    if failure:
        logger.warning("[APPROVE-ACCESS] Not pending | access_id=%s | status=%s", item_id, record.status)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["ACCESS_ALREADY_PROCESSED"], 400)

    logger.info(
        "[APPROVE-ACCESS] Approved | access_id=%s | expert_id=%s | by=%s",
        item_id,
        record.expertId,
        auth.user.id,
    )
    schedule_notification(
        background_tasks,
        request,
        str(record.expertId),
        NotificationContent(
            event_type="framework_category.access.approved",
            title="Framework category access approved",
            message=f"Your request for {category.frameworkCategoryName if category else record.frameworkCode} has been approved.",
        ),
    )
    return success({"id": str(record.id)}, msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_APPROVED"])


@router.put("/reject/{id}")
async def reject_framework_access(
    item_id: Annotated[str, Path(alias="id")],
    request: Request,
    background_tasks: BackgroundTasks,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info("[REJECT-ACCESS] Request started | user_id=%s | access_id=%s", auth.user.id, item_id)
    if not is_valid_id(item_id):
        logger.warning("[REJECT-ACCESS] Invalid ID | access_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_REQUEST_NOT_FOUND"], 404)

    async with session_scope() as session:
        record, failure = await update_pending_access(
            session, item_id, "reject", str(auth.user.id), datetime.now(UTC)
        )
        category = (
            await session.get(FrameworkCategory, record.frameworkCategoryId)
            if record and not failure
            else None
        )
        if record and not failure:
            await record_access_decision_workflow(session, record, category, "reject", auth.user)
    if failure == "not_found":
        logger.warning("[REJECT-ACCESS] Not found | access_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_REQUEST_NOT_FOUND"], 404)
    if failure:
        logger.warning("[REJECT-ACCESS] Not pending | access_id=%s | status=%s", item_id, record.status)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["ACCESS_ALREADY_PROCESSED"], 400)

    logger.info(
        "[REJECT-ACCESS] Rejected | access_id=%s | expert_id=%s | by=%s",
        item_id,
        record.expertId,
        auth.user.id,
    )
    schedule_notification(
        background_tasks,
        request,
        str(record.expertId),
        NotificationContent(
            event_type="framework_category.access.rejected",
            title="Framework category access rejected",
            message=f"Your request for {category.frameworkCategoryName if category else record.frameworkCode} has been rejected.",
        ),
    )
    return success({"id": str(record.id)}, msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_REJECTED"])


@router.put("/revoke/{expert_id}/{framework_category_id}")
async def revoke_framework_access(
    expert_id: str,
    framework_category_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info(
        "[REVOKE-ACCESS] Request started | user_id=%s | expert_id=%s | category_id=%s",
        auth.user.id,
        expert_id,
        framework_category_id,
    )
    if not is_valid_id(expert_id):
        logger.warning("[REVOKE-ACCESS] Invalid expert ID | expert_id=%s", expert_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["EXPERT_NOT_FOUND"], 404)
    if not is_valid_id(framework_category_id):
        logger.warning("[REVOKE-ACCESS] Invalid category ID | category_id=%s", framework_category_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"], 404)

    async with session_scope() as session:
        record, failure = await revoke_access_record(
            session, expert_id, framework_category_id, str(auth.user.id), datetime.now(UTC)
        )
        category = (
            await session.get(FrameworkCategory, framework_category_id) if record and not failure else None
        )
        if record and not failure:
            await record_access_revoked_workflow(session, record, framework_category_id, category, auth.user)
    if failure:
        message, status_code, reason = failure
        logger.warning("[REVOKE-ACCESS] Revoke rejected | expert_id=%s | reason=%s", expert_id, reason)
        return error(message, status_code)

    logger.info(
        "[REVOKE-ACCESS] Revoked | expert_id=%s | category_id=%s | by=%s",
        expert_id,
        framework_category_id,
        auth.user.id,
    )
    schedule_notification(
        background_tasks,
        request,
        expert_id,
        NotificationContent(
            event_type="framework_category.access.revoked",
            title="Framework category access revoked",
            message=f"Your access to {category.frameworkCategoryName if category else record.frameworkCode} has been revoked.",
        ),
    )
    result = {
        "id": str(record.id),
        "expertId": str(record.expertId),
        "frameworkCode": record.frameworkCode,
        "status": record.status,
    }
    return success(result, msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_REVOKED"])


@router.delete("/{id}")
async def delete_framework_access(
    item_id: Annotated[str, Path(alias="id")],
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info("[DELETE-ACCESS] Request started | user_id=%s | access_id=%s", auth.user.id, item_id)
    if not is_valid_id(item_id):
        logger.warning("[DELETE-ACCESS] Invalid ID | access_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_NOT_FOUND"], 404)

    async with session_scope() as session:
        record = await session.get(FrameworkAccess, item_id)
        if not record:
            logger.warning("[DELETE-ACCESS] Not found | access_id=%s", item_id)
            return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_NOT_FOUND"], 404)

        if record.status in ("approved", "pending"):
            logger.warning("[DELETE-ACCESS] Attempted to delete unrevoked record | status=%s", record.status)
            return error(msg.FRAMEWORK_CATEGORY_MESSAGES["CANNOT_DELETE_ACTIVE_ACCESS"], 400)

        dependencies = await check_access_dependencies(
            session,
            expert_id=str(record.expertId),
            category_id=str(record.frameworkCategoryId),
        )
        conflict_reasons = build_dependency_conflict_reasons(dependencies, _ACCESS_DEPENDENCY_LABELS)

        if conflict_reasons:
            reasons_text = ", ".join(conflict_reasons)
            user_friendly_msg = msg.format_message(
                msg.FRAMEWORK_CATEGORY_MESSAGES["CANNOT_DELETE_ACCESS_HAS_DEPENDENCIES"],
                reasons=reasons_text,
            )
            logger.warning(
                "[DELETE-ACCESS] Blocked due to dependencies | access_id=%s | reasons=%s",
                item_id,
                reasons_text,
            )
            return error(user_friendly_msg, 400)

        await session.delete(record)
        logger.info(
            "[DELETE-ACCESS] Access record deleted | access_id=%s | user_id=%s", item_id, auth.user.id
        )
        return success({"id": item_id}, msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_DELETED"])
