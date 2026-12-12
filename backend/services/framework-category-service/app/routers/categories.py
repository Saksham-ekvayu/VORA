import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Path, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.database import session_scope
from vora_shared.ids import is_valid_id
from vora_shared.models import FrameworkCategory, User
from vora_shared.notifications import NotificationContent, schedule_notifications
from vora_shared.responses import error, paginated, success
from vora_shared.roles import ROLE_GLOBAL_EXPERT

from app.helpers.category_delete_helper import (
    build_dependency_conflict_reasons,
    check_category_dependencies,
)
from app.helpers.category_helpers import (
    create_category_record,
    delete_category_record,
    get_category_page,
    get_formatted_category,
    get_paginated_category_message,
    toggle_category_status_record,
    update_category_record,
)
from app.helpers.helpers import code_exists
from app.validations.validation import (
    FieldError,
    validate_create_category,
    validate_update_category,
)

router = APIRouter(tags=["framework-categories"])
logger = logging.getLogger(__name__)


@router.post("")
async def create_framework_category(
    request: Request,
    background_tasks: BackgroundTasks,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    body: Annotated[dict | None, Body()] = None,
):
    if body is None:
        body = {}
    logger.info(
        "[CREATE-CATEGORY] Request started | user_id=%s | name=%s | code=%s",
        auth.user.id,
        body.get("frameworkCategoryName"),
        body.get("code"),
    )
    try:
        fields = validate_create_category(body)
    except FieldError as exc:
        logger.warning("[CREATE-CATEGORY] Validation failed | field=%s | reason=%s", exc.field, exc.message)
        return error(exc.message, 400, exc.field, exc.value)

    if await code_exists(fields["code"]):
        logger.warning("[CREATE-CATEGORY] Code already exists | code=%s", fields["code"])
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_CODE_EXISTS"], 400, "code")

    category_id = await create_category_record(fields, str(auth.user.id))
    try:
        async with session_scope() as session:
            global_expert_ids = (
                (
                    await session.execute(
                        select(User.id).where(
                            User.role == ROLE_GLOBAL_EXPERT,
                            User.isActive.is_(True),
                        )
                    )
                )
                .scalars()
                .all()
            )
    except SQLAlchemyError:
        logger.exception(
            "[CREATE-CATEGORY] Could not resolve notification recipients | category_id=%s", category_id
        )
        global_expert_ids = []

    schedule_notifications(
        background_tasks,
        request,
        (str(expert_id) for expert_id in global_expert_ids),
        NotificationContent(
            event_type="framework_category.created",
            title="New framework category available",
            message=f"A new framework category, {fields['frameworkCategoryName']}, has been created.",
        ),
    )

    logger.info(
        "[CREATE-CATEGORY] Created | category_id=%s | code=%s | user_id=%s",
        category_id,
        fields["code"],
        auth.user.id,
    )
    return success({"id": category_id}, msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_CREATED"], 201)


@router.get("")
async def get_all_framework_categories(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    page: Annotated[int | None, Query()] = None,
    limit: Annotated[int | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    is_active: Annotated[str | None, Query(alias="isActive")] = None,
):
    logger.info(
        "[GET-CATEGORIES] Request started | user_id=%s | page=%s | limit=%s | is_active=%s",
        auth.user.id,
        page,
        limit,
        is_active,
    )
    async with session_scope() as session:
        data, pagination = await get_category_page(session, page, limit, search, is_active)

    message = get_paginated_category_message(data, search, is_active)

    logger.info(
        "[GET-CATEGORIES] Retrieved | count=%s | total=%s | user_id=%s",
        len(data),
        pagination["totalItems"],
        auth.user.id,
    )
    return paginated(data, pagination, message)


@router.get("/{id}")
async def get_framework_category_by_id(
    item_id: Annotated[str, Path(alias="id")],
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info("[GET-CATEGORY] Request started | user_id=%s | category_id=%s", auth.user.id, item_id)
    if not is_valid_id(item_id):
        logger.warning("[GET-CATEGORY] Invalid ID | category_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"], 404)

    category = await get_formatted_category(item_id)
    if not category:
        logger.warning("[GET-CATEGORY] Not found | category_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"], 404)

    logger.info("[GET-CATEGORY] Retrieved | category_id=%s | user_id=%s", item_id, auth.user.id)
    return success(
        {"category": category},
        msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_SUCCESS"],
    )


@router.put("/{id}")
async def update_framework_category(
    item_id: Annotated[str, Path(alias="id")],
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    body: Annotated[dict | None, Body()] = None,
):
    if body is None:
        body = {}
    logger.info("[PUT-CATEGORY] Request started | user_id=%s | category_id=%s", auth.user.id, item_id)
    try:
        fields = validate_update_category(body)
    except FieldError as exc:
        logger.warning("[PUT-CATEGORY] Validation failed | field=%s | reason=%s", exc.field, exc.message)
        return error(exc.message, 400, exc.field, exc.value)

    if not is_valid_id(item_id):
        logger.warning("[PUT-CATEGORY] Invalid ID | category_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"], 404)

    async with session_scope() as session:
        category = await session.get(FrameworkCategory, item_id)
        if not category:
            logger.warning("[PUT-CATEGORY] Not found | category_id=%s", item_id)
            return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"], 404)

        category_id = await update_category_record(session, category, fields, str(auth.user.id))
        if category_id is None:
            logger.warning("[PUT-CATEGORY] Code already exists | code=%s", fields.get("code"))
            return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_CODE_EXISTS"], 400, "code")

    logger.info(
        "[PUT-CATEGORY] Updated | category_id=%s | code=%s | user_id=%s", item_id, category.code, auth.user.id
    )
    return success({"id": category_id}, msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_UPDATED"])


_CATEGORY_DEPENDENCY_LABELS = [
    ("frameworks", "industry framework", ""),
    ("deployment_frameworks", "deployed framework", ""),
    ("assignments", "organization framework assignment", ""),
    ("access_records", "global expert access permission", ""),
]


async def _check_category_dependency_block(
    session, category: FrameworkCategory, message_key: str, log_prefix: str
):
    """Return an error response if the category has linked records, otherwise None."""
    dependencies = await check_category_dependencies(session, str(category.id), category.code)
    conflict_reasons = build_dependency_conflict_reasons(dependencies, _CATEGORY_DEPENDENCY_LABELS)
    if not conflict_reasons:
        return None
    reasons_text = ", ".join(conflict_reasons)
    user_friendly_msg = msg.format_message(
        msg.FRAMEWORK_CATEGORY_MESSAGES[message_key],
        reasons=reasons_text,
    )
    logger.warning(
        "[%s] Blocked due to dependencies | category_id=%s | reasons=%s",
        log_prefix,
        category.id,
        reasons_text,
    )
    return error(user_friendly_msg, 400)


@router.patch("/{id}/toggle-status")
async def toggle_framework_category_status(
    item_id: Annotated[str, Path(alias="id")],
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info("[PATCH-CATEGORY-STATUS] Toggle request | user_id=%s | category_id=%s", auth.user.id, item_id)
    if not is_valid_id(item_id):
        logger.warning("[PATCH-CATEGORY-STATUS] Invalid ID | category_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"], 404)

    async with session_scope() as session:
        category = await session.get(FrameworkCategory, item_id)
        if not category:
            logger.warning("[PATCH-CATEGORY-STATUS] Not found | category_id=%s", item_id)
            return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"], 404)

        if category.isActive:
            blocked = await _check_category_dependency_block(
                session,
                category,
                "CANNOT_DEACTIVATE_CATEGORY_HAS_DEPENDENCIES",
                "PATCH-CATEGORY-STATUS",
            )
            if blocked:
                return blocked

        result, action = await toggle_category_status_record(category, str(auth.user.id))

    logger.info(
        "[PATCH-CATEGORY-STATUS] %s | category_id=%s | status=%s | user_id=%s",
        action.upper(),
        item_id,
        result["isActive"],
        auth.user.id,
    )
    return success(
        result,
        msg.format_message(
            msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_STATUS_CHANGED"], action=action
        ),
    )


@router.delete("/{id}")
async def delete_framework_category(
    item_id: Annotated[str, Path(alias="id")],
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info("[DELETE-CATEGORY] Request started | user_id=%s | category_id=%s", auth.user.id, item_id)
    if not is_valid_id(item_id):
        logger.warning("[DELETE-CATEGORY] Invalid ID | category_id=%s", item_id)
        return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"], 404)

    async with session_scope() as session:
        category = await session.get(FrameworkCategory, item_id)
        if not category:
            logger.warning("[DELETE-CATEGORY] Not found | category_id=%s", item_id)
            return error(msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_NOT_FOUND"], 404)

        blocked = await _check_category_dependency_block(
            session,
            category,
            "CANNOT_DELETE_CATEGORY_HAS_DEPENDENCIES",
            "DELETE-CATEGORY",
        )
        if blocked:
            return blocked

        await delete_category_record(session, category)

    success_message = msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORY_DELETED"]
    logger.info("[DELETE-CATEGORY] Deleted | category_id=%s | user_id=%s", item_id, auth.user.id)
    return success(
        {"id": str(item_id)},
        success_message,
    )
