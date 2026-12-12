"""Which organisation's data a caller of the evidence-collector endpoints may see or change.

The endpoints accept either the system API key (the agents, ops scripts) or a user's JWT:

  system API key / superadmin   unrestricted: every organisation
  org-admin, org-it-admin       their own organisation: read + send/register
  org-auditor, org-expert       their own organisation: read only
  anyone else (global-expert..) no access - they have no organisation

`tenant_scope()` turns the caller into "None = unrestricted" or "this tenant id only", so each
endpoint filters with one value.
"""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared import messages as msg
from vora_shared.models import FrameworkAssignment, FrameworkAssignmentMembership
from vora_shared.roles import (
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_ORG_IT_ADMIN,
    ROLE_SUPERADMIN,
)

_EVIDENCE_OPERATOR_MEMBERSHIPS = {
    ROLE_ORG_IT_ADMIN: "primary_it_admin",
    ROLE_ORG_FRAMEWORK_SPECIALIST: "primary_specialist",
}
_READ_ROLES = {
    ROLE_SUPERADMIN,
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    *_EVIDENCE_OPERATOR_MEMBERSHIPS,
}
_WRITE_ROLES = {ROLE_SUPERADMIN, ROLE_ORG_ADMIN, *_EVIDENCE_OPERATOR_MEMBERSHIPS}


def tenant_scope(auth, *, write: bool = False) -> str | None:
    """None = unrestricted; otherwise the only tenant id the caller may touch."""
    if auth is None:  # the system API key
        return None
    role = auth.user.role
    if role == ROLE_SUPERADMIN:
        return None
    if role not in (_WRITE_ROLES if write else _READ_ROLES) or not auth.tenant_id:
        raise HTTPException(
            status_code=403,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["NO_ACCESS_TO_RESOURCE"],
        )
    return str(auth.tenant_id)


async def resolve_evidence_operator_assignment_ids(db: AsyncSession, auth) -> set[str] | None:
    """Return active assigned framework IDs for either evidence-operator role."""
    if auth is None or auth.user.role not in _EVIDENCE_OPERATOR_MEMBERSHIPS:
        return None
    if not auth.tenant_id:
        return set()
    rows = await db.execute(
        select(FrameworkAssignmentMembership.assignmentId)
        .join(
            FrameworkAssignment,
            FrameworkAssignment.id == FrameworkAssignmentMembership.assignmentId,
        )
        .where(
            FrameworkAssignmentMembership.tenantId == str(auth.tenant_id),
            FrameworkAssignmentMembership.userId == str(auth.user.id),
            FrameworkAssignmentMembership.membershipType == _EVIDENCE_OPERATOR_MEMBERSHIPS[auth.user.role],
            FrameworkAssignmentMembership.status == "active",
            FrameworkAssignment.tenantId == str(auth.tenant_id),
            FrameworkAssignment.status == "assigned",
            FrameworkAssignment.isDeleted.is_(False),
        )
    )
    return {str(aid) for (aid,) in rows.all() if aid}


async def resolve_it_admin_assignment_ids(db: AsyncSession, auth) -> set[str] | None:
    """Backward-compatible alias for the shared evidence-operator scope resolver."""
    return await resolve_evidence_operator_assignment_ids(db, auth)


def frameworks_in_scope(
    frameworks: list[dict],
    scope: str | None,
    assigned_framework_ids: set[str] | None = None,
) -> list[dict]:
    """LIVE frameworks (from get_live_frameworks) the caller may see."""
    scoped = frameworks if scope is None else [f for f in frameworks if f.get("tenant_id") == scope]
    if assigned_framework_ids is not None:
        scoped = [f for f in scoped if str(f.get("assigned_framework_id") or "") in assigned_framework_ids]
    return scoped


def resolve_send_tenant(
    scope: str | None, requested: str | None, merge_id: str | None, merge_tenants: dict[str, str]
) -> str | None:
    """The organisation an invitation belongs to, or an HTTPException if the caller may not.

    merge_tenants maps each LIVE framework's merge id to its tenant id (live_merge_tenants).
    """
    merge_tenant = merge_tenants.get(merge_id) if merge_id else None

    if scope is not None:  # an organisation user: only ever their own organisation
        if requested and requested != scope:
            raise HTTPException(
                status_code=403,
                detail=msg.EVIDENCE_COLLECTOR_MESSAGES["TENANT_NOT_YOUR_ORGANIZATION"],
            )
        if merge_id and merge_tenant != scope:
            raise HTTPException(
                status_code=403,
                detail=msg.EVIDENCE_COLLECTOR_MESSAGES["MERGE_ID_NOT_LIVE_FRAMEWORK"],
            )
        return scope

    if requested and merge_tenant and requested != merge_tenant:
        raise HTTPException(
            status_code=400,
            detail=msg.EVIDENCE_COLLECTOR_MESSAGES["TENANT_DOES_NOT_MATCH_MERGE_ID"],
        )
    return requested or merge_tenant
