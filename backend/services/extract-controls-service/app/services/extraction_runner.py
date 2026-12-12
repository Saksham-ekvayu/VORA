"""Async extraction / merge runners — no RabbitMQ; driven by WebSocket connect."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from openai import OpenAIError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import messages as msg
from vora_shared.config import get_settings
from vora_shared.database import session_scope
from vora_shared.file_storage import UPLOAD_BASE_PATH
from vora_shared.ids import new_id
from vora_shared.models import (
    DeploymentDocument,
    DeploymentFramework,
    DocumentExtraction,
    Framework,
)

from app.services.control_extractor import (
    extract_deployment_controls,
    extract_framework_controls,
)
from app.services.control_postprocessor import convert_to_section_structure
from app.services.document_loader import load_document_chunks

logger = logging.getLogger(__name__)

MSG_EXTRACTION_COMPLETED = "Extraction completed"
MSG_DEPLOYMENT_EXTRACTION_COMPLETED = "Deployment framework extraction completed"
UPLOADS_PREFIX = "/uploads/"


def _utcnow() -> datetime:
    return datetime.now(UTC)


def iso_now(dt: datetime | None = None) -> str:
    return (dt or _utcnow()).isoformat()


def _status_history(
    uploaded: str, processing: str, completed: str | None = None, failed: str | None = None
) -> dict[str, Any]:
    history = [
        {
            "status": "uploaded",
            "timestamp": uploaded,
            "message": msg.DOCUMENT_EXTRACTION_MESSAGES["DOCUMENT_UPLOADED"],
        },
        {
            "status": "processing",
            "timestamp": processing,
            "message": msg.DOCUMENT_EXTRACTION_MESSAGES["EXTRACTION_IN_PROGRESS"],
        },
    ]
    if failed:
        history.append(
            {
                "status": "failed",
                "timestamp": failed,
                "message": msg.DOCUMENT_EXTRACTION_MESSAGES["EXTRACTION_FAILED"],
            }
        )
        return {
            "processing_time_seconds": 0,
            "completed_at": failed,
            "history": history,
        }
    completed = completed or iso_now()
    history.append({"status": "completed", "timestamp": completed, "message": MSG_EXTRACTION_COMPLETED})
    try:
        start = datetime.fromisoformat(uploaded)
        end = datetime.fromisoformat(completed)
        elapsed = max(0.0, (end - start).total_seconds())
    except (ValueError, TypeError):
        elapsed = 1.0
    return {
        "processing_time_seconds": elapsed,
        "completed_at": completed,
        "history": history,
    }


async def _update_framework_ai_status(
    session: Any,
    framework_id: str,
    file_id: str,
    status_data: dict[str, Any],
    replace: bool = False,
) -> None:
    fw = await session.get(Framework, framework_id)
    if not fw:
        return
    documents = list(fw.documents or [])
    idx = next(
        (i for i, doc in enumerate(documents) if isinstance(doc, dict) and str(doc.get("fileId")) == file_id),
        None,
    )
    if idx is None:
        return

    document = dict(documents[idx])
    file_hash = str(document.get("fileHash") or "")
    existing_ai = document.get("aiExtractionId")
    existing_id = existing_ai if isinstance(existing_ai, str) else None

    # Get or create DocumentExtraction
    extraction = await get_or_create_doc_extraction(session, file_hash, existing_id)

    if replace:
        extraction.aiExtraction = status_data
    else:
        ai = dict(extraction.aiExtraction or {})
        ai.update(status_data)
        extraction.aiExtraction = ai

    document["aiExtractionId"] = str(extraction.id)
    documents[idx] = document
    fw.documents = documents
    flag_modified(fw, "documents")
    session.add(fw)


def _apply_ai_status(extraction: Any, status_data: dict[str, Any], replace: bool) -> None:
    if replace:
        extraction.aiExtraction = status_data
        return
    ai = dict(extraction.aiExtraction or {})
    ai.update(status_data)
    extraction.aiExtraction = ai


def _find_deployment_document(
    packages: list[Any], pkg_ver: str, file_id: str
) -> tuple[int, int, dict[str, Any]] | None:
    for package_index, package in enumerate(packages):
        if not isinstance(package, dict) or package.get("packageVersion") != pkg_ver:
            continue
        for document_index, document in enumerate(package.get("documents") or []):
            if isinstance(document, dict) and str(document.get("fileId")) == file_id:
                return package_index, document_index, document
    return None


@dataclass(frozen=True)
class DeploymentExtractionStatus:
    framework_id: str
    package_version: str
    file_id: str
    status_data: dict[str, Any]
    replace: bool = False


async def _update_deployment_framework_ai_status(
    session: Any,
    status: DeploymentExtractionStatus,
) -> None:
    df = await session.get(DeploymentFramework, status.framework_id)
    if not df:
        return

    packages = list(df.packages or [])
    location = _find_deployment_document(packages, status.package_version, status.file_id)
    if location is None:
        return

    package_index, document_index, document = location
    file_hash = str(document.get("fileHash") or "")
    existing_ai = document.get("aiExtraction")
    existing_id = existing_ai if isinstance(existing_ai, str) else None
    extraction = await get_or_create_doc_extraction(session, file_hash, existing_id)
    _apply_ai_status(extraction, status.status_data, status.replace)

    document["aiExtraction"] = extraction.id
    package = packages[package_index]
    documents = list(package.get("documents") or [])
    documents[document_index] = document
    package["documents"] = documents
    packages[package_index] = package
    df.packages = packages
    flag_modified(df, "packages")
    session.add(df)


async def update_deployment_framework_merge_document_status(
    session: Any, df_id: str, pkg_ver: str, merge_id: str | None
) -> None:

    df = await session.get(DeploymentFramework, df_id)
    if not df:
        return

    packages = list(df.packages or [])
    updated = False

    for p_idx, pkg in enumerate(packages):
        if not isinstance(pkg, dict) or pkg.get("packageVersion") != pkg_ver:
            continue

        pkg["mergeDocument"] = merge_id
        packages[p_idx] = pkg
        updated = True
        break

    if updated:
        df.packages = packages
        flag_modified(df, "packages")
        session.add(df)


async def _get_framework_file_info(
    framework_id: str, file_id: str, uploaded_ts: str
) -> tuple[str | None, str | None, str | None]:
    async with session_scope() as session:
        framework = await session.get(Framework, framework_id)
        if not framework:
            logger.error("[EXTRACT] Framework not found: %s", framework_id)
            return None, None, None
        file_info = next(
            (
                version
                for version in (framework.documents or [])
                if isinstance(version, dict) and str(version.get("fileId")) == file_id
            ),
            None,
        )
        if not file_info:
            logger.error("[EXTRACT] File not found in framework: %s", file_id)
            return None, None, None
        file_path = file_info.get("fileUrl")
        file_hash = file_info.get("fileHash")
        await _update_framework_ai_status(
            session,
            framework_id,
            file_id,
            {
                "status": "processing",
                "timestamp": uploaded_ts,
                "message": msg.DOCUMENT_EXTRACTION_MESSAGES["FRAMEWORK_AI_EXTRACTION_IN_PROGRESS"],
            },
        )
        return file_path, file_hash, None


async def _extract_framework_payload(chunks: list, framework_id: str) -> dict[str, Any]:
    controls_flat = await asyncio.to_thread(extract_framework_controls, chunks, framework_id)
    single_controls_structured = await asyncio.to_thread(
        convert_to_section_structure, controls_flat, resource_type="framework"
    )

    single_total_controls = sum(len(section.get("controls", [])) for section in single_controls_structured)
    single_controls_payload = {
        "total_controls": single_total_controls,
        "total_sections": len(single_controls_structured),
        "controls_data": single_controls_structured,
    }

    return single_controls_payload


def _build_framework_extraction_data(
    controls_payload: dict[str, Any],
    uploaded_ts: str,
) -> tuple[dict[str, Any], str]:
    completed_ts = iso_now()
    history = _status_history(uploaded_ts, uploaded_ts, completed_ts)
    extraction_data = {
        "status": "extracted",
        "timestamp": completed_ts,
        "message": msg.DOCUMENT_EXTRACTION_MESSAGES["FRAMEWORK_AI_EXTRACTION_COMPLETED"],
        "statusHistory": {
            "processingTimeSeconds": history["processing_time_seconds"],
            "completedAt": history["completed_at"],
            "history": [
                {
                    "status": ("extracted" if item["status"] == "completed" else item["status"]),
                    "timestamp": item["timestamp"],
                    "message": item.get("message"),
                }
                for item in history["history"]
            ],
        },
        "controls": controls_payload,
    }
    return extraction_data, completed_ts


async def _save_framework_extraction(
    framework_id: str,
    file_id: str,
    file_hash: str | None,
    single_extraction_data: dict[str, Any],
) -> None:
    async with session_scope() as session:
        await _update_framework_ai_status(
            session, framework_id, file_id, single_extraction_data, replace=True
        )
        if file_hash:
            doc_extraction = await get_or_create_doc_extraction(session, file_hash, None)
            doc_extraction.aiExtraction = single_extraction_data
            session.add(doc_extraction)
            await session.flush()
            await session.commit()


async def _get_deployment_framework_file_info(
    df_id: str, pkg_ver: str, file_id: str, uploaded_ts: str
) -> tuple[str | None, str | None]:
    async with session_scope() as session:
        deployment_framework = await session.get(DeploymentFramework, df_id)
        if not deployment_framework:
            logger.error("[DEPLOYMENT-EXTRACT] Deployment Framework not found: %s", df_id)
            return None, None
        package = next(
            (
                item
                for item in (deployment_framework.packages or [])
                if isinstance(item, dict) and item.get("packageVersion") == pkg_ver
            ),
            None,
        )
        if not package:
            logger.error("[DEPLOYMENT-EXTRACT] Package not found: %s", pkg_ver)
            return None, None
        file_info = next(
            (
                document
                for document in (package.get("documents") or [])
                if isinstance(document, dict) and str(document.get("fileId")) == file_id
            ),
            None,
        )
        if not file_info:
            logger.error("[DEPLOYMENT-EXTRACT] File not found in package: %s", file_id)
            return None, None
        file_path = file_info.get("fileUrl")
        if file_path and file_path.startswith(UPLOADS_PREFIX):

            relative = file_path.replace(UPLOADS_PREFIX, "", 1)
            file_path = str((Path(UPLOAD_BASE_PATH) / relative).resolve())
        await _update_deployment_framework_ai_status(
            session,
            DeploymentExtractionStatus(
                framework_id=df_id,
                package_version=pkg_ver,
                file_id=file_id,
                status_data={
                    "status": "processing",
                    "timestamp": uploaded_ts,
                    "message": msg.DOCUMENT_EXTRACTION_MESSAGES[
                        "DEPLOYMENT_FRAMEWORK_AI_EXTRACTION_IN_PROGRESS"
                    ],
                },
            ),
        )
        return file_path, file_info.get("fileHash")


async def _extract_deployment_payload(
    chunks: list[str],
) -> tuple[dict[str, Any], int]:
    controls_flat = await asyncio.to_thread(extract_deployment_controls, chunks)
    controls_structured = await asyncio.to_thread(
        convert_to_section_structure, controls_flat, resource_type="deployment"
    )
    total_controls = sum(len(section.get("controls", [])) for section in controls_structured)
    return {
        "total_controls": total_controls,
        "total_sections": len(controls_structured),
        "controls_data": controls_structured,
    }, total_controls


def _build_deployment_extraction_data(
    controls_payload: dict[str, Any], uploaded_ts: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    completed_ts = iso_now()
    history = _status_history(uploaded_ts, uploaded_ts, completed_ts)
    return {
        "status": "extracted",
        "timestamp": completed_ts,
        "message": MSG_DEPLOYMENT_EXTRACTION_COMPLETED,
        "statusHistory": {
            "processingTimeSeconds": history["processing_time_seconds"],
            "completedAt": history["completed_at"],
            "history": [
                {
                    "status": ("extracted" if item["status"] == "completed" else item["status"]),
                    "timestamp": item["timestamp"],
                    "message": item.get("message"),
                }
                for item in history["history"]
            ],
        },
        "controls": controls_payload,
    }, history


async def _save_deployment_extraction(
    df_id: str,
    pkg_ver: str,
    file_id: str,
    file_hash: str | None,
    extraction_data: dict[str, Any],
) -> None:
    async with session_scope() as session:
        await _update_deployment_framework_ai_status(
            session,
            DeploymentExtractionStatus(
                framework_id=df_id,
                package_version=pkg_ver,
                file_id=file_id,
                status_data=extraction_data,
                replace=True,
            ),
        )
        if file_hash:
            doc_extraction = await get_or_create_doc_extraction(session, file_hash, None)
            doc_extraction.aiExtraction = extraction_data
            session.add(doc_extraction)
            await session.flush()
            await session.commit()


async def run_framework_extraction(framework_id: str, file_id: str) -> None:
    """Load Framework, extract controls using AI, save to document_extraction table"""
    framework_id = str(framework_id).strip()
    file_id = str(file_id).strip()
    uploaded_ts = iso_now()

    logger.info("%s", "=" * 80)
    logger.info("[EXTRACT-START] Framework Extraction Started")
    logger.info("  Framework ID: %s", framework_id)
    logger.info("  File ID: %s", file_id)
    logger.info("  Timestamp: %s", uploaded_ts)
    logger.info("%s", "=" * 80)

    try:
        file_path, file_hash, _ = await _get_framework_file_info(framework_id, file_id, uploaded_ts)
        if not file_path:
            return
        chunks = await asyncio.to_thread(load_document_chunks, file_path)
        if not chunks:
            async with session_scope() as session:
                await _update_framework_ai_status(
                    session,
                    framework_id,
                    file_id,
                    {
                        "status": "failed",
                        "timestamp": iso_now(),
                        "message": msg.DOCUMENT_EXTRACTION_MESSAGES["FAILED_TO_EXTRACT_TEXT"],
                    },
                )
            return
        single_controls_payload = await _extract_framework_payload(chunks, framework_id)
        total_controls = single_controls_payload["total_controls"]
        single_extraction_data, completed_ts = _build_framework_extraction_data(
            single_controls_payload, uploaded_ts
        )
        await _save_framework_extraction(framework_id, file_id, file_hash, single_extraction_data)
        logger.info(
            "[EXTRACT-SUCCESS] Framework extraction complete | controls=%s | sections=%s | completed=%s",
            total_controls,
            single_controls_payload["total_sections"],
            completed_ts,
        )

    except (
        SQLAlchemyError,
        OpenAIError,
        httpx.HTTPError,
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        LookupError,
    ) as exc:
        logger.error("%s", "=" * 80)
        logger.error("[EXTRACT-ERROR] Framework extraction failed!")
        logger.error("  Framework ID: %s", framework_id)
        logger.error("  File ID: %s", file_id)
        logger.error("%s", "=" * 80)
        logger.exception("[EXTRACT] Framework extraction failed")

        fail_ts = iso_now()
        try:
            async with session_scope() as session:
                await _update_framework_ai_status(
                    session,
                    framework_id,
                    file_id,
                    {
                        "status": "failed",
                        "timestamp": fail_ts,
                        "message": f"Extraction failed: {exc!s}",
                    },
                )
                logger.info("[EXTRACT] Updated status to 'failed' in database")
        except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError):
            logger.exception("[EXTRACT] Failed to update status in database")


async def run_deployment_framework_extraction(df_id: str, pkg_ver: str, file_id: str) -> None:
    """Extract controls from deployment framework document."""
    df_id = str(df_id).strip()
    pkg_ver = str(pkg_ver).strip()
    file_id = str(file_id).strip()
    uploaded_ts = iso_now()

    logger.info("%s", "=" * 80)
    logger.info("[DEPLOYMENT-EXTRACT-START] Deployment Framework Extraction Started")
    logger.info("  Deployment Framework ID: %s", df_id)
    logger.info("  Package Version: %s", pkg_ver)
    logger.info("  File ID: %s", file_id)
    logger.info("  Timestamp: %s", uploaded_ts)
    logger.info("%s", "=" * 80)

    try:
        file_path, file_hash = await _get_deployment_framework_file_info(df_id, pkg_ver, file_id, uploaded_ts)
        if not file_path:
            return
        chunks = await asyncio.to_thread(load_document_chunks, file_path)
        if not chunks:
            logger.error("[DEPLOYMENT-EXTRACT] No text extracted from document")
            return
        controls_payload, total_controls = await _extract_deployment_payload(chunks)
        extraction_data, history = _build_deployment_extraction_data(controls_payload, uploaded_ts)
        await _save_deployment_extraction(df_id, pkg_ver, file_id, file_hash, extraction_data)
        logger.info(
            "[DEPLOYMENT-EXTRACT-SUCCESS] Extraction complete | controls=%s | sections=%s | processing_time=%.2fs",
            total_controls,
            controls_payload["total_sections"],
            history["processing_time_seconds"],
        )

    except (
        SQLAlchemyError,
        OpenAIError,
        httpx.HTTPError,
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        LookupError,
    ) as exc:
        logger.error("%s", "=" * 80)
        logger.error("[DEPLOYMENT-EXTRACT-ERROR] Deployment Framework extraction failed!")
        logger.error("  Deployment Framework ID: %s", df_id)
        logger.error("  Package Version: %s", pkg_ver)
        logger.error("  File ID: %s", file_id)
        logger.error("%s", "=" * 80)
        logger.exception("[DEPLOYMENT-EXTRACT] Deployment Framework extraction failed")

        fail_ts = iso_now()
        try:
            async with session_scope() as session:
                await _update_deployment_framework_ai_status(
                    session,
                    DeploymentExtractionStatus(
                        framework_id=df_id,
                        package_version=pkg_ver,
                        file_id=file_id,
                        status_data={
                            "status": "failed",
                            "timestamp": fail_ts,
                            "message": f"Extraction failed: {exc!s}",
                        },
                    ),
                )
                logger.info("[DEPLOYMENT-EXTRACT] Updated status to 'failed' in database")
        except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError):
            logger.exception("[DEPLOYMENT-EXTRACT] Failed to update status in database")


async def _get_or_create_deployment_doc_extraction(
    session: AsyncSession, file_hash: str | None, extraction_id: Any, uploaded_ts: str
) -> DocumentExtraction | None:
    doc_extraction = None
    if extraction_id:
        doc_extraction = await session.get(DocumentExtraction, str(extraction_id))
    if not doc_extraction and file_hash:
        doc_extraction = (
            await session.execute(select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash))
        ).scalar_one_or_none()
    if not doc_extraction and file_hash:
        doc_extraction = DocumentExtraction(
            id=new_id(),
            fileHash=file_hash,
            aiExtraction={
                "status": "processing",
                "timestamp": uploaded_ts,
                "message": msg.DOCUMENT_EXTRACTION_MESSAGES["DEPLOYMENT_DOCUMENT_AI_EXTRACTION_IN_PROGRESS"],
            },
        )
        session.add(doc_extraction)
        await session.flush()
    return doc_extraction


def _resolve_deployment_doc_path(file_path: str | None) -> str | None:
    if file_path and file_path.startswith(UPLOADS_PREFIX):
        relative = file_path.replace(UPLOADS_PREFIX, "", 1)
        return str((Path(UPLOAD_BASE_PATH) / relative).resolve())
    return file_path


async def _prepare_deployment_document(
    dd_id: str, file_id: str, uploaded_ts: str
) -> tuple[str | None, str | None, str | None, dict[str, Any] | None]:

    async with session_scope() as session:
        deployment_document = await session.get(DeploymentDocument, dd_id)
        if not deployment_document:
            logger.error("[DD-EXTRACT] Deployment Document not found: %s", dd_id)
            return None, None, None, None
        doc_data = deployment_document.document or {}
        if not isinstance(doc_data, dict) or str(doc_data.get("fileId")) != file_id:
            logger.error("[DD-EXTRACT] File ID mismatch or invalid document data")
            return None, None, None, None
        file_hash = doc_data.get("fileHash")
        doc_extraction = await _get_or_create_deployment_doc_extraction(
            session, file_hash, doc_data.get("aiExtraction"), uploaded_ts
        )
        if not doc_extraction:
            logger.error("[DD-EXTRACT] DocumentExtraction not found or created for dd_id: %s", dd_id)
            return None, None, None, None

        if doc_data.get("aiExtraction") != doc_extraction.id:
            doc_data["aiExtraction"] = doc_extraction.id
            deployment_document.document = doc_data
            flag_modified(deployment_document, "document")
            session.add(deployment_document)

        ai_ext = doc_extraction.aiExtraction or {}
        status = ai_ext.get("status") if isinstance(ai_ext, dict) else None
        if status not in ("pending", "failed", "processing"):
            logger.info("[DD-EXTRACT] Extraction status is %s, skipping.", status)
            return None, None, None, None
        file_path = _resolve_deployment_doc_path(doc_data.get("fileUrl"))
        updated_ai_ext = dict(ai_ext)
        updated_ai_ext.update(
            {
                "status": "processing",
                "timestamp": uploaded_ts,
                "message": msg.DOCUMENT_EXTRACTION_MESSAGES["DEPLOYMENT_DOCUMENT_AI_EXTRACTION_IN_PROGRESS"],
            }
        )
        doc_extraction.aiExtraction = updated_ai_ext
        session.add(doc_extraction)
        await session.commit()
        return file_path, str(doc_extraction.id), file_hash, doc_data


async def _extract_deployment_document_payload(
    file_path: str, uploaded_ts: str, file_id: str, file_hash: str | None, doc_data: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any], int]:
    chunks = await asyncio.to_thread(load_document_chunks, file_path)
    if not chunks:
        raise ValueError(msg.DOCUMENT_EXTRACTION_MESSAGES["NO_TEXT_EXTRACTED"])
    controls_flat = await asyncio.to_thread(extract_deployment_controls, chunks)
    controls_structured = await asyncio.to_thread(
        convert_to_section_structure, controls_flat, resource_type="deployment"
    )
    total_controls = sum(len(section.get("controls", [])) for section in controls_structured)
    controls_payload = {
        "total_controls": total_controls,
        "total_sections": len(controls_structured),
        "controls_data": controls_structured,
    }
    completed_ts = iso_now()
    history = _status_history(uploaded_ts, uploaded_ts, completed_ts)
    extraction_data = {
        "status": "extracted",
        "timestamp": completed_ts,
        "message": msg.DOCUMENT_EXTRACTION_MESSAGES["DEPLOYMENT_DOCUMENT_AI_EXTRACTION_COMPLETED"],
        "statusHistory": {
            "processingTimeSeconds": history["processing_time_seconds"],
            "completedAt": history["completed_at"],
            "history": [
                {
                    "status": "extracted" if item["status"] == "completed" else item["status"],
                    "timestamp": item["timestamp"],
                    "message": item.get("message"),
                }
                for item in history["history"]
            ],
        },
        "controls": controls_payload,
        "document": {
            "fileId": file_id,
            "fileHash": file_hash,
            "fileUrl": file_path,
            "fileSize": doc_data.get("fileSize"),
            "fileType": doc_data.get("fileType"),
            "originalFileName": doc_data.get("originalFileName"),
            "uploadedAt": doc_data.get("uploadedAt"),
        },
    }
    return extraction_data, history, total_controls


async def _trigger_compliance_agent_for_dd(dd_id: str) -> None:
    try:
        settings = get_settings()
        compliance_agent_api_url = f"{settings.gateway_url}/api/compliance-agent/evaluate/{dd_id}"

        logger.info("[DD-EXTRACT] Triggering compliance agent at: %s", compliance_agent_api_url)

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(compliance_agent_api_url)

        if response.status_code in (200, 201, 202):
            logger.info("[DD-EXTRACT] Triggered compliance agent for dd_id: %s", dd_id)
        else:
            logger.warning("[DD-EXTRACT] Compliance agent returned status: %s", response.status_code)
    except (httpx.HTTPError, OSError, RuntimeError, ValueError) as exc:
        logger.warning("[DD-EXTRACT] Could not reach compliance agent service: %s", exc)


async def _save_deployment_document_extraction(
    dd_id: str, extraction_id: str, extraction_data: dict[str, Any]
) -> None:
    async with session_scope() as session:
        doc_extraction = await session.get(DocumentExtraction, extraction_id)
        if doc_extraction:
            doc_extraction.aiExtraction = extraction_data
            session.add(doc_extraction)
            await session.flush()
            await session.commit()
            logger.info("[DD-EXTRACT] Saved to document_extractions table")

    await _trigger_compliance_agent_for_dd(dd_id)


async def _mark_deployment_document_failed(extraction_id: str, message: str) -> None:
    async with session_scope() as session:
        doc_extraction = await session.get(DocumentExtraction, extraction_id)
        if not doc_extraction:
            return
        ai_data = dict(doc_extraction.aiExtraction or {})
        ai_data.update({"status": "failed", "timestamp": iso_now(), "message": message})
        doc_extraction.aiExtraction = ai_data
        session.add(doc_extraction)
        await session.commit()


async def run_deployment_document_extraction(dd_id: str, file_id: str) -> None:
    """Load DeploymentDocument and run extraction when pending or failed."""
    dd_id = str(dd_id).strip()
    file_id = str(file_id).strip()
    uploaded_ts = iso_now()
    extraction_id: str | None = None
    try:
        file_path, extraction_id, file_hash, doc_data = await _prepare_deployment_document(
            dd_id, file_id, uploaded_ts
        )
        if not file_path or not extraction_id or not doc_data:
            logger.info(
                "[DD-EXTRACT] Extraction already ready or skipped for dd_id=%s. Triggering compliance agent...",
                dd_id,
            )
            await _trigger_compliance_agent_for_dd(dd_id)
            return
        extraction_data, history, total_controls = await _extract_deployment_document_payload(
            file_path, uploaded_ts, file_id, file_hash, doc_data
        )
        await _save_deployment_document_extraction(dd_id, extraction_id, extraction_data)
        logger.info(
            "[DD-EXTRACT-SUCCESS] Complete | dd_id=%s | controls=%s | processing_time=%.2fs",
            dd_id,
            total_controls,
            history["processing_time_seconds"],
        )
    except (
        SQLAlchemyError,
        OpenAIError,
        httpx.HTTPError,
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        LookupError,
    ) as exc:
        logger.exception("[DD-EXTRACT-ERROR] Deployment document extraction failed")
        if extraction_id:
            try:
                await _mark_deployment_document_failed(extraction_id, f"Extraction failed: {exc!s}")
            except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError):
                logger.exception("[DD-EXTRACT] Failed to update status in database")


async def get_or_create_doc_extraction(
    session: Any, file_hash: str, existing_id: str | None = None
) -> DocumentExtraction:
    """Get or create a DocumentExtraction record by file hash"""
    existing = (
        await session.execute(select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash))
    ).scalar_one_or_none()

    if existing:
        return existing

    doc_extraction = DocumentExtraction(
        id=existing_id or new_id(),
        fileHash=file_hash,
        aiExtraction={
            "status": "processing",
            "timestamp": iso_now(),
            "message": msg.DOCUMENT_EXTRACTION_MESSAGES["PROCESSING"],
        },
    )
    session.add(doc_extraction)
    await session.flush()
    return doc_extraction


# ---------------------------------------------------------------------------
