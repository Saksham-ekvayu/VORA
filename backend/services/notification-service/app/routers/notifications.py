import asyncio
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.database import session_scope
from vora_shared.models import Notification, User
from vora_shared.query_builder import paginate_stmt
from vora_shared.responses import error, paginated, success
from vora_shared.websockets import authenticate_ws

from app.helpers.notification_helper import (
    NOTIFICATION_EVENT_ROLES,
    NotificationCreate,
    build_notifications_stmt,
    serialize_notifications,
    validate_notification_event,
)
from app.services.connections import notification_connections

router = APIRouter(tags=["notifications"])

__all__ = ["NotificationCreate", "router"]


class NotificationQuery(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)
    page: int | None = Field(default=None, ge=1)
    filter_status: str | None = Field(default=None, alias="filter")
    search: str | None = None
    time_range: str | None = Field(default=None, alias="timeRange")


@router.websocket("/ws")
async def notification_websocket(websocket: WebSocket):
    await websocket.accept()
    try:
        auth_message = await asyncio.wait_for(websocket.receive_json(), timeout=10)
    except (TimeoutError, ValueError, WebSocketDisconnect):
        await websocket.close(code=1008)
        return

    if not isinstance(auth_message, dict) or auth_message.get("type") != "authenticate":
        await websocket.close(code=1008)
        return

    auth = await authenticate_ws(
        websocket,
        auth_message.get("token"),
        auth_message.get("tenantId"),
    )
    if not auth:
        return

    user_id = str(auth.user.id)
    notification_connections.add(user_id, websocket)
    try:
        await websocket.send_json({"type": "notification.sync"})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        notification_connections.remove(user_id, websocket)


def _is_sender_authorized(allowed_sender: str | tuple[str, ...] | None, sender_role: str) -> bool:
    if allowed_sender is None:
        return True
    if isinstance(allowed_sender, (tuple, list, set)):
        return sender_role in allowed_sender
    return sender_role == allowed_sender


async def _find_existing_dedupe_notification(
    session,
    recipient_id: str,
    dedupe_key: str | None,
) -> Notification | None:
    if not dedupe_key:
        return None
    return await session.scalar(
        select(Notification).where(
            Notification.recipientUserId == recipient_id,
            Notification.dedupeKey == dedupe_key,
        )
    )


async def _persist_notification(
    session,
    notification: Notification,
    recipient_id: str,
    dedupe_key: str | None,
) -> tuple[str, bool]:
    existing = await _find_existing_dedupe_notification(session, recipient_id, dedupe_key)
    if existing is not None:
        return str(existing.id), True

    try:
        if dedupe_key and hasattr(session, "begin_nested"):
            async with session.begin_nested():
                session.add(notification)
                await session.flush()
        else:
            session.add(notification)
            await session.flush()
    except IntegrityError:
        existing = await _find_existing_dedupe_notification(session, recipient_id, dedupe_key)
        if existing is not None:
            return str(existing.id), True
        raise
    return str(notification.id), False


@router.post("/internal")
async def create_notification(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    body: Annotated[NotificationCreate, Body()],
):
    role_pair = NOTIFICATION_EVENT_ROLES.get(body.eventType)
    if not role_pair:
        return error(msg.NOTIFICATION_MESSAGES["UNSUPPORTED_NOTIFICATION_EVENT"], 400)
    if not _is_sender_authorized(role_pair[0], auth.user.role):
        return error(msg.NOTIFICATION_MESSAGES["SENDER_NOT_AUTHORIZED_FOR_EVENT"], 403)

    async with session_scope() as session:
        recipient = await session.get(User, body.recipientUserId)
        if not recipient or not recipient.isActive:
            return error(msg.NOTIFICATION_MESSAGES["RECIPIENT_NOT_FOUND_OR_INACTIVE"], 404)

        recipient_id = str(recipient.id)
        validation_error = await validate_notification_event(session, auth.user, recipient, body)
        if validation_error:
            return error(validation_error[0], validation_error[1])

        notification = Notification(
            tenantId=recipient.tenantId,
            recipientUserId=recipient_id,
            eventType=body.eventType,
            title=body.title,
            message=body.message,
            targetPath=body.targetPath,
            dedupeKey=body.dedupeKey,
        )
        notification_id, deduplicated = await _persist_notification(
            session, notification, recipient_id, body.dedupeKey
        )
        if deduplicated:
            return success({"id": notification_id, "deduplicated": True}, "Notification already exists.", 200)

    await notification_connections.notify(recipient_id, notification_id)
    return success({"id": notification_id}, "Notification created.", 201)


@router.get("")
async def get_notifications(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
    query: Annotated[NotificationQuery, Query()],
):
    stmt = build_notifications_stmt(
        str(auth.user.id),
        query.filter_status,
        query.search,
        query.time_range,
    )

    async with session_scope() as session:
        if query.page is not None:
            notifications, meta = await paginate_stmt(session, stmt, page=query.page, limit=query.limit)
            return paginated(
                serialize_notifications(list(notifications)),
                meta,
                "Notifications retrieved.",
            )

        notifications = list((await session.execute(stmt.limit(query.limit))).scalars().all())

    return success(serialize_notifications(notifications), "Notifications retrieved.")


@router.get("/summary-counts")
async def get_notification_summary_counts(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    user_id = str(auth.user.id)
    async with session_scope() as session:
        total_count = await session.scalar(
            select(func.count()).select_from(Notification).where(Notification.recipientUserId == user_id)
        )
        unread_count = await session.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.recipientUserId == user_id,
                Notification.readAt.is_(None),
            )
        )
    total = total_count or 0
    unread = unread_count or 0
    read = max(0, total - unread)
    return success(
        {"total": total, "unread": unread, "read": read},
        "Notification summary counts retrieved.",
    )


@router.get("/unread-count")
async def get_unread_notification_count(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.recipientUserId == str(auth.user.id),
                Notification.readAt.is_(None),
            )
        )

    return success({"count": count or 0}, "Unread notification count retrieved.")


@router.patch("/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        notification = await session.scalar(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.recipientUserId == str(auth.user.id),
            )
        )
        if not notification:
            return error(msg.NOTIFICATION_MESSAGES["NOTIFICATION_NOT_FOUND"], 404)
        if notification.readAt is None:
            notification.readAt = datetime.now(UTC)

    return success({"id": notification_id}, msg.NOTIFICATION_MESSAGES["NOTIFICATION_MARKED_AS_READ"])


@router.patch("/read-all")
async def mark_all_notifications_read(
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        result = await session.execute(
            update(Notification)
            .where(
                Notification.recipientUserId == str(auth.user.id),
                Notification.readAt.is_(None),
            )
            .values(readAt=datetime.now(UTC))
        )

    return success(
        {"markedCount": result.rowcount or 0},
        msg.NOTIFICATION_MESSAGES["ALL_NOTIFICATIONS_MARKED_AS_READ"],
    )


@router.delete("/{notification_id}")
async def delete_notification(
    notification_id: str,
    auth: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        result = await session.execute(
            delete(Notification).where(
                Notification.id == notification_id,
                Notification.recipientUserId == str(auth.user.id),
            )
        )
        if not result.rowcount:
            return error(msg.NOTIFICATION_MESSAGES["NOTIFICATION_NOT_FOUND"], 404)

    return success({"id": notification_id}, msg.NOTIFICATION_MESSAGES["NOTIFICATION_DELETED_SUCCESS"])
