"""Enrollment tokens: how a machine that was mailed the installer proves which organisation it
belongs to, without anyone matching hostnames by hand.

  1. Sending an invitation mints a random token and stores only its SHA-256 (endpoint_invitations).
  2. The email link is  .../bootstrap-download?t=<token>  - the download is served as
     SecurityAgentSetup-<token>.exe, so the installer can read the token from its own file name.
  3. The installer passes it to the collector, which sends it as the X-Enroll-Token header with
     every report.
  4. resolve_enrollment() turns that header into the invitation (organisation + optional control);
     auto_register_points() claims the deployment point(s) the machine's evidence goes to - what
     /complete-registration used to do by hand.

A token binds to the FIRST machine that reports with it; a different machine using the same token
is ignored (it can't join the organisation), and an unclaimed token expires after ENROLL_TOKEN_DAYS.
"""

import hashlib
import logging
import os
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared.models import EndpointDevice, EndpointInvitation

from app.db.queries import get_framework_merge, get_live_frameworks, register_remote_agent_deployment_point
from app.pipeline.helpers import first_empty_slot

logger = logging.getLogger(__name__)

TOKEN_TTL = timedelta(days=int(os.getenv("ENROLL_TOKEN_DAYS", "30")))
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")  # what secrets.token_urlsafe produces


def new_token() -> str:
    return secrets.token_urlsafe(18)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def valid_token_format(token: str | None) -> bool:
    return isinstance(token, str) and bool(_TOKEN_RE.match(token))


@dataclass(frozen=True)
class Enrollment:
    invitation_id: str
    email: str
    tenant_id: str | None
    merge_id: str | None
    section_id: str | None
    control_id: str | None
    first_claim: bool  # True until a machine has reported with this token


async def find_invitation_by_token(db: AsyncSession, token: str | None) -> EndpointInvitation | None:
    if token is None or not valid_token_format(token):
        return None
    return (
        await db.execute(select(EndpointInvitation).where(EndpointInvitation.token_hash == hash_token(token)))
    ).scalar_one_or_none()


async def resolve_enrollment(db: AsyncSession, token: str | None, payload: dict) -> Enrollment | None:
    """The invitation this push belongs to, or None (no/unknown/expired/already-used token)."""
    if not isinstance(token, str) or not token:
        return None  # no token = the machine is registered the old, manual way
    invitation = await find_invitation_by_token(db, token)
    if invitation is None or invitation.send_status != "sent":
        logger.warning("Report for '%s' carried an unknown enrollment token", payload.get("hostname"))
        return None

    raw_device = payload.get("device")
    device_block = raw_device if isinstance(raw_device, dict) else {}
    hostname = payload["hostname"]
    device_id = device_block.get("device_id") or hostname

    if invitation.device_pk is not None:
        claimed = await db.get(EndpointDevice, invitation.device_pk)
        # Same machine = same device id (or the hostname-identified row of an older agent that has
        # just been upgraded to report a real device id).
        same = (
            claimed is None
            or claimed.device_id == device_id
            or (claimed.device_id == claimed.hostname == hostname)
        )
        if not same:
            logger.warning(
                "Enrollment token of %s was already used by another machine; '%s' is not enrolled",
                invitation.email,
                hostname,
            )
            return None
        first_claim = claimed is None
    else:
        if invitation.expires_at is not None and datetime.now(UTC) > invitation.expires_at:
            logger.warning(
                "Enrollment token of %s has expired; '%s' is not enrolled", invitation.email, hostname
            )
            return None
        first_claim = True

    return Enrollment(
        invitation_id=str(invitation.id),
        email=invitation.email,
        tenant_id=invitation.tenantId,
        merge_id=getattr(invitation, "merge_id", None),
        section_id=getattr(invitation, "section_id", None),
        control_id=getattr(invitation, "control_id", None),
        first_claim=first_claim,
    )


async def _filter_candidate_frameworks(
    db: AsyncSession, enrollment: Enrollment, bound_framework_ids: set[str]
) -> list[dict]:
    frameworks = [
        f
        for f in await get_live_frameworks(db)
        if f.get("merge_document") and f["framework_id"] not in bound_framework_ids
    ]
    if enrollment.tenant_id:
        frameworks = [f for f in frameworks if f["tenant_id"] == enrollment.tenant_id]
    elif not enrollment.merge_id:
        return []
    if enrollment.merge_id:
        frameworks = [f for f in frameworks if f["merge_document"] == enrollment.merge_id]
    return frameworks


async def _resolve_target_slot(
    db: AsyncSession, enrollment: Enrollment, framework: dict, hostname: str
) -> tuple[str, str] | None:
    if enrollment.section_id and enrollment.control_id:
        return str(enrollment.section_id), str(enrollment.control_id)
    merge = await get_framework_merge(db, framework["merge_document"])
    slot = first_empty_slot(merge["controls"]) if merge else None
    if slot is None:
        logger.warning("Framework '%s' has no free slot for '%s'", framework["framework_name"], hostname)
    return slot


async def auto_register_points(
    db: AsyncSession, enrollment: Enrollment, hostname: str, bound_framework_ids: set[str]
) -> tuple[list[dict], list[dict]]:
    """Claims the deployment point(s) for a newly enrolled machine."""
    frameworks = await _filter_candidate_frameworks(db, enrollment, bound_framework_ids)
    registered: list[dict] = []
    skipped: list[dict] = []
    for framework in frameworks:
        slot = await _resolve_target_slot(db, enrollment, framework, hostname)
        if slot is None:
            skipped.append({"framework": framework["framework_name"], "reason": "no free slot"})
            continue
        section_id, control_id = slot
        point = await register_remote_agent_deployment_point(
            db=db,
            merge_id=framework["merge_document"],
            section_id=section_id,
            control_id=control_id,
            hostname=hostname,
        )
        if point:
            registered.append(
                {
                    "framework": framework["framework_name"],
                    "section_id": section_id,
                    "control_id": control_id,
                    "deployment_point_id": point.get("id"),
                }
            )
        else:
            logger.warning(
                "No free slot for '%s' in framework '%s' (control %s)",
                hostname,
                framework["framework_name"],
                control_id,
            )
            skipped.append({"framework": framework["framework_name"], "reason": "control has no free slot"})
    return registered, skipped


async def note_download(
    db: AsyncSession,
    token: str | None,
    platform: str = "windows",
) -> bool:
    """Record the installer-link access and the selected platform."""
    allowed_platforms = {"windows", "linux", "macos"}
    selected_platform = platform.strip().lower()

    if selected_platform not in allowed_platforms:
        return False

    invitation = await find_invitation_by_token(db, token)

    if invitation is None or invitation.send_status != "sent":
        return False

    if (
        invitation.device_pk is None
        and invitation.expires_at is not None
        and datetime.now(UTC) > invitation.expires_at
    ):
        return False

    invitation.platform = selected_platform

    if invitation.downloaded_at is None:
        invitation.downloaded_at = datetime.now(UTC)

    await db.commit()
    return True
