"""Saves remote-agent status pushes into endpoint_devices / endpoint_reports /
endpoint_check_results (vora_shared.models.endpoint).

Called from POST /evidence-collector/remote-status after the payload has been enriched
(annex_a8_evaluator.enrich_payload), so `evidence_results` is already present.
The JSON files under shared/uploads/remote-security-status remain the source for
the AI evidence pipeline; this is the queryable copy.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared.models import (
    EndpointCheckResult,
    EndpointDevice,
    EndpointInvitation,
    EndpointReport,
    Organization,
)

from app.collectors.annex_a8_evaluator import summarize
from app.collectors.remote_status_compliance import evaluate_compliance
from app.db.enrollment import TOKEN_TTL, Enrollment, hash_token, new_token
from app.db.queries import get_live_frameworks

logger = logging.getLogger(__name__)

# Descriptive fields copied from payload["device"] when the agent could read them.
# A value of None never overwrites a known one (a non-admin run can't read the serial etc.).
_DEVICE_FIELDS = {
    "serial_number": ("serial_number",),
    "manufacturer": ("manufacturer",),
    "model": ("model",),
    "os_family": ("os", "family"),
    "os_name": ("os", "name"),
    "os_version": ("os", "version"),
    "os_build": ("os", "build"),
    "architecture": ("os", "architecture"),
    "assigned_user": ("assigned_user",),
    "mdm_enrolled": ("mdm_enrolled",),
}


def _dig(data: Any, path: tuple[str, ...]) -> Any:
    for key in path:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def _ts(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _verdict(payload: dict) -> bool:
    """Rule-based verdict without the 'document evidence recorded' check, which is about
    the AI pipeline (not yet run when this push is saved) and not about the machine."""
    result = evaluate_compliance(payload, None)
    return not [c for c in result["flag"]["failed_checks"] if c != "document_evidence_recorded"]


def _apply_binding(device: EndpointDevice, binding: dict | None) -> bool:
    """Binds the machine to a framework control. A machine that already belongs to one
    organisation is never re-bound to another's framework - returns False in that case."""
    if not binding:
        return False
    framework = binding["framework"]
    tenant = framework.get("tenant_id")
    if device.tenantId and tenant and device.tenantId != tenant:
        logger.warning(
            "Machine '%s' belongs to organisation %s; refusing to bind it to a framework of %s",
            device.hostname,
            device.tenantId,
            tenant,
        )
        return False
    device.tenantId = tenant or device.tenantId
    device.deployment_framework_id = framework["framework_id"]
    device.merge_id = framework.get("merge_document")
    device.section_id = binding.get("section_id")
    device.control_id = binding.get("control_id")
    device.deployment_point_id = binding.get("dp_id")
    return True


async def _backfill_tenant(db: AsyncSession, device: EndpointDevice) -> None:
    """The machine just became part of an organisation: its earlier history joins it too, so the
    organisation's delete and its views cover all of it."""
    if not device.tenantId:
        return
    for model in (EndpointReport, EndpointCheckResult):
        await db.execute(
            update(model)
            .where(model.device_pk == device.id, model.tenantId.is_(None))
            .values(tenantId=device.tenantId)
        )


async def _find_device(db: AsyncSession, payload: dict) -> EndpointDevice | None:
    """Read-only lookup of the machine a payload belongs to (see save_endpoint_report)."""
    raw_device = payload.get("device")
    device_block: dict[str, Any] = raw_device if isinstance(raw_device, dict) else {}
    hostname = payload["hostname"]
    device_id = device_block.get("device_id") or hostname
    device = (
        await db.execute(select(EndpointDevice).where(EndpointDevice.device_id == device_id))
    ).scalar_one_or_none()
    if device is None and device_id != hostname:
        device = (
            await db.execute(select(EndpointDevice).where(EndpointDevice.device_id == hostname))
        ).scalar_one_or_none()
    return device


async def select_bindings(
    db: AsyncSession, payload: dict, bindings: list[dict], tenant: str | None = None
) -> list[dict]:
    """Which of the frameworks that list this hostname may this machine's data go to?

    A hostname is not unique across organisations ("LAPTOP-01" can exist in several). So:
      - a machine already tied to an organisation only goes to that organisation's frameworks;
      - an unknown machine goes to the matches if they all belong to ONE organisation;
      - if the matches span several organisations and nothing says which is right, the data is
        NOT evaluated (it is still stored, unassigned) - sending it to the wrong organisation
        would be worse than waiting for it to be registered.
    `tenant` is an organisation already proven by the machine's enrollment token; it settles the
    question outright. One binding per framework, so each framework gets the evidence once.
    """
    if not bindings:
        return []

    device = await _find_device(db, payload)
    tenants = {b["framework"].get("tenant_id") for b in bindings}

    if tenant:
        chosen = [b for b in bindings if b["framework"].get("tenant_id") == tenant]
    elif device is not None and device.tenantId:
        chosen = [b for b in bindings if b["framework"].get("tenant_id") == device.tenantId]
    elif len(tenants) == 1:
        chosen = list(bindings)
    else:
        logger.warning(
            "Hostname '%s' matches frameworks of %d organisations and the machine is not yet "
            "tied to one - not evaluating it until it is registered through an invitation",
            payload["hostname"],
            len(tenants),
        )
        return []

    seen: set[str] = set()
    unique = []
    for binding in chosen:
        framework_id = binding["framework"]["framework_id"]
        if framework_id not in seen:
            seen.add(framework_id)
            unique.append(binding)
    return unique


async def _upsert_endpoint_device(
    db: AsyncSession, device_id: str, hostname: str, device_block: dict[str, Any], payload: dict
) -> EndpointDevice:
    device = (
        await db.execute(select(EndpointDevice).where(EndpointDevice.device_id == device_id))
    ).scalar_one_or_none()
    if device is None and device_id != hostname:
        device = (
            await db.execute(select(EndpointDevice).where(EndpointDevice.device_id == hostname))
        ).scalar_one_or_none()
        if device is not None:
            device.device_id = device_id
    if device is None:
        device = EndpointDevice(device_id=device_id, hostname=hostname)
        db.add(device)

    device.hostname = hostname
    for column, path in _DEVICE_FIELDS.items():
        value = _dig(device_block, path)
        if value is not None:
            setattr(device, column, value)
    boot = _ts(device_block.get("last_boot_utc"))
    if boot is not None:
        device.last_boot_at = boot
    agent_version = _dig(payload, ("agent", "version"))
    if agent_version:
        device.agent_version = agent_version
    return device


def _apply_enrollment_to_device(
    device: EndpointDevice, enrollment: Enrollment | None, hostname: str
) -> Enrollment | None:
    if enrollment is None:
        return None
    if device.tenantId and enrollment.tenant_id and device.tenantId != enrollment.tenant_id:
        logger.warning(
            "Machine '%s' belongs to organisation %s; its enrollment token is for %s - ignoring the token",
            hostname,
            device.tenantId,
            enrollment.tenant_id,
        )
        return None
    if enrollment.tenant_id and not device.tenantId:
        device.tenantId = enrollment.tenant_id
    device.registered_email = enrollment.email
    return enrollment


async def _link_device_invitations(
    db: AsyncSession, device: EndpointDevice, hostname: str, enrollment: Enrollment | None, now: datetime
) -> None:
    link = update(EndpointInvitation).where(
        EndpointInvitation.hostname == hostname, EndpointInvitation.device_pk.is_(None)
    )
    if device.tenantId:
        link = link.where(
            or_(EndpointInvitation.tenantId == device.tenantId, EndpointInvitation.tenantId.is_(None))
        )
    await db.execute(link.values(device_pk=device.id))
    if enrollment is not None:
        await db.execute(
            update(EndpointInvitation)
            .where(EndpointInvitation.id == enrollment.invitation_id, EndpointInvitation.device_pk.is_(None))
            .values(device_pk=device.id, hostname=hostname, registered_at=now, claimed_at=now)
        )


async def save_endpoint_report(
    db: AsyncSession, payload: dict, binding: dict | None = None, enrollment: Enrollment | None = None
) -> str:
    """Upserts the machine, appends a report and its per-check rows; returns the report id."""
    hostname = payload["hostname"]
    raw_device = payload.get("device")
    device_block: dict[str, Any] = raw_device if isinstance(raw_device, dict) else {}
    device_id = device_block.get("device_id") or hostname

    device = await _upsert_endpoint_device(db, device_id, hostname, device_block, payload)
    had_tenant = device.tenantId
    enrollment = _apply_enrollment_to_device(device, enrollment, hostname)
    _apply_binding(device, binding)

    now = datetime.now(UTC)
    collected_at = _ts(payload.get("collected_at")) or now
    rows = payload.get("evidence_results") or []
    summary = (
        summarize(rows) if rows else {"passed": None, "failed": None, "unknown": None, "score_percent": None}
    )
    compliant = _verdict(payload)

    await db.flush()
    await _link_device_invitations(db, device, hostname, enrollment, now)
    if device.tenantId and not had_tenant:
        await _backfill_tenant(db, device)

    report = EndpointReport(
        tenantId=device.tenantId,
        device_pk=device.id,
        collected_at=collected_at,
        schema_version=payload.get("schema_version"),
        agent_version=_dig(payload, ("agent", "version")),
        compliant=compliant,
        checks_passed=summary["passed"],
        checks_failed=summary["failed"],
        checks_unknown=summary["unknown"],
        score_percent=summary["score_percent"],
        payload=payload,
    )
    db.add(report)
    await db.flush()  # assigns report.id

    db.add_all(
        EndpointCheckResult(
            tenantId=device.tenantId,
            report_id=report.id,
            device_pk=device.id,
            control_id=row["control_id"],
            check_name=row["check_name"],
            expected=row.get("expected"),
            actual=row.get("actual"),
            status=row["status"],
            collected_at=_ts(row.get("collected_at_utc")) or collected_at,
        )
        for row in rows
    )

    device.last_report_id = report.id
    device.last_checkin_at = now
    device.compliant = compliant
    device.checks_passed = summary["passed"]
    device.checks_failed = summary["failed"]
    device.checks_unknown = summary["unknown"]
    device.score_percent = summary["score_percent"]

    await db.commit()
    return str(report.id)


async def link_report_document(db: AsyncSession, report_id: str, document_id: str | None) -> None:
    """Records which AI-evaluated deployment document was made from this push."""
    if not document_id:
        return
    report = await db.get(EndpointReport, report_id)
    if report is not None:
        report.deployment_document_id = document_id
        await db.commit()


async def record_registration(
    db: AsyncSession, hostname: str, email: str | None = None, binding: dict | None = None
) -> bool:
    """After /complete-registration or /register-machine: remember who the machine belongs to
    and which control it's bound to. Returns False when the machine hasn't pushed yet (no row);
    the next push picks the control binding up by itself, only the email can't be recovered."""
    device = (
        (
            await db.execute(
                select(EndpointDevice)
                .where(EndpointDevice.hostname == hostname)
                .order_by(EndpointDevice.updated_at.desc())
            )
        )
        .scalars()
        .first()
    )
    if device is None:
        return False
    if email:
        device.registered_email = email
    _apply_binding(device, binding)
    await db.commit()
    return True


# ---------------------------------------------------------------------------
# Invitations: who was sent the setup email, and how far each has got
# ---------------------------------------------------------------------------

# A machine that hasn't reported for longer than this is "silent" (agent runs every 24h)
SILENT_AFTER = timedelta(hours=48)

STAGES = ("send_failed", "sent", "registered", "reporting", "silent")


async def create_invitation(
    db: AsyncSession,
    email: str,
    client_name: str | None,
    *,
    platform: str = "windows",
    tenant_id: str | None = None,
    merge_id: str | None = None,
) -> tuple[str, str]:
    """One row per send - re-sends keep their history. Returns (invitation id, enrollment token).

    Created before the email is sent because the email link carries the token; the row starts as
    'sent' and mark_invitation_failed() flips it if the mail then doesn't go out. Only the
    token's hash is stored.
    """
    token = new_token()
    invitation = EndpointInvitation(
        tenantId=tenant_id,
        mergeId=merge_id,
        email=email.strip().lower(),
        client_name=client_name,
        platform=platform,
        send_status="sent",
        token_hash=hash_token(token),
        expires_at=datetime.now(UTC) + TOKEN_TTL,
    )
    db.add(invitation)
    await db.commit()
    return str(invitation.id), token


async def mark_invitation_failed(db: AsyncSession, invitation_id: str, error: str | None = None) -> None:
    invitation = await db.get(EndpointInvitation, invitation_id)
    if invitation is not None:
        invitation.send_status = "failed"
        invitation.send_error = error or "email sender reported a failure"
        await db.commit()


async def mark_invitation_registered(
    db: AsyncSession, email: str, hostname: str, tenant: str | None = None
) -> bool:
    """/complete-registration: the latest sent invitation for this address now has a hostname,
    and is linked to the machine straight away if it has already reported. `tenant` restricts
    the lookup to one organisation's invitations (an org-admin can't touch another's)."""
    query = select(EndpointInvitation).where(
        EndpointInvitation.email == email.strip().lower(),
        EndpointInvitation.send_status == "sent",
    )
    if tenant:
        query = query.where(EndpointInvitation.tenantId == tenant)
    invitation = (
        (await db.execute(query.order_by(EndpointInvitation.sent_at.desc()).limit(1))).scalars().first()
    )
    if invitation is None:
        return False
    device = (
        (
            await db.execute(
                select(EndpointDevice)
                .where(EndpointDevice.hostname == hostname)
                .order_by(EndpointDevice.updated_at.desc())
                .limit(1)
            )
        )
        .scalars()
        .first()
    )
    invitation.hostname = hostname
    invitation.registered_at = datetime.now(UTC)
    invitation.device_pk = None
    if device is not None:
        if device.tenantId and invitation.tenantId and device.tenantId != invitation.tenantId:
            # same hostname, different organisation: this is not that invitation's machine
            logger.warning("Hostname '%s' belongs to another organisation; not linking invitation", hostname)
        else:
            invitation.device_pk = device.id
            if invitation.tenantId and not device.tenantId:
                device.tenantId = invitation.tenantId  # the invitation proves which organisation
                await _backfill_tenant(db, device)
    await db.commit()
    return True


def invitation_stage(invitation: EndpointInvitation, device: EndpointDevice | None, now: datetime) -> str:
    if invitation.send_status == "failed":
        return "send_failed"
    if device is None or device.last_checkin_at is None:
        return "registered" if invitation.registered_at else "sent"
    return "reporting" if now - device.last_checkin_at <= SILENT_AFTER else "silent"


async def organisation_names(db: AsyncSession, tenant_ids: set[str | None]) -> dict[str, str]:
    """tenantId -> the organisation's name."""
    ids = {t for t in tenant_ids if t}
    if not ids:
        return {}
    rows = await db.execute(
        select(Organization.tenantId, Organization.name).where(Organization.tenantId.in_(ids))
    )
    return dict(rows.all())


async def organisation_name(db: AsyncSession, tenant: str | None) -> str | None:
    return (await organisation_names(db, {tenant})).get(tenant) if tenant else None


def _installed(invitation: EndpointInvitation) -> bool:
    """A machine reported with this invitation's token, or was registered against it by hand."""
    return invitation.claimed_at is not None or invitation.device_pk is not None


async def _invitation_groups(
    db: AsyncSession, tenant: str | None
) -> dict[tuple[str | None, str], list[tuple[EndpointInvitation, EndpointDevice | None]]]:
    """Every invitation with its machine, grouped per (organisation, address), newest first."""
    query = (
        select(EndpointInvitation, EndpointDevice)
        .outerjoin(EndpointDevice, EndpointDevice.id == EndpointInvitation.device_pk)
        .order_by(EndpointInvitation.sent_at.desc())
    )
    if tenant:
        query = query.where(EndpointInvitation.tenantId == tenant)
    groups: dict[tuple[str | None, str], list[tuple[EndpointInvitation, EndpointDevice | None]]] = {}
    for invitation, device in (await db.execute(query)).all():
        groups.setdefault((invitation.tenantId, invitation.email), []).append((invitation, device))
    return groups


def _build_invitation_device_payload(shown_device: EndpointDevice | None) -> dict | None:
    if shown_device is None:
        return None
    return {
        "id": shown_device.id,
        "last_checkin_at": shown_device.last_checkin_at,
        "compliant": shown_device.compliant,
        "score_percent": (
            float(shown_device.score_percent) if shown_device.score_percent is not None else None
        ),
        "checks_failed": shown_device.checks_failed,
    }


def _build_invitation_item(
    tenant_id: str | None,
    entries: list[tuple[EndpointInvitation, EndpointDevice | None]],
    names: dict[str, str],
    now: datetime,
) -> dict:
    invitation, device = entries[0]
    shown_device = device or next((d for _, d in entries if d is not None), None)
    return {
        "id": invitation.id,
        "tenant_id": tenant_id,
        "organisation_name": names.get(tenant_id) if tenant_id else None,
        "email": invitation.email,
        "client_name": invitation.client_name,
        "platform": invitation.platform,
        "stage": invitation_stage(invitation, shown_device, now),
        "installed": any(_installed(i) for i, _ in entries),
        "sent_at": invitation.sent_at,
        "days_since_sent": (now - invitation.sent_at).days,
        "send_error": invitation.send_error,
        "hostname": invitation.hostname,
        "downloaded_at": invitation.downloaded_at,
        "registered_at": invitation.registered_at,
        "claimed_at": invitation.claimed_at,
        "token_expires_at": invitation.expires_at,
        "device": _build_invitation_device_payload(shown_device),
    }


async def list_invitations(
    db: AsyncSession, stage: str | None = None, page: int = 1, limit: int = 20, tenant: str | None = None
) -> dict:
    """The latest invitation per (organisation, address) with where it stands, newest first."""
    groups = await _invitation_groups(db, tenant)
    names = await organisation_names(db, {key[0] for key in groups})
    now = datetime.now(UTC)

    items = [
        _build_invitation_item(tenant_id, entries, names, now)
        for (tenant_id, _email), entries in groups.items()
    ]
    items.sort(key=lambda i: i["sent_at"], reverse=True)

    counts = dict.fromkeys(STAGES, 0)
    for item in items:
        counts[item["stage"]] += 1
    if stage:
        items = [i for i in items if i["stage"] == stage]

    start = (page - 1) * limit
    return {"total": len(items), "counts": counts, "items": items[start : start + limit]}


_SUMMARY_KEYS = (
    "invited",
    "installed",
    "not_installed",
    "send_failed",
    "downloaded_not_installed",
    "reporting",
    "silent",
)


def _accumulate_org_summary(
    entries: list[tuple[EndpointInvitation, EndpointDevice | None]],
    counts: dict[str, int],
    now: datetime,
) -> None:
    if not any(i.send_status == "sent" for i, _ in entries):
        counts["send_failed"] += 1
        return
    counts["invited"] += 1
    if any(_installed(i) for i, _ in entries):
        counts["installed"] += 1
        seen = [d.last_checkin_at for _, d in entries if d is not None and d.last_checkin_at is not None]
        counts["reporting" if seen and now - max(seen) <= SILENT_AFTER else "silent"] += 1
        return
    counts["not_installed"] += 1
    if any(i.downloaded_at is not None for i, _ in entries):
        counts["downloaded_not_installed"] += 1


def _format_summary_row(counts: dict[str, int]) -> dict:
    invited = counts["invited"]
    return {
        **counts,
        "install_rate_percent": round(counts["installed"] / invited * 100, 1) if invited else None,
    }


async def invitations_summary(db: AsyncSession, tenant: str | None, tenant_id: str | None = None) -> dict:
    """Per organisation: how many people were sent the installer and how many installed it."""
    groups = await _invitation_groups(db, tenant or tenant_id)
    names = await organisation_names(db, {key[0] for key in groups})
    now = datetime.now(UTC)

    per_org: dict[str | None, dict[str, int]] = {}
    for (org, _email), entries in groups.items():
        c = per_org.setdefault(org, dict.fromkeys(_SUMMARY_KEYS, 0))
        _accumulate_org_summary(entries, c, now)

    organisations = [
        {
            "tenant_id": org,
            "organisation_name": names.get(org) if org else None,
            **_format_summary_row(counts),
        }
        for org, counts in per_org.items()
    ]
    organisations.sort(key=lambda o: (o["organisation_name"] is None, (o["organisation_name"] or "").lower()))
    totals = _format_summary_row({k: sum(c[k] for c in per_org.values()) for k in _SUMMARY_KEYS})
    return {"totals": totals, "organisations": organisations}


async def allowed_hostnames(
    db: AsyncSession,
    tenant: str,
    deployment_framework_ids: set[str] | None = None,
) -> set[str]:
    """Hostnames of the machines that belong to one organisation (used to scope the file-based
    /remote-status views, which are keyed by hostname)."""
    if deployment_framework_ids is not None and not deployment_framework_ids:
        return set()
    stmt = select(EndpointDevice.hostname).where(EndpointDevice.tenantId == tenant)
    if deployment_framework_ids is not None:
        stmt = stmt.where(EndpointDevice.deployment_framework_id.in_(list(deployment_framework_ids)))
    rows = await db.execute(stmt)
    return {hostname for (hostname,) in rows.all()}


async def live_merge_tenants(
    db: AsyncSession,
    assigned_framework_ids: set[str] | None = None,
) -> dict[str, str]:
    """merge id -> tenant id for every LIVE framework: which organisation owns a merge document."""
    live = await get_live_frameworks(db)
    if assigned_framework_ids is not None:
        live = [f for f in live if str(f.get("assigned_framework_id") or "") in assigned_framework_ids]
    return {f["merge_document"]: f["tenant_id"] for f in live if f.get("merge_document")}
