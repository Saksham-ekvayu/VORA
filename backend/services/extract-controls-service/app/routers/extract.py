"""Extract-controls HTTP + WebSocket routes (Postgres, no RabbitMQ)."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate, authenticate_system_or_user
from vora_shared.data_format import format_optional_user_ref, utcnow
from vora_shared.database import session_scope
from vora_shared.deployment_package import is_package_locked_for_review
from vora_shared.models import (
    DeploymentDocument,
    DeploymentFramework,
    DocumentExtraction,
    Framework,
    User,
)
from vora_shared.query_builder import build_pagination_meta, clamp_limit, clamp_page
from vora_shared.responses import error, not_found, paginated, server_error, success

from app.helpers.extract_helper import (
    build_pending_extraction_payload,
    get_deployment_document_file_info,
    get_deployment_framework_file_hash,
    get_framework_file_hash,
    iso_now,
    load_dd_ai_extraction,
    prepare_dd_extraction,
    prepare_deployment_framework_extraction,
    prepare_document_extraction,
    queue_background_task,
    queue_dd_extraction,
    queue_deployment_framework_extraction,
    queue_framework_extraction,
    serialize_dt,
    validate_assignment_active,
    validate_framework_change,
    validate_framework_documents_for_merge,
)
from app.services.merge_runner import (
    run_deployment_package_merge,
    run_framework_merge,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["extract"])


@dataclass(frozen=True)
class ExtractionPreparation:
    file_hash: str
    extraction_id: str


async def _prepare_framework_extraction(
    framework_id: str,
    file_id: str,
    ctx: AuthenticatedUser | None,
) -> ExtractionPreparation | Response:
    if not framework_id or not file_id:
        return error(msg.FRAMEWORK_FILE_MESSAGES["INVALID_FRAMEWORK_ID_OR_FILE_ID"])

    async with session_scope() as session:
        framework = await session.get(Framework, framework_id)
        if not framework:
            return not_found(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])
        failure = await validate_framework_change(session, framework, ctx)
        if failure:
            return failure

    file_hash, response = await get_framework_file_hash(framework_id, file_id)
    if response:
        return response
    extraction_id, response = await prepare_document_extraction(file_hash, framework_id, file_id)
    if response:
        return response
    return ExtractionPreparation(file_hash=file_hash, extraction_id=extraction_id)


async def _prepare_deployment_framework_extraction(
    df_id: str,
    package_version: str,
    file_id: str,
    ctx: AuthenticatedUser,
) -> ExtractionPreparation | Response:
    if not df_id or not package_version or not file_id:
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["INVALID_DF_ID_PKG_VER_FILE_ID"])

    async with session_scope() as session:
        deployment_framework = await session.get(DeploymentFramework, df_id)
        if not deployment_framework:
            return not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DEPLOYMENT_FRAMEWORK_NOT_FOUND"])
        failure = await validate_assignment_active(session, deployment_framework, ctx.tenant_id)
        if failure:
            return failure

    file_hash, response = await get_deployment_framework_file_hash(df_id, package_version, file_id)
    if response:
        return response
    extraction_id, response = await prepare_deployment_framework_extraction(
        file_hash, df_id, package_version, file_id
    )
    if response:
        return response
    return ExtractionPreparation(file_hash=file_hash, extraction_id=extraction_id)


@router.post("/framework/{framework_id}/files/{file_id}/ai-extract")
async def extract_framework_controls(
    framework_id: str,
    file_id: str,
    ctx: Annotated[AuthenticatedUser | None, Depends(authenticate_system_or_user)],
):
    """Initiate AI extraction for a framework file (async background task)."""
    try:
        framework_id = str(framework_id).strip()
        file_id = str(file_id).strip()
        logger.info("[API] Extraction requested | framework=%s | file=%s", framework_id, file_id)
        preparation = await _prepare_framework_extraction(framework_id, file_id, ctx)
        if isinstance(preparation, Response):
            return preparation

        queue_framework_extraction(framework_id, file_id)

        return success(
            message=msg.DOCUMENT_EXTRACTION_MESSAGES["FRAMEWORK_EXTRACTION_STARTED"],
            data={
                "framework_id": framework_id,
                "file_id": file_id,
                "file_hash": preparation.file_hash,
                "extraction_id": preparation.extraction_id,
                "status": "processing",
            },
        )

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[API] Framework extraction request error")
        return server_error(str(exc))


@router.post("/framework/{framework_id}/merge")
async def merge_active_framework_documents(
    framework_id: str, ctx: Annotated[AuthenticatedUser | None, Depends(authenticate_system_or_user)]
):
    try:
        async with session_scope() as session:
            _, validation_failure = await validate_framework_documents_for_merge(session, framework_id, ctx)
            if validation_failure:
                return validation_failure

        result = await run_framework_merge(str(framework_id))
        if not result.get("success"):
            return error(result.get("message", "Framework merge failed."), 400)

        async with session_scope() as session:
            framework = await session.get(Framework, str(framework_id))
            if not framework:
                return not_found(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])
            failure = await validate_framework_change(session, framework, ctx)
            if failure:
                return failure
            framework.mergeId = result["data"]["merge_id"]
            framework.updatedAt = utcnow()

        return success(result["data"], result["message"])
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("Framework merge request failed")
        return server_error(str(exc))


@router.post("/deployment-framework/{df_id}/packages/{pkg_ver}/files/{file_id}/ai-extract")
async def extract_deployment_framework_controls(
    df_id: str, pkg_ver: str, file_id: str, ctx: Annotated[AuthenticatedUser, Depends(authenticate)]
):
    """Initiate AI extraction for a deployment framework file (async background task)."""
    try:
        df_id = str(df_id).strip()
        pkg_ver = str(pkg_ver).strip()
        file_id = str(file_id).strip()

        logger.info(
            "[API] Deployment Framework extraction requested | df=%s | pkg_ver=%s | file=%s",
            df_id,
            pkg_ver,
            file_id,
        )
        preparation = await _prepare_deployment_framework_extraction(df_id, pkg_ver, file_id, ctx)
        if isinstance(preparation, Response):
            return preparation

        queue_deployment_framework_extraction(df_id, pkg_ver, file_id)

        return success(
            message=msg.DOCUMENT_EXTRACTION_MESSAGES["DEPLOYMENT_FRAMEWORK_EXTRACTION_STARTED"],
            data={
                "df_id": df_id,
                "pkg_ver": pkg_ver,
                "file_id": file_id,
                "file_hash": preparation.file_hash,
                "extraction_id": preparation.extraction_id,
                "status": "processing",
            },
        )

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[API] Deployment Framework request failed")
        return server_error(str(exc))


@router.post("/deployment-framework/{df_id}/packages/{pkg_ver}/merge")
async def merge_deployment_package(
    df_id: str, pkg_ver: str, ctx: Annotated[AuthenticatedUser, Depends(authenticate)]
):
    """Merge all extracted documents in a deployment framework package."""
    try:
        df_id = str(df_id).strip()
        pkg_ver = str(pkg_ver).strip()

        if not df_id or not pkg_ver:
            return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["INVALID_DF_ID_OR_PKG_VER"])

        logger.info("[API] Package merge requested | df=%s | pkg_ver=%s", df_id, pkg_ver)
        validation_failure = await _validate_package_merge_request(df_id, pkg_ver, ctx)
        if validation_failure:
            return validation_failure

        queue_background_task(run_deployment_package_merge(df_id, pkg_ver), "[API] Package merge task queued")

        return success(
            message=msg.DOCUMENT_EXTRACTION_MESSAGES["DEPLOYMENT_PACKAGE_MERGE_STARTED"],
            data={
                "df_id": df_id,
                "pkg_ver": pkg_ver,
                "status": "processing",
            },
        )

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[API] Package merge request failed")
        return server_error(str(exc))


async def _validate_package_merge_request(df_id: str, package_version: str, ctx: AuthenticatedUser):
    async with session_scope() as session:
        deployment_framework = await session.get(DeploymentFramework, df_id)
        if not deployment_framework:
            return not_found(
                msg.format_message(
                    msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DEPLOYMENT_FRAMEWORK_NOT_FOUND_ID"],
                    id=df_id,
                )
            )
        failure = await validate_assignment_active(session, deployment_framework, ctx.tenant_id)
        packages = deployment_framework.packages or []
        package = next(
            (
                item
                for item in packages
                if isinstance(item, dict) and item.get("packageVersion") == package_version
            ),
            None,
        )
        if failure:
            return failure
        if not package:
            return not_found(
                msg.format_message(
                    msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_NOT_FOUND_IN_DF"],
                    packageVersion=package_version,
                )
            )
        if is_package_locked_for_review(package):
            return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_LOCKED_FOR_REVIEW"], 403)
    return None


@router.post(
    "/deployment-document/{dd_id}/ai-extract",
    dependencies=[Depends(authenticate_system_or_user)],
)
async def extract_deployment_document_controls(dd_id: str):
    """Initiate AI extraction for a deployment document (async background task)."""
    try:
        dd_id = str(dd_id).strip()
        if not dd_id:
            return error(msg.DEPLOYMENT_DOCUMENT_MESSAGES["INVALID_DEPLOYMENT_DOCUMENT_ID"])

        logger.info("[API] Deployment Document extraction requested | dd=%s", dd_id)

        async with session_scope() as session:
            file_info, failure = await get_deployment_document_file_info(session, dd_id)
            if failure or not file_info:
                return failure
            file_id, file_hash = file_info

            doc_extraction_id, early_response = await prepare_dd_extraction(session, dd_id, file_hash)
            if early_response:
                return early_response

        queue_dd_extraction(dd_id, file_id, "[API]  Deployment Document extraction task queued")

        return success(
            message=msg.DOCUMENT_EXTRACTION_MESSAGES["DEPLOYMENT_DOCUMENT_EXTRACTION_STARTED"],
            data={
                "dd_id": dd_id,
                "file_hash": file_hash,
                "extraction_id": doc_extraction_id,
                "status": "processing",
            },
        )

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[API]  Deployment Document request failed")
        return server_error(str(exc))


@router.get("/deployment-document/{dd_id}")
async def get_deployment_document(dd_id: str):
    """Get a deployment document by ID with its extraction data."""
    try:
        dd_id = str(dd_id).strip()
        if not dd_id:
            return error(msg.DEPLOYMENT_DOCUMENT_MESSAGES["INVALID_DEPLOYMENT_DOCUMENT_ID"])

        logger.info("[GET-DD] Fetching deployment document | id=%s", dd_id)
        async with session_scope() as session:
            dd = await session.get(DeploymentDocument, dd_id)
            if not dd:
                return not_found(
                    msg.format_message(
                        msg.DEPLOYMENT_DOCUMENT_MESSAGES["DEPLOYMENT_DOCUMENT_NOT_FOUND_ID"], id=dd_id
                    )
                )

            logger.info("[GET-DD]  Retrieved deployment document | id=%s", dd_id)

            doc_data = dd.document or {}
            ai_extraction = (
                await load_dd_ai_extraction(session, doc_data) if isinstance(doc_data, dict) else None
            )
            uploader = await session.get(User, str(dd.uploadedBy)) if dd.uploadedBy else None

            return success(
                message=msg.DEPLOYMENT_DOCUMENT_MESSAGES["DEPLOYMENT_DOCUMENT_RETRIEVED_SUCCESSFULLY"],
                data={
                    "id": dd.id,
                    "tenantId": dd.tenantId,
                    "deploymentFrameworkId": dd.deploymentFrameworkId,
                    "frameworkName": dd.frameworkName,
                    "frameworkCode": dd.frameworkCode,
                    "frameworkVersion": dd.frameworkVersion,
                    "uploadedBy": format_optional_user_ref(uploader, dd.uploadedBy),
                    "document": dd.document,
                    "aiExtraction": ai_extraction,
                    "createdAt": serialize_dt(dd.createdAt),
                    "updatedAt": serialize_dt(dd.updatedAt),
                },
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[GET-DD] Error for dd_id=%s", dd_id)
        return server_error(str(exc))


@router.get("/document-extraction/{file_hash}")
async def get_document_extraction(file_hash: str):
    """Get extraction data by file hash from document_extractions table."""
    try:
        file_hash = str(file_hash).strip()
        if not file_hash:
            logger.warning("[GET-EXTRACTION] Invalid file_hash provided")
            return error(msg.DOCUMENT_EXTRACTION_MESSAGES["INVALID_FILE_HASH"])

        logger.info("[GET-EXTRACTION] Fetching extraction | file_hash=%s", file_hash)
        async with session_scope() as session:
            doc_extraction = (
                await session.execute(
                    select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash)
                )
            ).scalar_one_or_none()

            if not doc_extraction:
                logger.warning("[GET-EXTRACTION] No extraction found | file_hash=%s", file_hash)
                return not_found(
                    msg.format_message(
                        msg.DOCUMENT_EXTRACTION_MESSAGES["NO_EXTRACTION_FOR_HASH"], hash=file_hash
                    )
                )

            ai_data = doc_extraction.aiExtraction or {}
            status = ai_data.get("status", "pending")
            logger.info(
                "[GET-EXTRACTION] Retrieved extraction | id=%s | status=%s", doc_extraction.id, status
            )

            return success(
                message=msg.DOCUMENT_EXTRACTION_MESSAGES["EXTRACTION_DATA_RETRIEVED"],
                data={
                    "id": doc_extraction.id,
                    "fileHash": doc_extraction.fileHash,
                    "document": ai_data.get("document"),
                    "status": status,
                    "message": ai_data.get("message"),
                    "timestamp": ai_data.get("timestamp"),
                    "controls": ai_data.get("controls", {}),
                    "statusHistory": ai_data.get("statusHistory", {}),
                    "createdAt": serialize_dt(doc_extraction.createdAt),
                    "updatedAt": serialize_dt(doc_extraction.updatedAt),
                },
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[GET-EXTRACTION] Error for file_hash=%s", file_hash)
        return server_error(str(exc))


@router.get("/document-extractions")
async def list_document_extractions(page: int = 1, page_size: int = 10):
    """List all document extractions with pagination."""
    try:
        page = clamp_page(page)
        page_size = clamp_limit(page_size, default=10)

        logger.info("[LIST-EXTRACTIONS] Listing extractions | page=%s | page_size=%s", page, page_size)
        async with session_scope() as session:
            total = (await session.execute(select(func.count()).select_from(DocumentExtraction))).scalar_one()

            rows = (
                (
                    await session.execute(
                        select(DocumentExtraction)
                        .order_by(DocumentExtraction.createdAt.desc())
                        .offset((page - 1) * page_size)
                        .limit(page_size)
                    )
                )
                .scalars()
                .all()
            )

            items = []
            for doc in rows:
                ai_data = doc.aiExtraction or {}
                controls = ai_data.get("controls", {})
                total_controls = controls.get("total_controls", 0) if isinstance(controls, dict) else 0

                items.append(
                    {
                        "id": doc.id,
                        "fileHash": doc.fileHash,
                        "status": ai_data.get("status", "pending"),
                        "total_controls": total_controls,
                        "total_sections": (
                            controls.get("total_sections", 0) if isinstance(controls, dict) else 0
                        ),
                        "created_at": serialize_dt(doc.createdAt),
                        "updated_at": serialize_dt(doc.updatedAt),
                    }
                )

            logger.info("[LIST-EXTRACTIONS] Retrieved %s extractions from %s total", len(items), total)
            return paginated(
                data=items,
                pagination=build_pagination_meta(page, page_size, total),
                message=msg.format_message(
                    msg.DOCUMENT_EXTRACTION_MESSAGES["RETRIEVED_N_EXTRACTIONS"], count=len(items)
                ),
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[LIST-EXTRACTIONS] Error")
        return server_error(str(exc))


@router.post("/extraction/{extraction_id}/retry", dependencies=[Depends(authenticate)])
async def retry_extraction(extraction_id: str):
    """Retry/refresh a stuck extraction by resetting it to 'pending' state."""
    try:
        extraction_id = str(extraction_id).strip()
        if not extraction_id:
            return error(msg.DOCUMENT_EXTRACTION_MESSAGES["INVALID_EXTRACTION_ID"])

        logger.info("[RETRY] Retry requested for extraction | id=%s", extraction_id)

        async with session_scope() as session:
            stmt = select(DocumentExtraction).where(DocumentExtraction.id == extraction_id)
            doc_extraction = (await session.execute(stmt)).scalar_one_or_none()

            if not doc_extraction:
                return not_found(
                    msg.format_message(
                        msg.DOCUMENT_EXTRACTION_MESSAGES["EXTRACTION_NOT_FOUND_ID"], id=extraction_id
                    )
                )

            ai_data = build_pending_extraction_payload(
                msg.DOCUMENT_EXTRACTION_MESSAGES["EXTRACTION_RESET_QUEUED_RETRY"]
            )
            doc_extraction.aiExtraction = ai_data
            session.add(doc_extraction)
            await session.flush()
            await session.commit()

            logger.info(
                "[RETRY] Extraction reset to pending | id=%s | file_hash=%s",
                extraction_id,
                doc_extraction.fileHash,
            )

            return success(
                message=msg.DOCUMENT_EXTRACTION_MESSAGES["EXTRACTION_RESET_READY_FOR_RETRY"],
                data={
                    "extraction_id": extraction_id,
                    "file_hash": doc_extraction.fileHash,
                    "status": "pending",
                    "timestamp": ai_data["timestamp"],
                },
            )

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[RETRY] Error for extraction_id=%s", extraction_id)
        return server_error(str(exc))


@router.post(
    "/deployment-document/{dd_id}/ai-extract/retry",
    dependencies=[Depends(authenticate_system_or_user)],
)
async def retry_deployment_document_extraction(dd_id: str):
    """Retry/refresh a stuck deployment document extraction."""
    try:
        dd_id = str(dd_id).strip()
        if not dd_id:
            return error(msg.DEPLOYMENT_DOCUMENT_MESSAGES["INVALID_DEPLOYMENT_DOCUMENT_ID"])

        logger.info("[RETRY-DD] Retry requested for deployment document | dd=%s", dd_id)

        async with session_scope() as session:
            file_info, failure = await get_deployment_document_file_info(session, dd_id)
            if failure or not file_info:
                return failure
            file_id, file_hash = file_info

        if file_hash:
            async with session_scope() as session:
                stmt = select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash)
                existing = (await session.execute(stmt)).scalar_one_or_none()

                if existing:
                    existing.aiExtraction = build_pending_extraction_payload(
                        msg.DOCUMENT_EXTRACTION_MESSAGES["DD_EXTRACTION_RESET_FOR_RETRY"]
                    )
                    session.add(existing)
                    await session.flush()
                    await session.commit()

                    logger.info("[RETRY-DD] Extraction reset to pending | id=%s", existing.id)

        queue_dd_extraction(dd_id, file_id, "[RETRY-DD] Deployment Document extraction task re-queued")

        return success(
            message=msg.DEPLOYMENT_DOCUMENT_MESSAGES["EXTRACTION_RESET_REQUEUED"],
            data={
                "dd_id": dd_id,
                "file_hash": file_hash,
                "status": "pending",
                "retry_timestamp": iso_now(),
            },
        )

    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[RETRY-DD] Error for dd_id=%s", dd_id)
        return server_error(str(exc))


@router.get("/logs/download")
async def download_service_logs():
    """Download the extract-controls-service log file (works on local and server)."""
    try:
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        log_file_path = os.path.join(base_dir, "logs", "extract-controls-service.log")

        if not os.path.exists(log_file_path):
            log_file_path = os.path.abspath(os.path.join("logs", "extract-controls-service.log"))

        if not os.path.exists(log_file_path):
            return error(msg.FRAMEWORK_FILE_MESSAGES["FILE_NOT_FOUND"], 404)

        return FileResponse(
            path=log_file_path,
            filename="extract-controls-service.log",
            media_type="text/plain",
        )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[LOG-DOWNLOAD-ERROR] Failed to serve log file")
        return server_error(str(exc))
