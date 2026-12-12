"""Helpers for extract-controls routes."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import messages as msg
from vora_shared.data_format import utcnow
from vora_shared.database import session_scope
from vora_shared.deployment_package import is_package_locked_for_review
from vora_shared.framework_access import (
    AssignedFrameworkValidationOptions,
    is_framework_approved,
    is_framework_category_active,
    validate_assigned_framework_state,
    validate_framework_category_access,
)
from vora_shared.ids import new_id
from vora_shared.models import (
    DeploymentDocument,
    DeploymentFramework,
    DocumentExtraction,
    Framework,
)
from vora_shared.responses import error, not_found, success

from app.services.extraction_runner import (
    _update_framework_ai_status,
    run_deployment_document_extraction,
    run_deployment_framework_extraction,
    run_framework_extraction,
)

logger = logging.getLogger(__name__)

CREATING_DOCUMENT_EXTRACTION_LOG = "[API] Creating document_extraction entry with status=processing..."
_background_tasks: set[asyncio.Task[Any]] = set()


def iso_now(dt: datetime | None = None) -> str:
    return (dt or utcnow()).isoformat()


def serialize_dt(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def build_pending_extraction_payload(status_message: str) -> dict[str, Any]:
    ts = iso_now()
    return {
        "status": "pending",
        "timestamp": ts,
        "message": status_message,
        "statusHistory": {
            "processingTimeSeconds": 0,
            "completedAt": None,
            "history": [
                {
                    "status": "pending",
                    "timestamp": ts,
                    "message": msg.DOCUMENT_EXTRACTION_MESSAGES["EXTRACTION_RESET_FOR_RETRY"],
                }
            ],
        },
    }


def queue_background_task(coro: Any, log_label: str) -> None:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    logger.info(log_label)


async def get_framework_file_hash(framework_id: str, file_id: str):
    async with session_scope() as session:
        framework = await session.get(Framework, framework_id)
        if not framework:
            return None, not_found(
                msg.format_message(msg.FRAMEWORK_FILE_MESSAGES["FRAMEWORK_NOT_FOUND_ID"], id=framework_id)
            )

        file_info = next(
            (
                document_entry
                for document_entry in (framework.documents or [])
                if isinstance(document_entry, dict) and str(document_entry.get("fileId")) == file_id
            ),
            None,
        )
        if not file_info:
            return None, not_found(
                msg.format_message(msg.FRAMEWORK_FILE_MESSAGES["FILE_NOT_FOUND_IN_FRAMEWORK"], fileId=file_id)
            )

        file_hash = file_info.get("fileHash")
        logger.debug("[API] File found | hash=%s", file_hash)
        return file_hash, None


async def validate_framework_change(session, framework, ctx):
    if is_framework_approved(framework):
        return error(msg.FRAMEWORK_MESSAGES["APPROVED_FRAMEWORK_IMMUTABLE"], 409)
    if not await is_framework_category_active(session, framework.frameworkCategoryId):
        return error(msg.FRAMEWORK_MESSAGES["APPROVED_CATEGORY_UNAVAILABLE"], 409)
    if not ctx:
        return None
    access_error = await validate_framework_category_access(session, framework.frameworkCategoryId, ctx.user)
    messages = {
        "role_forbidden": "GLOBAL_EXPERT_MANAGE_ONLY",
        "category_access_denied": "CATEGORY_ACCESS_DENIED",
        "category_not_found": "CATEGORY_NOT_FOUND",
        "category_inactive": "CATEGORY_INACTIVE",
    }
    if not access_error:
        return None
    status_code = 403 if access_error in {"role_forbidden", "category_access_denied"} else 409
    return error(msg.FRAMEWORK_MESSAGES[messages[access_error]], status_code)


async def validate_assignment_active(session, deployment_framework, tenant_id):
    assignment_id = str(deployment_framework.assignedFrameworkId or "")
    if not assignment_id or assignment_id == str(deployment_framework.id):
        return None
    code = await validate_assigned_framework_state(
        session,
        assignment_id,
        tenant_id,
        AssignedFrameworkValidationOptions(require_finalized=True, for_write=True),
    )
    messages = {
        "assignment_not_found": "ASSIGNED_FRAMEWORK_NOT_FOUND",
        "assignment_revoked": "ASSIGNED_FRAMEWORK_REVOKED",
        "assignment_inactive": "ASSIGNED_FRAMEWORK_INACTIVE",
        "assignment_not_finalized": "ASSIGNED_FRAMEWORK_NOT_FINALIZED",
    }
    return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES[messages[code]], 409) if code else None


async def prepare_document_extraction(file_hash: Any, framework_id: str, file_id: str):
    if not file_hash:
        return None, None

    async with session_scope() as session:
        logger.debug(CREATING_DOCUMENT_EXTRACTION_LOG)
        existing = (
            await session.execute(select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash))
        ).scalar_one_or_none()

        if existing:
            ai_data = existing.aiExtraction or {}
            if ai_data.get("status") == "processing":
                logger.debug("[API]  Extraction already in progress | id=%s", existing.id)
                return None, success(
                    message=msg.DOCUMENT_EXTRACTION_MESSAGES["EXTRACTION_ALREADY_IN_PROGRESS"],
                    data={
                        "framework_id": framework_id,
                        "file_id": file_id,
                        "file_hash": file_hash,
                        "extraction_id": existing.id,
                        "status": "processing",
                    },
                )
            if ai_data.get("status") in ["extracted", "completed"]:
                await _update_framework_ai_status(session, framework_id, file_id, ai_data, replace=True)
                await session.flush()
                return None, success(
                    message=msg.DOCUMENT_EXTRACTION_MESSAGES["FRAMEWORK_EXTRACTION_STARTED"],
                    data={
                        "framework_id": framework_id,
                        "file_id": file_id,
                        "file_hash": file_hash,
                        "extraction_id": existing.id,
                        "status": ai_data.get("status"),
                    },
                )

            logger.debug("[API] Using existing document_extraction | id=%s", existing.id)
            return existing.id, None

        doc_extraction = DocumentExtraction(
            id=new_id(),
            fileHash=file_hash,
            aiExtraction={
                "status": "processing",
                "timestamp": iso_now(),
                "message": msg.DOCUMENT_EXTRACTION_MESSAGES["AI_EXTRACTION_IN_PROGRESS"],
            },
        )
        session.add(doc_extraction)
        await session.flush()
        logger.debug("[API] Created document_extraction | id=%s", doc_extraction.id)
        return doc_extraction.id, None


def queue_framework_extraction(framework_id: str, file_id: str) -> None:
    queue_background_task(run_framework_extraction(framework_id, file_id), "[API] Extraction task queued")


async def load_document_extractions(session, documents: list[dict]) -> list[DocumentExtraction]:
    extraction_ids = [d.get("aiExtractionId") for d in documents if d.get("aiExtractionId")]
    file_hashes = [d.get("fileHash") for d in documents if d.get("fileHash")]
    if not extraction_ids and not file_hashes:
        return []

    return list(
        (
            await session.execute(
                select(DocumentExtraction).where(
                    or_(
                        DocumentExtraction.id.in_(extraction_ids or [""]),
                        DocumentExtraction.fileHash.in_(file_hashes or [""]),
                    )
                )
            )
        )
        .scalars()
        .all()
    )


def validate_merge_document_statuses(
    documents: list[dict], extractions: list[DocumentExtraction]
) -> Any | None:
    by_id = {e.id: e for e in extractions}
    by_hash = {e.fileHash: e for e in extractions}
    statuses = []
    for d in documents:
        matched = by_id.get(d.get("aiExtractionId")) or by_hash.get(d.get("fileHash"))
        status = (matched.aiExtraction or {}).get("status") if matched else "pending"
        statuses.append(status)

    if any(s not in {"extracted", "completed"} for s in statuses):
        if "failed" in statuses:
            return error(msg.DOCUMENT_EXTRACTION_MESSAGES["DOCUMENT_EXTRACTION_FAILED_BEFORE_MERGE"], 400)
        return error(msg.DOCUMENT_EXTRACTION_MESSAGES["DOCUMENT_EXTRACTION_PENDING_BEFORE_MERGE"], 400)
    return None


async def validate_framework_documents_for_merge(
    session, framework_id: str, ctx
) -> tuple[Framework | None, Any | None]:
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return None, not_found(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])
    failure = await validate_framework_change(session, framework, ctx)
    if failure:
        return None, failure
    documents = [d for d in (framework.documents or []) if isinstance(d, dict)]
    if not documents:
        return None, error(msg.DOCUMENT_EXTRACTION_MESSAGES["FRAMEWORK_HAS_NO_DOCUMENTS"], 400)

    extractions = await load_document_extractions(session, documents)
    status_error = validate_merge_document_statuses(documents, extractions)
    if status_error:
        return None, status_error

    return framework, None


async def get_deployment_framework_file_hash(df_id: str, pkg_ver: str, file_id: str):
    async with session_scope() as session:
        deployment_framework = await session.get(DeploymentFramework, df_id)
        if not deployment_framework:
            return None, not_found(
                msg.format_message(
                    msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DEPLOYMENT_FRAMEWORK_NOT_FOUND_ID"], id=df_id
                )
            )

        package = next(
            (
                package
                for package in (deployment_framework.packages or [])
                if isinstance(package, dict) and package.get("packageVersion") == pkg_ver
            ),
            None,
        )
        if not package:
            return None, not_found(
                msg.format_message(
                    msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_NOT_FOUND_IN_DF"], packageVersion=pkg_ver
                )
            )
        if is_package_locked_for_review(package):
            return None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_LOCKED_FOR_REVIEW"], 403)

        file_info = next(
            (
                document
                for document in (package.get("documents") or [])
                if isinstance(document, dict) and str(document.get("fileId")) == file_id
            ),
            None,
        )
        if not file_info:
            return None, not_found(
                msg.format_message(
                    msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FILE_NOT_FOUND_IN_PACKAGE"], fileId=file_id
                )
            )

        file_hash = file_info.get("fileHash")
        logger.debug("[API] File found | hash=%s", file_hash)
        return file_hash, None


async def prepare_deployment_framework_extraction(file_hash: Any, df_id: str, pkg_ver: str, file_id: str):
    if not file_hash:
        return None, None

    async with session_scope() as session:
        logger.debug(CREATING_DOCUMENT_EXTRACTION_LOG)
        existing = (
            await session.execute(select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash))
        ).scalar_one_or_none()

        if existing:
            ai_data = existing.aiExtraction or {}
            if ai_data.get("status") == "processing":
                logger.debug("[API]  Extraction already in progress | id=%s", existing.id)
                return None, success(
                    message=msg.DOCUMENT_EXTRACTION_MESSAGES["EXTRACTION_ALREADY_IN_PROGRESS"],
                    data={
                        "df_id": df_id,
                        "pkg_ver": pkg_ver,
                        "file_id": file_id,
                        "file_hash": file_hash,
                        "extraction_id": existing.id,
                        "status": "processing",
                    },
                )
            logger.debug("[API] Using existing document_extraction | id=%s", existing.id)
            return existing.id, None

        doc_extraction = DocumentExtraction(
            id=new_id(),
            fileHash=file_hash,
            aiExtraction={
                "status": "processing",
                "timestamp": iso_now(),
                "message": msg.DOCUMENT_EXTRACTION_MESSAGES["DF_AI_EXTRACTION_IN_PROGRESS"],
            },
        )
        session.add(doc_extraction)
        await session.flush()
        logger.debug("[API] Created document_extraction | id=%s", doc_extraction.id)
        return doc_extraction.id, None


def queue_deployment_framework_extraction(df_id: str, pkg_ver: str, file_id: str) -> None:
    queue_background_task(
        run_deployment_framework_extraction(df_id, pkg_ver, file_id),
        "[API] Deployment Framework extraction task queued",
    )


async def get_deployment_document_file_info(session, dd_id: str) -> tuple[tuple[str, str] | None, Any | None]:
    dd = await session.get(DeploymentDocument, dd_id)
    if not dd:
        return None, not_found(
            msg.format_message(msg.DEPLOYMENT_DOCUMENT_MESSAGES["DEPLOYMENT_DOCUMENT_NOT_FOUND_ID"], id=dd_id)
        )

    doc_data = dd.document or {}
    file_id = doc_data.get("fileId") if isinstance(doc_data, dict) else None
    file_hash = doc_data.get("fileHash") if isinstance(doc_data, dict) else None
    logger.info("[API] File found | fileId=%s | hash=%s", file_id, file_hash)

    if not file_hash or not file_id:
        return None, not_found(
            msg.format_message(msg.DEPLOYMENT_DOCUMENT_MESSAGES["NO_FILE_IN_DEPLOYMENT_DOCUMENT"], id=dd_id)
        )

    return (file_id, file_hash), None


async def link_dd_extraction(session, dd_id: str, doc_extraction_id: str) -> None:
    dd = await session.get(DeploymentDocument, dd_id)
    if dd:
        dd_doc_data = dict(dd.document or {})
        if dd_doc_data.get("aiExtraction") != doc_extraction_id:
            dd_doc_data["aiExtraction"] = doc_extraction_id
            dd.document = dd_doc_data
            flag_modified(dd, "document")
            session.add(dd)
            await session.flush()


async def prepare_dd_extraction(session, dd_id: str, file_hash: str) -> tuple[str | None, Any | None]:
    logger.debug(CREATING_DOCUMENT_EXTRACTION_LOG)
    existing = (
        await session.execute(select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash))
    ).scalar_one_or_none()

    if existing:
        ai_data = existing.aiExtraction or {}
        doc_extraction_id = existing.id
        if ai_data.get("status") == "processing":
            logger.debug("[API]  Extraction already in progress | id=%s", existing.id)
            await link_dd_extraction(session, dd_id, doc_extraction_id)
            return None, success(
                message=msg.DOCUMENT_EXTRACTION_MESSAGES["EXTRACTION_ALREADY_IN_PROGRESS"],
                data={
                    "dd_id": dd_id,
                    "file_hash": file_hash,
                    "extraction_id": existing.id,
                    "status": "processing",
                },
            )
        logger.debug("[API] Using existing document_extraction | id=%s", doc_extraction_id)
    else:
        doc_extraction = DocumentExtraction(
            id=new_id(),
            fileHash=file_hash,
            aiExtraction={
                "status": "processing",
                "timestamp": iso_now(),
                "message": msg.DOCUMENT_EXTRACTION_MESSAGES["DD_AI_EXTRACTION_IN_PROGRESS"],
            },
        )
        session.add(doc_extraction)
        await session.flush()
        doc_extraction_id = doc_extraction.id
        logger.debug("[API]  Created document_extraction | id=%s", doc_extraction_id)

    await link_dd_extraction(session, dd_id, doc_extraction_id)
    return doc_extraction_id, None


async def load_dd_ai_extraction(session, doc_data: dict) -> Any | None:
    ai_extraction_ref = doc_data.get("aiExtraction")
    if isinstance(ai_extraction_ref, dict):
        return ai_extraction_ref
    if isinstance(ai_extraction_ref, str):
        doc_ext = await session.get(DocumentExtraction, ai_extraction_ref)
        if doc_ext:
            return doc_ext.aiExtraction

    file_hash = doc_data.get("fileHash")
    if file_hash:
        doc_ext = (
            await session.execute(select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash))
        ).scalar_one_or_none()
        if doc_ext:
            return doc_ext.aiExtraction
    return None


def queue_dd_extraction(dd_id: str, file_id: str, log_label: str) -> None:
    queue_background_task(run_deployment_document_extraction(dd_id, file_id), log_label)
