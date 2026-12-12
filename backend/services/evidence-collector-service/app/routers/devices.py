"""Read APIs for the frontend: the machines that report in, their latest result, history and checks.

All under /evidence-collector. Auth: a user's JWT (Authorization: Bearer ...
plus x-tenant-id) or the system API key. An organisation user only ever sees their own organisation's
machines - a machine of another organisation answers 404, exactly as if it did not exist.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared import messages as msg
from vora_shared.auth import authenticate_system_or_user
from vora_shared.database import get_session
from vora_shared.models.endpoint import EndpointInvitation
from vora_shared.query_builder import build_pagination_meta, clamp_limit, clamp_page
from vora_shared.responses import paginated

from app.db.endpoint_store import live_merge_tenants
from app.services.tenant_scope import resolve_it_admin_assignment_ids, tenant_scope

router = APIRouter(tags=["Evidence Collector Devices"])


@dataclass
class EndpointInvitationFilters:
    page: int = Query(default=1, ge=1)
    limit: int = Query(default=10, ge=1)
    search: str | None = Query(default=None)
    send_status: str | None = Query(default=None)


def _build_invitation_queries(
    tenant_id: str | None,
    assigned_merge_ids: set[str] | None,
    search: str | None,
    send_status: str | None,
):
    query = select(EndpointInvitation)
    count_query = select(func.count()).select_from(EndpointInvitation)

    if tenant_id is not None:
        tenant_filter = EndpointInvitation.tenantId == tenant_id
        query = query.where(tenant_filter)
        count_query = count_query.where(tenant_filter)
    if assigned_merge_ids is not None:
        merge_filter = EndpointInvitation.mergeId.in_(assigned_merge_ids)
        query = query.where(merge_filter)
        count_query = count_query.where(merge_filter)

    if search:
        pattern = f"%{search}%"
        search_filter = or_(
            EndpointInvitation.email.ilike(pattern),
            EndpointInvitation.client_name.ilike(pattern),
            EndpointInvitation.platform.ilike(pattern),
            EndpointInvitation.hostname.ilike(pattern),
            EndpointInvitation.device_pk.ilike(pattern),
        )
        query = query.where(search_filter)

    if send_status:
        status_filter = EndpointInvitation.send_status == send_status
        query = query.where(status_filter)
        count_query = count_query.where(status_filter)

    return query, count_query


def _serialize_invitation(item: EndpointInvitation) -> dict[str, Any]:
    return {
        "id": item.id,
        "tenantId": item.tenantId,
        "email": item.email,
        "client_name": item.client_name,
        "platform": item.platform,
        "send_status": item.send_status,
        "send_error": item.send_error,
        "sent_at": item.sent_at,
        "expires_at": item.expires_at,
        "downloaded_at": item.downloaded_at,
        "claimed_at": item.claimed_at,
        "hostname": item.hostname,
        "registered_at": item.registered_at,
        "device_pk": item.device_pk,
    }


@router.get(
    "/endpoint-invitations",
    responses={400: {"description": "Invalid send_status"}},
)
async def get_endpoint_invitations(
    db: Annotated[AsyncSession, Depends(get_session)],
    _auth: Annotated[Any, Depends(authenticate_system_or_user)],
    filters: Annotated[EndpointInvitationFilters, Depends()],
):
    """Get endpoint invitations for the authenticated tenant."""

    page = clamp_page(filters.page)
    limit = clamp_limit(filters.limit)

    if filters.send_status and filters.send_status not in {"sent", "failed"}:
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["SEND_STATUS_INVALID"],
        )

    # Resolve tenant scope from authenticated user/system.
    tenant_id = tenant_scope(_auth, write=False)
    assigned_ids = await resolve_it_admin_assignment_ids(db, _auth)
    if assigned_ids is not None and not assigned_ids:
        return paginated(
            data=[],
            pagination=build_pagination_meta(page=page, limit=limit, total=0),
            message=msg.EVIDENCE_COLLECTOR_MESSAGES["INVITATIONS_RETRIEVED_SUCCESS"],
        )

    assigned_merge_ids = (
        set((await live_merge_tenants(db, assigned_ids)).keys()) if assigned_ids is not None else None
    )

    query, count_query = _build_invitation_queries(
        tenant_id, assigned_merge_ids, filters.search, filters.send_status
    )

    total = int((await db.execute(count_query)).scalar_one())

    result = await db.execute(
        query.order_by(EndpointInvitation.sent_at.desc()).offset((page - 1) * limit).limit(limit)
    )
    invitations: Sequence[EndpointInvitation] = result.scalars().all()

    data = [_serialize_invitation(item) for item in invitations]

    return paginated(
        data=data,
        pagination=build_pagination_meta(
            page=page,
            limit=limit,
            total=total,
        ),
        message=msg.EVIDENCE_COLLECTOR_MESSAGES["INVITATIONS_RETRIEVED_SUCCESS"],
    )
