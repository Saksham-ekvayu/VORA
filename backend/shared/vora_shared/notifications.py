import logging
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, TypedDict, Unpack

import httpx
from fastapi import BackgroundTasks, Request
from sqlalchemy import select
from vora_shared.config import get_settings
from vora_shared.models.user import User
from vora_shared.roles import ROLE_ORG_ADMIN

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class NotificationContent:
    """Notification event metadata and message payload."""

    event_type: str
    title: str
    message: str
    target_path: str | None = None
    entity_id: str | None = None
    dedupe_key: str | None = None


class NotificationOptions(TypedDict, total=False):
    """Optional delivery headers for scheduled notifications."""

    token: str | None
    tenant_id: str | None


class AdminNotificationOptions(TypedDict, total=False):
    """Optional delivery headers and filters for org-admin notifications."""

    token: str | None
    exclude_user_id: str | None


def schedule_notification(
    background_tasks: BackgroundTasks,
    request: Request | None,
    recipient_user_id: str,
    content: NotificationContent,
    **options: Unpack[NotificationOptions],
) -> None:
    headers = {}
    token = options.get("token")
    tenant_id = options.get("tenant_id")
    if token:
        headers["Authorization"] = f"Bearer {token}" if not token.startswith("Bearer ") else token
    elif request and (authorization := request.headers.get("authorization")):
        headers["Authorization"] = authorization

    if tenant_id:
        headers["X-TENANT-ID"] = tenant_id
    elif request and (req_tenant := request.headers.get("x-tenant-id")):
        headers["X-TENANT-ID"] = req_tenant

    gateway_url = get_settings().gateway_url.rstrip("/")
    payload: dict[str, Any] = {
        "recipientUserId": recipient_user_id,
        "eventType": content.event_type,
        "title": content.title,
        "message": content.message,
        "targetPath": content.target_path,
        "entityId": content.entity_id,
    }
    if content.dedupe_key:
        payload["dedupeKey"] = content.dedupe_key
    background_tasks.add_task(_deliver_notification, gateway_url, headers, payload)


def schedule_notifications(
    background_tasks: BackgroundTasks,
    request: Request | None,
    recipient_user_ids: Iterable[str],
    content: NotificationContent,
    **options: Unpack[NotificationOptions],
) -> None:
    for recipient_user_id in dict.fromkeys(recipient_user_ids):
        schedule_notification(
            background_tasks,
            request,
            recipient_user_id,
            content,
            **options,
        )


async def _deliver_notification(gateway_url: str, headers: dict[str, str], payload: dict[str, Any]) -> None:
    event_type = payload["eventType"]
    recipient_user_id = payload["recipientUserId"]

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                f"{gateway_url}/api/notifications/internal",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
    except (httpx.RequestError, httpx.HTTPStatusError):
        logger.exception(
            "Could not deliver notification | recipient_id=%s | event_type=%s",
            recipient_user_id,
            event_type,
        )


async def notify_org_admins(
    session,
    background_tasks: BackgroundTasks,
    request: Request | None,
    tenant_id: str,
    content: NotificationContent,
    **options: Unpack[AdminNotificationOptions],
) -> None:
    """Finds all active org admins in a tenant and schedules notifications for them."""
    if not tenant_id:
        return

    stmt = select(User.id).where(
        User.tenantId == tenant_id,
        User.role == ROLE_ORG_ADMIN,
        User.isActive.is_(True),
    )
    if exclude_user_id := options.get("exclude_user_id"):
        stmt = stmt.where(User.id != exclude_user_id)

    admin_ids = [str(uid) for uid in (await session.execute(stmt)).scalars().all()]
    if admin_ids:
        schedule_notifications(
            background_tasks,
            request,
            admin_ids,
            content,
            token=options.get("token"),
            tenant_id=tenant_id,
        )
