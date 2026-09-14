"""Compliance agent service routes — Postgres, no RabbitMQ / Mongo."""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Request
from sqlalchemy import func, select
from vora_shared.config import get_settings
from vora_shared.database import session_scope
from vora_shared.ids import new_id
from vora_shared.models import (
    AgentPrompt,
    DeploymentDocument,
    UploadedFile,
    DeploymentComplianceAnalysis,
)
from vora_shared.responses import error, success

logger = logging.getLogger(__name__)

router = APIRouter(tags=["compliance-agent"])
_background_tasks: set[asyncio.Task[None]] = set()


def _schedule_compliance_evaluation(dd_id: str) -> None:
    task = asyncio.create_task(evaluate_compliance_task(dd_id))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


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
        "Verify internal audits, management reviews, and customer satisfaction logs.",
    ),
    ("Change Management Agent", "Assess change management documentation and approvals."),
    ("Incident Response Agent", "Review incident response evidence and timelines."),
    ("General Compliance Agent", "Review general compliance guidelines and audits."),
]

from vora_shared.file_storage import ALLOWED_EXTENSIONS


def _utcnow_iso() -> str:
    return datetime.now(UTC).isoformat()


async def _ensure_default_agents() -> list[str]:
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


def _uploaded_to_dict(row: UploadedFile) -> dict[str, Any]:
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



@router.get("/agents")
async def list_agents():
    try:
        logger.info("[LIST-AGENTS] Fetching available agents")
        agents = await _ensure_default_agents()
        logger.info(f"[LIST-AGENTS] Retrieved {len(agents)} agents")
        return success(
            message=f"Returned {len(agents)} agents",
            data={"agents": agents, "total": len(agents)},
        )
    except Exception as exc:
        logger.exception("[LIST-AGENTS] Error")
        logger.exception("GET /agents failed")
        return error(str(exc), 500)


@router.get("/uploads")
async def list_uploads():
    try:
        logger.info("[LIST-UPLOADS] Fetching all uploaded files")
        async with session_scope() as session:
            rows = (
                (await session.execute(select(UploadedFile).order_by(UploadedFile.createdAt.desc())))
                .scalars()
                .all()
            )
            formatted = [_uploaded_to_dict(r) for r in rows]
        logger.info(f"[LIST-UPLOADS] Retrieved {len(formatted)} uploads")
        return success(
            message=f"Returned {len(formatted)} uploads",
            data={"total": len(formatted), "uploads": formatted},
        )
    except Exception as exc:
        logger.exception("[LIST-UPLOADS] Error")
        logger.exception("GET /uploads failed")
        return error(str(exc), 500)


def _format_control_item(item: dict[str, Any]) -> dict[str, Any]:
    """Ensure control_id is strictly the first key in the control dictionary."""
    if not isinstance(item, dict):
        return item
    return {
        "control_id": item.get("control_id"),
        "records": item.get("records", []),
    }


def _format_analysis_data(data_list: list) -> list:
    return [_format_control_item(item) for item in (data_list or [])]


@router.get("/output")
async def get_all_output():
    try:
        logger.info("[GET-OUTPUT] Fetching all deployment compliance analysis results")
        async with session_scope() as session:
            rows = (
                (await session.execute(select(DeploymentComplianceAnalysis).order_by(DeploymentComplianceAnalysis.createdAt.desc())))
                .scalars()
                .all()
            )
            # Transform to API format - return analysis_results directly as per your expected format
            data = []
            for r in rows:
                analysis_data = _format_analysis_data(r.analysis_results.get("data", []))
                if analysis_data:
                    data.append({
                        "id": r.id,
                        "deployment_document_id": r.deployment_document_id,
                        "data": analysis_data,
                        "total_controls": r.analysis_results.get("total_controls", len(analysis_data)),
                        "total_mapped_dps": r.analysis_results.get("total_mapped_dps", sum(len(item.get("records", [])) for item in analysis_data)),
                        "total_sections": r.analysis_results.get("total_sections", 1),
                        "status": r.analysis_results.get("status", "processed"),
                        "processed_at": r.analysis_results.get("processed_at") or (r.updatedAt.isoformat() if r.updatedAt else None),
                    })
            
        logger.info(f"[GET-OUTPUT] Retrieved {len(data)} deployment compliance analyses")
        return success(
            message=f"Returned {len(data)} deployment compliance analyses",
            data={"total": len(data), "data": data},
        )
    except Exception as exc:
        logger.exception("[GET-OUTPUT] Error")
        logger.exception("GET /output failed")
        return error(str(exc), 500)



@router.get("/output/by-document")
async def get_output_by_document():
    """Get compliance results grouped by deployment document. Each document with all its controls."""
    try:
        logger.info("[GET-OUTPUT-BY-DOC] Fetching compliance analyses grouped by deployment document")
        async with session_scope() as session:
            rows = (
                (await session.execute(select(DeploymentComplianceAnalysis).order_by(DeploymentComplianceAnalysis.createdAt.desc())))
                .scalars()
                .all()
            )

            # Group by deployment_document_id and merge analysis_results
            grouped = {}
            for row in rows:
                doc_id = row.deployment_document_id
                
                if doc_id not in grouped:
                    # Create initial structure with totals
                    analysis_data = _format_analysis_data(row.analysis_results.get("data", []))
                    grouped[doc_id] = {
                        "deployment_document_id": doc_id,
                        "deployment_framework_id": row.deployment_framework_id,
                        "deployment_framework_version": row.deployment_framework_version,
                        "framework_name": row.framework_name,
                        "framework_version": row.framework_version,
                        "assignment_framework_id": row.assignment_framework_id,
                        "data": analysis_data,
                        "total_controls": row.analysis_results.get("total_controls", len(analysis_data)),
                        "total_mapped_dps": row.analysis_results.get("total_mapped_dps", sum(len(item.get("records", [])) for item in analysis_data)),
                        "total_sections": row.analysis_results.get("total_sections", 1),
                        "status": row.analysis_results.get("status", "processed"),
                        "processed_at": row.analysis_results.get("processed_at") or (row.updatedAt.isoformat() if row.updatedAt else None),
                    }
                else:
                    # Merge analysis data
                    existing_data = grouped[doc_id].get("data", [])
                    new_data = _format_analysis_data(row.analysis_results.get("data", []))
                    
                    # Add unique controls from new_data
                    existing_control_ids = {item.get("control_id") for item in existing_data}
                    for control_item in new_data:
                        if control_item.get("control_id") not in existing_control_ids:
                            existing_data.append(control_item)
                            existing_control_ids.add(control_item.get("control_id"))
                    
                    # Update totals
                    grouped[doc_id]["data"] = existing_data
                    grouped[doc_id]["total_controls"] = len(existing_data)
                    grouped[doc_id]["total_mapped_dps"] = sum(len(item.get("records", [])) for item in existing_data)
                    # Keep the latest processed_at
                    new_processed_at = row.analysis_results.get("processed_at") or (row.updatedAt.isoformat() if row.updatedAt else None)
                    if new_processed_at:
                        grouped[doc_id]["processed_at"] = new_processed_at

            # Convert to list
            documents = list(grouped.values())
            logger.info(f"[GET-OUTPUT-BY-DOC] Retrieved {len(rows)} compliance analyses grouped into {len(documents)} documents")

            return success(
                message=f"Returned {len(documents)} documents with their compliance analyses",
                data={"total_documents": len(documents), "documents": documents},
            )
    except Exception as exc:
        logger.exception("[GET-OUTPUT-BY-DOC] Error")
        return error(str(exc), 500)



@router.get("/output/{control_id}")
async def get_output_by_control(control_id: str, deployment_document_id: str | None = None):
    """Get compliance analysis for a specific control.
    
    Optionally filter by deployment_document_id if provided.
    """
    try:
        logger.info(f"[GET-OUTPUT-CONTROL] Fetching compliance analysis | control_id={control_id} | deployment_document_id={deployment_document_id}")
        async with session_scope() as session:
            # Query DeploymentComplianceAnalysis table
            query = select(DeploymentComplianceAnalysis)
            
            # Filter by control_id from analysis_results
            rows = (await session.execute(query)).scalars().all()
            
            # Filter results where control_id appears in analysis_results.data
            matching_rows = []
            for row in rows:
                analysis_data = row.analysis_results.get("data", [])
                for control_data in analysis_data:
                    if control_data.get("control_id") == control_id:
                        # If deployment_document_id provided, filter by it
                        if deployment_document_id and row.deployment_document_id != deployment_document_id:
                            continue
                        matching_rows.append(row)
                        break
            
            if not matching_rows:
                logger.warning(f"[GET-OUTPUT-CONTROL] No analysis found | control_id={control_id}")
                return error(f"No compliance analysis found for control '{control_id}'", 404)
            
            # Return first match or all matches
            result_row = matching_rows[0]
            logger.info(f"[GET-OUTPUT-CONTROL] Found analysis | control_id={control_id}")
            
            return success(
                message=f"Found compliance analysis for control '{control_id}'",
                data={
                    "id": result_row.id,
                    "deployment_document_id": result_row.deployment_document_id,
                    "deployment_framework_id": result_row.deployment_framework_id,
                    "deployment_framework_version": result_row.deployment_framework_version,
                    "framework_name": result_row.framework_name,
                    "framework_version": result_row.framework_version,
                    "assignment_framework_id": result_row.assignment_framework_id,
                    "analysis_results": {
                        **result_row.analysis_results,
                        "data": _format_analysis_data(result_row.analysis_results.get("data", [])),
                    },
                    "processed_at": result_row.updatedAt.isoformat() if result_row.updatedAt else None,
                },
            )
    except Exception as exc:
        logger.exception(f"[GET-OUTPUT-CONTROL] Error for control {control_id}")
        return error(str(exc), 500)


@router.get("/status")
async def status():
    try:
        logger.info("[STATUS] Checking service status")
        agents = await _ensure_default_agents()
        logger.info(f"[STATUS] Agents initialized: {len(agents)}")
    except Exception:
        logger.exception("[STATUS] Agents fetch failed")
        agents = []

    compliance_count = 0
    uploaded_count = 0
    try:
        async with session_scope() as session:
            compliance_count = (
                await session.execute(select(func.count()).select_from(DeploymentComplianceAnalysis))
            ).scalar_one()
            uploaded_count = (
                await session.execute(select(func.count()).select_from(UploadedFile))
            ).scalar_one()
        logger.info(
            f"[STATUS] Database counts | deployment_compliance_analyses={compliance_count} | uploaded_files={uploaded_count}"
        )
    except Exception:
        logger.exception("[STATUS] Database counts query failed")

    settings = get_settings()
    evidence_folder = os.environ.get("UPLOAD_DIR", getattr(settings, "upload_dir", None) or "uploads")
    return success(
        message="Service status",
        data={
            "status": "running",
            "evidence_folder": evidence_folder,
            "available_agents": agents,
            "uploaded_files_count": uploaded_count,
            "compliance_records_count": compliance_count,
            "allowed_filetypes": list(ALLOWED_EXTENSIONS),
        },
    )


from app.services.agent_runner import evaluate_compliance_task


@router.post("/evaluate/{dd_id}")
async def evaluate_compliance_by_id(dd_id: str):
    logger.info(f"[API] Manual compliance evaluation requested for DeploymentDocument: {dd_id}")
    _schedule_compliance_evaluation(dd_id)
    return success(
        message="Compliance evaluation started in background",
        data={"dd_id": dd_id, "status": "processing"},
    )


@router.post("/evaluate")
async def evaluate_compliance(request: Request):
    dd_id = None
    try:
        body_bytes = await request.body()
        if body_bytes.strip():
            body = await request.json()
            dd_id = body.get("dd_id")
    except Exception:  # noqa: BLE001
        return error("Invalid JSON body", 400)

    if not dd_id:
        try:
            async with session_scope() as session:
                latest_dd = (
                    (
                        await session.execute(
                            select(DeploymentDocument).order_by(DeploymentDocument.createdAt.desc()).limit(1)
                        )
                    )
                    .scalars()
                    .first()
                )

                if latest_dd:
                    dd_id = latest_dd.id
                    logger.info(
                        f"[API] No dd_id provided. Auto-selected the latest DeploymentDocument: {dd_id}"
                    )
                else:
                    return error("No DeploymentDocument found in database to evaluate compliance.", 404)
        except Exception as exc:
            logger.exception("[API] Failed to retrieve latest DeploymentDocument")
            return error(f"Failed to auto-select document: {exc!s}", 500)

    logger.info(f"[API] Compliance evaluation requested via body for DeploymentDocument: {dd_id}")
    _schedule_compliance_evaluation(dd_id)
    return success(
        message="Compliance evaluation started in background",
        data={"dd_id": dd_id, "status": "processing"},
    )


@router.post("/evaluate-all")
async def evaluate_all_compliance():
    """Evaluate compliance for ALL deployment documents in the system."""
    try:
        async with session_scope() as session:
            all_dds = (
                (
                    await session.execute(
                        select(DeploymentDocument).order_by(DeploymentDocument.createdAt.desc())
                    )
                )
                .scalars()
                .all()
            )

            if not all_dds:
                return error("No DeploymentDocuments found in database to evaluate compliance.", 404)

            logger.info(
                f"[API-ALL] Starting compliance evaluation for ALL {len(all_dds)} DeploymentDocuments"
            )

            # Spawn task for each document
            for dd in all_dds:
                _schedule_compliance_evaluation(dd.id)

            return success(
                message=f"Compliance evaluation started in background for {len(all_dds)} documents",
                data={
                    "total_documents": len(all_dds),
                    "status": "processing",
                    "document_ids": [dd.id for dd in all_dds],
                },
            )
    except Exception as exc:
        logger.exception("[API-ALL] Failed to start bulk evaluation")
        return error(f"Failed to start bulk evaluation: {exc!s}", 500)
