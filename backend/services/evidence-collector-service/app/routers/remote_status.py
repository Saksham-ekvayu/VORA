"""
Remote-agent status ingestion and views.

These three routes (POST /remote-status, GET /remote-status, GET
/remote-status/summary) were removed from scheduler.py in commit 6d76bee and are
restored here unchanged, in their own module, so the compliance agent can report
in. Every helper is imported from the module that currently defines it.
"""

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Header
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared.auth import authenticate_system_or_user
from vora_shared.database import get_session
from vora_shared.query_builder import build_pagination_meta, clamp_limit, clamp_page

from app.collectors.annex_a8_evaluator import enrich_payload
from app.collectors.remote_status_compliance import evaluate_compliance
from app.collectors.remote_status_pdf import render_status_pdf
from app.collectors.remote_status_store import (
    get_latest_status,
    list_hosts,
    list_remote_status,
    save_remote_status,
)
from app.db.endpoint_store import (
    allowed_hostnames,
    link_report_document,
)
from app.db.queries import get_ai_extraction_status_for_hostname, get_live_frameworks
from app.helpers.remote_status_helper import (
    persist_endpoint_report_safe,
    resolve_status_enrollment_and_bindings,
    unmatched_bindings_message,
)
from app.schemas.remote_status_schema import RemoteSecurityStatusRequest
from app.services.evidence_collector_controller import process_collected_file
from app.services.tenant_scope import (
    frameworks_in_scope,
    resolve_it_admin_assignment_ids,
    tenant_scope,
)
from app.services.workflow_tracking import record_setup_progress

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Evidence Collector APIs"])


def _status_pdf_payload(status_payload: dict[str, Any]) -> dict[str, Any]:
    pdf_payload = dict(status_payload)
    if status_payload.get("schema_version") and isinstance(status_payload.get("software"), dict):
        pdf_payload["software"] = {"total_software": status_payload["software"].get("total_software")}
    return pdf_payload


async def _process_bound_status_reports(
    db: AsyncSession,
    bindings: list[dict[str, Any]],
    status_payload: dict[str, Any],
    hostname: str,
    auth: Any,
) -> None:
    pdf_path = render_status_pdf(_status_pdf_payload(status_payload))
    poll_time = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    file = {
        "source": "remote_agent",
        "file_name": f"{hostname}_{poll_time}.pdf",
        "file_path": f"agent://{hostname}/{poll_time}",
        "saved_path": pdf_path,
    }

    for binding in bindings:
        await process_collected_file(db, binding["framework"], file)
        merge_id = binding["framework"].get("merge_document")
        if merge_id:
            await record_setup_progress(
                db,
                merge_id=str(merge_id),
                event_type="evidence_collector.agent_reporting",
                title=f"Evidence Collector Agent Reporting — {hostname}",
                stage="Agent sent its first security status report",
                auth=auth,
                dedupe_suffix=hostname.strip().lower(),
            )


async def _link_report_to_evidence(
    db: AsyncSession,
    report_id: str,
    hostname: str,
    bindings: list[dict[str, Any]],
) -> None:
    try:
        evidence = await get_ai_extraction_status_for_hostname(
            db, hostname, {binding["framework"]["framework_id"] for binding in bindings}
        )
        await link_report_document(db, report_id, evidence["document_id"] if evidence else None)
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        await db.rollback()
        logger.exception("Could not link report %s to its evidence document", report_id)


@router.post("/remote-status")
async def ingest_remote_status(
    payload: RemoteSecurityStatusRequest,
    db: AsyncSession = Depends(get_session),  # noqa: B008
    _auth=Depends(authenticate_system_or_user),  # noqa: B008
    x_enroll_token: str | None = Header(default=None, alias="X-Enroll-Token"),
):
    # Server-side enrichment (A.8.19 approved flags, A.8.8 SLA dates, evidence_results).
    # The enriched copy is what's stored, so /remote-status/summary evaluates the
    # same data the AI sees.
    status_payload = enrich_payload(payload.model_dump())
    saved_path = save_remote_status(payload.hostname, status_payload)

    # Same logic the scheduler-driven pipeline uses for aws/local/gitlab/
    # remote_winrm sources: match this machine's hostname against a
    # deployment point (source="remote_agent", path=<hostname>) configured
    # on a LIVE framework, then save+AI-extract exactly like any other
    # collected file. Every machine that pushes status goes through this
    # same path - nothing agent-specific about the evaluation itself.
    # Every LIVE framework that lists this machine (the scheduler evaluates all of them), narrowed
    # to the machine's own organisation: the same hostname can exist in several organisations.
    enrollment, all_bindings, bindings, registered_points, skipped_frameworks = (
        await resolve_status_enrollment_and_bindings(db, x_enroll_token, status_payload, payload.hostname)
    )
    primary = bindings[0] if bindings else None
    report_id = await persist_endpoint_report_safe(db, status_payload, primary, enrollment, payload.hostname)

    if not bindings:
        return {
            "status": True,
            "message": unmatched_bindings_message(payload.hostname, bool(all_bindings)),
            "saved_path": str(saved_path),
            "report_id": report_id,
            "enrolled": enrollment is not None,
            "registered_points": registered_points,
            "skipped_frameworks": skipped_frameworks,
        }

    await _process_bound_status_reports(db, bindings, status_payload, payload.hostname, _auth)

    if report_id:
        await _link_report_to_evidence(db, report_id, payload.hostname, bindings)

    return {
        "status": True,
        "message": "Remote security status received and sent for compliance evaluation",
        "saved_path": str(saved_path),
        "report_id": report_id,
        "enrolled": enrollment is not None,
        "registered_points": registered_points,
        "skipped_frameworks": skipped_frameworks,
    }


@router.get("/remote-status")
async def get_remote_status(
    hostname: str | None = None,
    limit: int = 20,
    db: AsyncSession = Depends(get_session),  # noqa: B008
    _auth=Depends(authenticate_system_or_user),  # noqa: B008
):
    scope = tenant_scope(_auth)
    assigned_ids = await resolve_it_admin_assignment_ids(db, _auth)
    if scope is None:
        results = list_remote_status(hostname=hostname, limit=limit)
    else:
        # Organisation users: only machines that belong to their organisation. A hostname of
        # someone else's machine looks exactly like one that doesn't exist.
        scoped_frameworks = frameworks_in_scope(await get_live_frameworks(db), scope, assigned_ids)
        df_ids = {f["framework_id"] for f in scoped_frameworks} if assigned_ids is not None else None
        mine = await allowed_hostnames(db, scope, df_ids)
        wanted = [hostname] if hostname else sorted(mine)
        results = [r for h in wanted if h in mine for r in list_remote_status(hostname=h, limit=limit)]
        results.sort(key=lambda r: str(r.get("collected_at") or ""), reverse=True)
        results = results[:limit]

    return {"status": True, "total": len(results), "results": results}


async def _summary_host_scope(
    db: AsyncSession,
    auth: Any,
) -> tuple[list[str], set[str] | None]:
    scope = tenant_scope(auth)
    assigned_ids = await resolve_it_admin_assignment_ids(db, auth)
    hosts = list_hosts()
    framework_ids: set[str] | None = None
    if scope is None:
        return hosts, framework_ids

    scoped_frameworks = frameworks_in_scope(await get_live_frameworks(db), scope, assigned_ids)
    merge_ids = (
        {framework["framework_id"] for framework in scoped_frameworks} if assigned_ids is not None else None
    )
    mine = await allowed_hostnames(db, scope, merge_ids)
    framework_ids = {framework["framework_id"] for framework in scoped_frameworks}
    return [hostname for hostname in hosts if hostname in mine], framework_ids


async def _build_status_summary(
    db: AsyncSession,
    hosts: list[str],
    framework_ids: set[str] | None,
) -> list[dict[str, Any]]:
    summary = []
    for hostname in sorted(hosts):
        latest = get_latest_status(hostname)
        if not latest:
            continue

        evidence_status = await get_ai_extraction_status_for_hostname(db, hostname, framework_ids)
        result = evaluate_compliance(latest, evidence_status)
        summary.append(
            {
                "hostname": hostname,
                "collected_at": latest.get("collected_at"),
                "compliant": result["compliant"],
                "annex_a8": result["annex_a8"],
                "checks": result["checks"],
                "flag": result["flag"],
                "users": latest.get("users"),
                "software": latest.get("software"),
            }
        )
    return summary


@router.get("/remote-status/summary")
async def get_remote_status_summary(
    page: int = 1,
    limit: int = 10,
    db: AsyncSession = Depends(get_session),  # noqa: B008
    _auth=Depends(authenticate_system_or_user),  # noqa: B008
):
    hosts, framework_ids = await _summary_host_scope(db, _auth)
    summary = await _build_status_summary(db, hosts, framework_ids)

    non_compliant = [s["hostname"] for s in summary if not s["compliant"]]

    # Same page/limit clamping + pagination-meta shape used across the rest
    # of the codebase (vora_shared.query_builder) - compliant/not-compliant
    # counts stay computed over ALL machines, only the `machines` list itself
    # is paginated.
    page_num = clamp_page(page)
    limit_num = clamp_limit(limit)
    total = len(summary)
    start = (page_num - 1) * limit_num
    page_items = summary[start : start + limit_num]

    return {
        "status": True,
        "total_machines": total,
        "compliant_count": total - len(non_compliant),
        "non_compliant_count": len(non_compliant),
        "non_compliant_hosts": non_compliant,
        "machines": page_items,
        "pagination": build_pagination_meta(page_num, limit_num, total),
    }
