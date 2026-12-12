"""Read side of the endpoint inventory (endpoint_devices / _reports / _check_results) - the queries
behind the /evidence-collector/devices* endpoints.

`tenant` everywhere is the caller's organisation from tenant_scope(): None = unrestricted (system key,
superadmin), otherwise the ONLY organisation whose machines may be returned. A machine of another
organisation is indistinguishable from one that does not exist.
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, asc, desc, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared.models import EndpointCheckResult, EndpointDevice, EndpointInvitation, EndpointReport

from app.db.endpoint_store import SILENT_AFTER

SORTS = {
    "hostname": EndpointDevice.hostname,
    "last_checkin_at": EndpointDevice.last_checkin_at,
    "score_percent": EndpointDevice.score_percent,
    "created_at": EndpointDevice.created_at,
}


def _f(value: Any) -> float | None:
    return float(value) if value is not None else None


def device_status(device: EndpointDevice, now: datetime) -> str:
    if device.last_checkin_at is None:
        return "never"
    return "reporting" if now - device.last_checkin_at <= SILENT_AFTER else "silent"


def device_dict(device: EndpointDevice, now: datetime) -> dict:
    return {
        "id": device.id,
        "tenant_id": device.tenantId,
        "hostname": device.hostname,
        "device_id": device.device_id,
        "os_family": device.os_family,
        "os_name": device.os_name,
        "os_version": device.os_version,
        "manufacturer": device.manufacturer,
        "model": device.model,
        "serial_number": device.serial_number,
        "assigned_user": device.assigned_user,
        "registered_email": device.registered_email,
        "mdm_enrolled": device.mdm_enrolled,
        "agent_version": device.agent_version,
        "last_boot_at": device.last_boot_at,
        "last_checkin_at": device.last_checkin_at,
        "status": device_status(device, now),
        "compliant": device.compliant,
        "score_percent": _f(device.score_percent),
        "checks": {
            "passed": device.checks_passed,
            "failed": device.checks_failed,
            "unknown": device.checks_unknown,
        },
        "binding": {
            "deployment_framework_id": device.deployment_framework_id,
            "merge_id": device.merge_id,
            "section_id": device.section_id,
            "control_id": device.control_id,
            "deployment_point_id": device.deployment_point_id,
        },
    }


def report_dict(report: EndpointReport) -> dict:
    return {
        "id": report.id,
        "collected_at": report.collected_at,
        "received_at": report.received_at,
        "schema_version": report.schema_version,
        "agent_version": report.agent_version,
        "compliant": report.compliant,
        "score_percent": _f(report.score_percent),
        "checks": {
            "passed": report.checks_passed,
            "failed": report.checks_failed,
            "unknown": report.checks_unknown,
        },
        "deployment_document_id": report.deployment_document_id,
    }


def check_dict(check: EndpointCheckResult) -> dict:
    return {
        "control_id": check.control_id,
        "check_name": check.check_name,
        "expected": check.expected,
        "actual": check.actual,
        "status": check.status,
        "collected_at": check.collected_at,
    }


def _scope(
    query: Select, tenant: str | None, tenant_id: str | None = None, unassigned: bool = False
) -> Select:
    """Organisation users: their own organisation only (the optional filters are ignored for them).
    Unrestricted callers may narrow to one organisation, or to machines with none yet."""
    if tenant is not None:
        return query.where(EndpointDevice.tenantId == tenant)
    if unassigned:
        return query.where(EndpointDevice.tenantId.is_(None))
    if tenant_id:
        return query.where(EndpointDevice.tenantId == tenant_id)
    return query


def _filters(
    query: Select,
    *,
    now: datetime,
    search: str | None,
    os_family: str | None,
    compliant: bool | None,
    status: str | None,
    check_name: str | None,
    check_status: str | None,
) -> Select:
    if search:
        like = f"%{search.strip()}%"
        query = query.where(
            or_(
                EndpointDevice.hostname.ilike(like),
                EndpointDevice.assigned_user.ilike(like),
                EndpointDevice.registered_email.ilike(like),
                EndpointDevice.serial_number.ilike(like),
                EndpointDevice.model.ilike(like),
            )
        )
    if os_family:
        query = query.where(EndpointDevice.os_family == os_family)
    if compliant is not None:
        query = query.where(EndpointDevice.compliant == compliant)
    if status == "reporting":
        query = query.where(EndpointDevice.last_checkin_at >= now - SILENT_AFTER)
    elif status == "silent":
        query = query.where(
            or_(EndpointDevice.last_checkin_at < now - SILENT_AFTER, EndpointDevice.last_checkin_at.is_(None))
        )
    if check_name:  # e.g. "which machines currently fail 'Disk encryption enabled'?"
        query = query.where(
            exists().where(
                EndpointCheckResult.report_id == EndpointDevice.last_report_id,
                EndpointCheckResult.check_name == check_name,
                EndpointCheckResult.status == (check_status or "fail"),
            )
        )
    return query


async def list_devices(
    db: AsyncSession,
    tenant: str | None,
    *,
    filters: dict[str, Any] | None = None,
    sort: str = "hostname",
    order: str = "asc",
    page: int = 1,
    limit: int = 20,
) -> dict:
    f = filters or {}
    tenant_id = f.get("tenant_id")
    unassigned = f.get("unassigned", False)
    search = f.get("search")
    os_family = f.get("os_family")
    compliant = f.get("compliant")
    status = f.get("status")
    check_name = f.get("check_name")
    check_status = f.get("check_status")

    now = datetime.now(UTC)
    base = _filters(
        _scope(select(EndpointDevice), tenant, tenant_id, unassigned),
        now=now,
        search=search,
        os_family=os_family,
        compliant=compliant,
        status=status,
        check_name=check_name,
        check_status=check_status,
    )

    column = SORTS.get(sort, EndpointDevice.hostname)
    ordering = desc(column).nulls_last() if order == "desc" else asc(column).nulls_last()
    rows: Sequence[EndpointDevice] = (
        (
            await db.execute(
                base.order_by(ordering, EndpointDevice.hostname).offset((page - 1) * limit).limit(limit)
            )
        )
        .scalars()
        .all()
    )

    # Counts over EVERYTHING that matches the filters (not just this page)
    sub = base.subquery()
    reporting = func.count().filter(sub.c.last_checkin_at >= now - SILENT_AFTER)
    counts = (
        await db.execute(
            select(
                func.count(),
                reporting,
                func.count().filter(sub.c.compliant.is_(True)),
                func.count().filter(sub.c.compliant.is_(False)),
            ).select_from(sub)
        )
    ).one()
    total, n_reporting, n_compliant, n_non_compliant = (int(x) for x in counts)

    return {
        "total": total,
        "summary": {
            "total": total,
            "reporting": n_reporting,
            "silent": total - n_reporting,
            "compliant": n_compliant,
            "non_compliant": n_non_compliant,
        },
        "devices": [device_dict(d, now) for d in rows],
    }


async def get_device(db: AsyncSession, tenant: str | None, device_pk: str) -> EndpointDevice | None:
    return (
        await db.execute(_scope(select(EndpointDevice).where(EndpointDevice.id == device_pk), tenant))
    ).scalar_one_or_none()


async def device_detail(db: AsyncSession, device: EndpointDevice) -> dict:
    now = datetime.now(UTC)
    latest = await db.get(EndpointReport, device.last_report_id) if device.last_report_id else None
    failing: Sequence[EndpointCheckResult] = []
    if device.last_report_id:
        failing = (
            (
                await db.execute(
                    select(EndpointCheckResult)
                    .where(
                        EndpointCheckResult.report_id == device.last_report_id,
                        EndpointCheckResult.status == "fail",
                    )
                    .order_by(EndpointCheckResult.control_id, EndpointCheckResult.check_name)
                )
            )
            .scalars()
            .all()
        )
    invitation = (
        (
            await db.execute(
                select(EndpointInvitation)
                .where(EndpointInvitation.device_pk == device.id)
                .order_by(EndpointInvitation.sent_at.desc())
                .limit(1)
            )
        )
        .scalars()
        .first()
    )
    return {
        "device": device_dict(device, now),
        "latest_report": report_dict(latest) if latest else None,
        "failing_checks": [check_dict(c) for c in failing],
        "invitation": (
            None
            if invitation is None
            else {
                "id": invitation.id,
                "email": invitation.email,
                "client_name": invitation.client_name,
                "sent_at": invitation.sent_at,
                "downloaded_at": invitation.downloaded_at,
                "claimed_at": invitation.claimed_at,
            }
        ),
    }


async def list_reports(db: AsyncSession, device_pk: str, page: int, limit: int) -> dict:
    total = (
        await db.execute(
            select(func.count()).select_from(EndpointReport).where(EndpointReport.device_pk == device_pk)
        )
    ).scalar_one()
    rows: Sequence[EndpointReport] = (
        (
            await db.execute(
                select(EndpointReport)
                .where(EndpointReport.device_pk == device_pk)
                .order_by(EndpointReport.collected_at.desc())
                .offset((page - 1) * limit)
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return {"total": int(total), "reports": [report_dict(r) for r in rows]}


async def get_report(db: AsyncSession, device_pk: str, report_id: str) -> EndpointReport | None:
    return (
        await db.execute(
            select(EndpointReport).where(
                EndpointReport.id == report_id, EndpointReport.device_pk == device_pk
            )
        )
    ).scalar_one_or_none()


async def list_checks(
    db: AsyncSession,
    device: EndpointDevice,
    report_id: str | None,
    status: str | None,
    control_id: str | None,
) -> dict | None:
    """The checks of one report (default: the latest), plus per-control tallies. None = no such report."""
    rid = report_id or device.last_report_id
    if rid is None:
        return {"report_id": None, "collected_at": None, "checks": [], "counts": _counts([]), "controls": []}
    report = await get_report(db, device.id, rid)
    if report is None:
        return None
    rows: Sequence[EndpointCheckResult] = (
        (
            await db.execute(
                select(EndpointCheckResult)
                .where(EndpointCheckResult.report_id == rid)
                .order_by(EndpointCheckResult.control_id, EndpointCheckResult.check_name)
            )
        )
        .scalars()
        .all()
    )
    # tallies are over the whole report; the status / control filters only narrow the list
    tallies: dict[str, dict[str, int]] = {}
    for r in rows:
        t = tallies.setdefault(r.control_id, {"passed": 0, "failed": 0, "unknown": 0})
        t[{"pass": "passed", "fail": "failed", "unknown": "unknown"}[r.status]] += 1
    shown = [
        r
        for r in rows
        if (not status or r.status == status) and (not control_id or r.control_id == control_id)
    ]
    return {
        "report_id": rid,
        "collected_at": report.collected_at,
        "counts": _counts(rows),
        "controls": [{"control_id": k, **v} for k, v in sorted(tallies.items())],
        "checks": [check_dict(r) for r in shown],
    }


def _counts(rows: Sequence[EndpointCheckResult]) -> dict:
    return {
        "passed": sum(1 for r in rows if r.status == "pass"),
        "failed": sum(1 for r in rows if r.status == "fail"),
        "unknown": sum(1 for r in rows if r.status == "unknown"),
    }


async def check_history(db: AsyncSession, device_pk: str, check_name: str, limit: int) -> dict:
    rows = (
        await db.execute(
            select(EndpointCheckResult, EndpointReport.id)
            .join(EndpointReport, EndpointReport.id == EndpointCheckResult.report_id)
            .where(EndpointCheckResult.device_pk == device_pk, EndpointCheckResult.check_name == check_name)
            .order_by(EndpointCheckResult.collected_at.desc())
            .limit(limit)
        )
    ).all()
    return {
        "control_id": rows[0][0].control_id if rows else None,
        "check_name": check_name,
        "history": [
            {"report_id": rid, "collected_at": c.collected_at, "status": c.status, "actual": c.actual}
            for c, rid in rows
        ],
    }


async def fleet_overview(
    db: AsyncSession, tenant: str | None, tenant_id: str | None, unassigned: bool
) -> dict:
    now = datetime.now(UTC)
    scoped = _scope(select(EndpointDevice), tenant, tenant_id, unassigned).subquery()

    head = (
        await db.execute(
            select(
                func.count(),
                func.count().filter(scoped.c.last_checkin_at >= now - SILENT_AFTER),
                func.count().filter(scoped.c.compliant.is_(True)),
                func.count().filter(scoped.c.compliant.is_(False)),
                func.count().filter(scoped.c.compliant.is_(None)),
                func.avg(scoped.c.score_percent),
            ).select_from(scoped)
        )
    ).one()
    total, reporting, compliant, non_compliant, unknown_compliance = (int(x) for x in head[:5])

    by_os = {
        (os_family or "unknown"): int(n)
        for os_family, n in (
            await db.execute(
                select(scoped.c.os_family, func.count()).select_from(scoped).group_by(scoped.c.os_family)
            )
        ).all()
    }

    # every machine's LATEST report, tallied per control and per check
    tallies = (
        await db.execute(
            select(
                EndpointCheckResult.control_id,
                EndpointCheckResult.check_name,
                EndpointCheckResult.status,
                func.count(),
            )
            .join(scoped, scoped.c.last_report_id == EndpointCheckResult.report_id)
            .group_by(
                EndpointCheckResult.control_id, EndpointCheckResult.check_name, EndpointCheckResult.status
            )
        )
    ).all()
    by_control: dict[str, dict[str, int]] = {}
    failing: list[dict] = []
    key = {"pass": "passed", "fail": "failed", "unknown": "unknown"}
    for control_id, check_name, status, n in tallies:
        by_control.setdefault(control_id, {"passed": 0, "failed": 0, "unknown": 0})[key[status]] += int(n)
        if status == "fail":
            failing.append({"control_id": control_id, "check_name": check_name, "failing_devices": int(n)})
    failing.sort(key=lambda f: (-f["failing_devices"], f["control_id"], f["check_name"]))

    return {
        "devices": {
            "total": total,
            "reporting": reporting,
            "silent": total - reporting,
            "compliant": compliant,
            "non_compliant": non_compliant,
        },
        "unknown_compliance": unknown_compliance,
        "average_score_percent": round(float(head[5]), 1) if head[5] is not None else None,
        "by_os": by_os,
        "by_control": [{"control_id": k, **v} for k, v in sorted(by_control.items())],
        "top_failing_checks": failing[:10],
    }
