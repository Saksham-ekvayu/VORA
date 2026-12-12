"""Helpers for compliance-agent routes."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from vora_shared.database import session_scope
from vora_shared.ids import new_id
from vora_shared.models import AgentPrompt, UploadedFile

from app.services.agent_runner import evaluate_compliance_task

_background_tasks: set[asyncio.Task[None]] = set()

DEFAULT_AGENTS = [
    ("Organizational Controls Agent", "Evaluate general organizational policies and procedures."),
    ("People Controls Agent", "Review human resources security and training procedures."),
    ("Physical Controls Agent", "Assess physical security, entry logs, and secure areas."),
    ("Access Control Agent", "Evaluate access control evidence against the control requirements."),
    ("Logging & Monitoring Agent", "Validate logging, alert monitoring, and audit trails coverage."),
    ("Network Security Agent", "Assess network security, firewall rules, and traffic filtering controls."),
    ("Secure Development Agent", "Review software development life cycle security and source controls."),
    (
        "Technical Controls Agent",
        "Assess miscellaneous system configuration and endpoint protection controls.",
    ),
    ("Leadership Agent", "Review leadership quality goals and management alignment."),
    ("Planning Agent", "Validate operational planning, risk management, and system mapping."),
    ("Support & Resources Agent", "Evaluate infrastructure, competence, and documented resources."),
    ("Operational Controls Agent", "Assess change management and operational control parameters."),
    (
        "Performance Evaluation Agent",
        "Verify internal audits, management reviews, and organization satisfaction logs.",
    ),
    ("Change Management Agent", "Assess change management documentation and approvals."),
    ("Incident Response Agent", "Review incident response evidence and timelines."),
    ("General Compliance Agent", "Review general compliance guidelines and audits."),
]


def schedule_compliance_evaluation(dd_id: str) -> None:
    task = asyncio.create_task(evaluate_compliance_task(dd_id))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


async def ensure_default_agents() -> list[str]:
    async with session_scope() as session:
        rows = (await session.execute(select(AgentPrompt))).scalars().all()
        existing_names = {r.name for r in rows}

        added = False
        for name, prompt in DEFAULT_AGENTS:
            if name not in existing_names:
                session.add(AgentPrompt(id=new_id(), name=name, prompt=prompt, meta={}))
                added = True

        if added:
            await session.flush()
            rows = (await session.execute(select(AgentPrompt))).scalars().all()

        return [r.name for r in rows]


def uploaded_to_dict(row: UploadedFile) -> dict[str, Any]:
    meta = row.meta or {}
    return {
        "file_id": row.id,
        "id": row.id,
        "ref_id": row.ref_id,
        "filename": row.filename,
        "file_path": row.file_path,
        "s3_url": row.s3_url,
        "agent_name": meta.get("agent_name"),
        "status": meta.get("status", "uploaded"),
        "uuid": row.ref_id or row.id,
        "resourceType": meta.get("resourceType"),
        "user_id": meta.get("user_id"),
        "tenantId": meta.get("tenantId"),
        "user_name": meta.get("user_name"),
        "user_email": meta.get("user_email"),
        "user_role": meta.get("user_role"),
        "frameworkCode": meta.get("frameworkCode"),
        "frameworkName": meta.get("frameworkName"),
        "frameworkId": meta.get("frameworkId"),
        "frameworkVersion": meta.get("frameworkVersion"),
        "timestamp": row.createdAt,
        "meta": meta,
    }


def format_control_item(item: dict[str, Any]) -> dict[str, Any]:
    """Ensure control_id is strictly the first key in the control dictionary."""
    if not isinstance(item, dict):
        return item
    return {
        "control_id": item.get("control_id"),
        "control_name": item.get("control_name"),
        "records": item.get("deployment_points", []),
    }


def format_analysis_data(data_list: list) -> list:
    return [format_control_item(item) for item in (data_list or [])]


def resolve_processed_at(row: Any) -> str | None:
    if row.updatedAt:
        return row.updatedAt.isoformat()
    return None


def _extract_controls_and_sections(row: Any) -> tuple[list, list]:
    sections = row.resultData.get("sections", [])
    controls_list = sections[0].get("controls", []) if sections else []
    return sections, format_analysis_data(controls_list)


def _merge_document_entry(entry: dict[str, Any], row: Any) -> None:
    existing_data = entry.get("data", [])
    _, new_data = _extract_controls_and_sections(row)
    existing_control_ids = {item.get("control_id") for item in existing_data}
    for control_item in new_data:
        cid = control_item.get("control_id")
        if cid not in existing_control_ids:
            existing_data.append(control_item)
            existing_control_ids.add(cid)

    entry["data"] = existing_data
    entry["total_controls"] = len(existing_data)
    entry["total_mapped_dps"] = sum(len(item.get("records", [])) for item in existing_data)
    new_processed_at = resolve_processed_at(row)
    if new_processed_at:
        entry["processed_at"] = new_processed_at


def group_analyses_by_document(rows: Sequence[Any]) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        for doc_id in row.deploymentDocumentIds or []:
            if doc_id not in grouped:
                sections, analysis_data = _extract_controls_and_sections(row)
                grouped[doc_id] = {
                    "deploymentDocumentId": doc_id,
                    "deploymentFrameworkId": row.deploymentFrameworkId,
                    "packageVersion": row.packageVersion,
                    "data": analysis_data,
                    "total_controls": len(analysis_data),
                    "total_mapped_dps": sum(len(item.get("records", [])) for item in analysis_data),
                    "total_sections": len(sections),
                    "status": row.status,
                    "processed_at": resolve_processed_at(row),
                }
            else:
                _merge_document_entry(grouped[doc_id], row)
    return list(grouped.values())


def _row_matches_control(row: Any, control_id: str, deployment_framework_id: str | None) -> bool:
    if deployment_framework_id and row.deploymentFrameworkId != deployment_framework_id:
        return False
    sections = row.resultData.get("sections", [])
    controls_list = sections[0].get("controls", []) if sections else []
    return any(c.get("control_id") == control_id for c in controls_list)


def find_matching_control_analysis(
    rows: Sequence[Any],
    control_id: str,
    deployment_framework_id: str | None,
) -> Any | None:
    return next(
        (row for row in rows if _row_matches_control(row, control_id, deployment_framework_id)),
        None,
    )
