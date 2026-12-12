"""Helpers for remote-agent status ingestion."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.endpoint_store import save_endpoint_report, select_bindings
from app.db.enrollment import auto_register_points, resolve_enrollment
from app.services.evidence_collector_controller import find_deployment_bindings

logger = logging.getLogger(__name__)


async def resolve_status_enrollment_and_bindings(
    db: AsyncSession,
    x_enroll_token: str | None,
    status_payload: dict[str, Any],
    hostname: str,
) -> tuple[Any, list[dict], list[dict], list[dict], list[dict]]:
    all_bindings = await find_deployment_bindings(db, source="remote_agent", path=hostname)
    enrollment = None
    registered_points: list[dict] = []
    skipped_frameworks: list[dict] = []

    try:
        enrollment = await resolve_enrollment(db, x_enroll_token, status_payload)
        if enrollment is not None and (enrollment.first_claim or not all_bindings):
            registered_points, skipped_frameworks = await auto_register_points(
                db,
                enrollment,
                hostname,
                {b["framework"]["framework_id"] for b in all_bindings},
            )
            if registered_points:
                all_bindings = await find_deployment_bindings(db, source="remote_agent", path=hostname)
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        await db.rollback()
        logger.exception("Could not process the enrollment token for '%s'", hostname)

    try:
        bindings = await select_bindings(
            db, status_payload, all_bindings, tenant=enrollment.tenant_id if enrollment else None
        )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        await db.rollback()
        logger.exception("Could not pick the organisation for '%s'", hostname)
        tenants = {b["framework"].get("tenant_id") for b in all_bindings}
        bindings = all_bindings if len(tenants) <= 1 else []

    return enrollment, all_bindings, bindings, registered_points, skipped_frameworks


async def persist_endpoint_report_safe(
    db: AsyncSession,
    status_payload: dict[str, Any],
    primary_binding: dict | None,
    enrollment: Any,
    hostname: str,
) -> str | None:
    try:
        return await save_endpoint_report(db, status_payload, primary_binding, enrollment)
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, KeyError):
        await db.rollback()
        logger.exception("Could not save endpoint report for '%s' to the database", hostname)
        return None


def unmatched_bindings_message(hostname: str, has_bindings: bool) -> str:
    if has_bindings:
        return (
            f"Remote security status received and stored, but hostname '{hostname}' matches "
            "frameworks of more than one organisation and isn't tied to one yet - skipped "
            "compliance evaluation until it is registered"
        )
    return (
        "Remote security status received and stored, but no LIVE deployment point with "
        f"source='remote_agent', path='{hostname}' is configured yet - skipped "
        "compliance evaluation"
    )
