"""Compliance agent service routes — Postgres, no RabbitMQ / Mongo."""

from __future__ import annotations

import logging
import os
from collections.abc import Sequence
from types import SimpleNamespace
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from vora_shared import messages as msg
from vora_shared.config import get_settings
from vora_shared.database import session_scope
from vora_shared.file_storage import ALLOWED_EXTENSIONS
from vora_shared.models import (
    DeploymentComplianceAnalysis,
    DeploymentComplianceAnalysisResult,
    DeploymentDocument,
    UploadedFile,
)
from vora_shared.responses import error, forbidden, success
from vora_shared.roles import ROLE_ORG_FRAMEWORK_SPECIALIST
from vora_shared.security import RequestContext, get_context

from app.helpers.agent_helper import (
    ensure_default_agents,
    find_matching_control_analysis,
    format_analysis_data,
    group_analyses_by_document,
    resolve_processed_at,
    schedule_compliance_evaluation,
    uploaded_to_dict,
)
from app.helpers.org_framework_specialist import get_org_framework_specialist_framework_ids

logger = logging.getLogger(__name__)

router = APIRouter(tags=["compliance-agent"])


async def _latest_analysis_views(session, parents):
    result_ids = {entry["resulthistoryId"] for parent in parents for entry in (parent.resultHistory or [])}
    if not result_ids:
        return []
    results = (
        (
            await session.execute(
                select(DeploymentComplianceAnalysisResult).where(
                    DeploymentComplianceAnalysisResult.id.in_(result_ids),
                    DeploymentComplianceAnalysisResult.status == "completed",
                )
            )
        )
        .scalars()
        .all()
    )
    by_id = {result.id: result for result in results}
    views = []
    for parent in parents:
        result = next(
            (
                by_id.get(entry["resulthistoryId"])
                for entry in reversed(parent.resultHistory or [])
                if by_id.get(entry["resulthistoryId"])
            ),
            None,
        )
        if result:
            views.append(
                SimpleNamespace(
                    id=parent.id,
                    tenantId=parent.tenantId,
                    deploymentDocumentIds=parent.deploymentDocumentIds,
                    deploymentFrameworkId=parent.deploymentFrameworkId,
                    packageVersion=parent.packageVersion,
                    status=parent.status,
                    updatedAt=result.createdAt,
                    resultData=result.resultData,
                    resultId=result.id,
                )
            )
    return views


@router.get("/agents")
async def list_agents():
    try:
        logger.debug("[LIST-AGENTS] Fetching available agents")
        agents = await ensure_default_agents()
        logger.debug("[LIST-AGENTS] Retrieved %s agents", len(agents))
        return success(
            message=msg.format_message(
                msg.COMPLIANCE_AGENT_MESSAGES["RETURNED_N_AGENTS"],
                count=len(agents),
            ),
            data={"agents": agents, "total": len(agents)},
        )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("GET /agents failed")
        return error(str(exc), 500)


@router.get("/uploads")
async def list_uploads():
    try:
        logger.debug("[LIST-UPLOADS] Fetching all uploaded files")
        async with session_scope() as session:
            rows = (
                (await session.execute(select(UploadedFile).order_by(UploadedFile.createdAt.desc())))
                .scalars()
                .all()
            )
            formatted = [uploaded_to_dict(r) for r in rows]
        logger.debug("[LIST-UPLOADS] Retrieved %s uploads", len(formatted))
        return success(
            message=msg.format_message(
                msg.COMPLIANCE_AGENT_MESSAGES["RETURNED_N_UPLOADS"],
                count=len(formatted),
            ),
            data={"total": len(formatted), "uploads": formatted},
        )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("GET /uploads failed")
        return error(str(exc), 500)


@router.get("/output")
async def get_all_output():
    try:
        logger.info("[GET-OUTPUT] Fetching all deployment compliance analysis results")
        async with session_scope() as session:
            rows = (
                (
                    await session.execute(
                        select(DeploymentComplianceAnalysis).order_by(
                            DeploymentComplianceAnalysis.createdAt.desc()
                        )
                    )
                )
                .scalars()
                .all()
            )
            data = []
            for r in await _latest_analysis_views(session, rows):
                sections = r.resultData.get("sections", [])
                controls_list = sections[0].get("controls", []) if sections else []
                analysis_data = format_analysis_data(controls_list)
                if analysis_data:
                    data.append(
                        {
                            "id": r.id,
                            "resultId": r.resultId,
                            "tenantId": r.tenantId,
                            "deploymentDocumentIds": r.deploymentDocumentIds,
                            "deploymentFrameworkId": r.deploymentFrameworkId,
                            "packageVersion": r.packageVersion,
                            "data": analysis_data,
                            "total_controls": len(analysis_data),
                            "total_mapped_dps": sum(len(item.get("records", [])) for item in analysis_data),
                            "total_sections": len(sections),
                            "status": r.status,
                            "processed_at": resolve_processed_at(r),
                        }
                    )

        logger.debug("[GET-OUTPUT] Retrieved %s deployment compliance analyses", len(data))
        return success(
            message=msg.format_message(
                msg.COMPLIANCE_AGENT_MESSAGES["RETURNED_N_COMPLIANCE_ANALYSES"],
                count=len(data),
            ),
            data={"total": len(data), "data": data},
        )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("GET /output failed")
        return error(str(exc), 500)


@router.get("/output/by-document")
async def get_output_by_document():
    """Get compliance results grouped by deployment document. Each document with all its controls."""
    try:
        logger.info("[GET-OUTPUT-BY-DOC] Fetching compliance analyses grouped by deployment document")
        async with session_scope() as session:
            rows = list(
                (
                    await session.execute(
                        select(DeploymentComplianceAnalysis).order_by(
                            DeploymentComplianceAnalysis.createdAt.desc()
                        )
                    )
                )
                .scalars()
                .all()
            )
            documents = group_analyses_by_document(await _latest_analysis_views(session, rows))
            logger.debug(
                "[GET-OUTPUT-BY-DOC] Retrieved %s compliance analyses grouped into %s documents",
                len(rows),
                len(documents),
            )

            return success(
                message=msg.format_message(
                    msg.COMPLIANCE_AGENT_MESSAGES["RETURNED_N_DOCUMENTS_WITH_ANALYSES"],
                    count=len(documents),
                ),
                data={"total_documents": len(documents), "documents": documents},
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[GET-OUTPUT-BY-DOC] Error")
        return error(str(exc), 500)


@router.get("/output/{control_id}")
async def get_output_by_control(control_id: str, deployment_framework_id: str | None = None):
    """Get compliance analysis for a specific control."""
    try:
        logger.info(
            "[GET-OUTPUT-CONTROL] Fetching compliance analysis | control_id=%s | deployment_framework_id=%s",
            control_id,
            deployment_framework_id,
        )
        async with session_scope() as session:
            parents = list((await session.execute(select(DeploymentComplianceAnalysis))).scalars().all())
            rows = await _latest_analysis_views(session, parents)
            result_row = find_matching_control_analysis(rows, control_id, deployment_framework_id)
            if not result_row:
                logger.warning("[GET-OUTPUT-CONTROL] No analysis found | control_id=%s", control_id)
                return error(
                    msg.format_message(
                        msg.COMPLIANCE_AGENT_MESSAGES["NO_COMPLIANCE_ANALYSIS_FOR_CONTROL"],
                        control_id=control_id,
                    ),
                    404,
                )

            logger.debug("[GET-OUTPUT-CONTROL] Found analysis | control_id=%s", control_id)
            sections = result_row.resultData.get("sections", [])
            controls_list = sections[0].get("controls", []) if sections else []

            return success(
                message=msg.format_message(
                    msg.COMPLIANCE_AGENT_MESSAGES["FOUND_COMPLIANCE_ANALYSIS_FOR_CONTROL"],
                    control_id=control_id,
                ),
                data={
                    "id": result_row.id,
                    "resultId": result_row.resultId,
                    "deploymentDocumentIds": result_row.deploymentDocumentIds,
                    "deploymentFrameworkId": result_row.deploymentFrameworkId,
                    "packageVersion": result_row.packageVersion,
                    "analysisResults": {
                        **result_row.resultData,
                        "data": format_analysis_data(controls_list),
                    },
                    "processedAt": resolve_processed_at(result_row),
                },
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[GET-OUTPUT-CONTROL] Error for control %s", control_id)
        return error(str(exc), 500)


@router.get("/status")
async def status():
    try:
        logger.info("[STATUS] Checking service status")
        agents = await ensure_default_agents()
        logger.info("[STATUS] Agents initialized: %s", len(agents))
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError):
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
        logger.debug(
            "[STATUS] Database counts | deployment_compliance_analyses=%s | uploaded_files=%s",
            compliance_count,
            uploaded_count,
        )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError):
        logger.exception("[STATUS] Database counts query failed")

    settings = get_settings()
    evidence_folder = os.environ.get("UPLOAD_DIR", getattr(settings, "upload_dir", None) or "uploads")
    return success(
        message=msg.COMPLIANCE_AGENT_MESSAGES["SERVICE_STATUS"],
        data={
            "status": "running",
            "evidence_folder": evidence_folder,
            "available_agents": agents,
            "uploaded_files_count": uploaded_count,
            "compliance_records_count": compliance_count,
            "allowed_filetypes": list(ALLOWED_EXTENSIONS),
        },
    )


@router.post("/evaluate/{dd_id}")
async def evaluate_compliance_by_id(dd_id: str, ctx: Annotated[RequestContext, Depends(get_context)]):
    logger.info("[API] Manual compliance evaluation requested for DeploymentDocument: %s", dd_id)
    if ctx.role == ROLE_ORG_FRAMEWORK_SPECIALIST:
        async with session_scope() as session:
            framework_ids = await get_org_framework_specialist_framework_ids(session, ctx)
            document = (
                await session.execute(
                    select(DeploymentDocument.id).where(
                        DeploymentDocument.id == dd_id,
                        DeploymentDocument.tenantId == ctx.tenant_id,
                        DeploymentDocument.deploymentFrameworkId.in_(framework_ids or set()),
                    )
                )
            ).scalar_one_or_none()
            if not document:
                return forbidden(msg.AUTH_MESSAGES["UNAUTHORIZED_ACTION"])
    schedule_compliance_evaluation(dd_id)
    return success(
        message=msg.COMPLIANCE_AGENT_MESSAGES["EVALUATION_STARTED_BACKGROUND"],
        data={"dd_id": dd_id, "status": "processing"},
    )


@router.post("/evaluate")
async def evaluate_compliance(request: Request, ctx: Annotated[RequestContext, Depends(get_context)]):
    dd_id = None
    try:
        body_bytes = await request.body()
        if body_bytes.strip():
            body = await request.json()
            dd_id = body.get("dd_id")
    except (ValueError, TypeError):
        return error(msg.COMPLIANCE_AGENT_MESSAGES["INVALID_JSON_BODY"], 400)

    if not dd_id:
        try:
            async with session_scope() as session:
                framework_ids = await get_org_framework_specialist_framework_ids(session, ctx)
                document_filters = []
                if framework_ids is not None:
                    document_filters = [
                        DeploymentDocument.tenantId == ctx.tenant_id,
                        DeploymentDocument.deploymentFrameworkId.in_(framework_ids),
                    ]
                latest_dd = (
                    (
                        await session.execute(
                            select(DeploymentDocument)
                            .where(*document_filters)
                            .order_by(DeploymentDocument.createdAt.desc())
                            .limit(1)
                        )
                    )
                    .scalars()
                    .first()
                )

                if latest_dd:
                    dd_id = latest_dd.id
                    logger.info(
                        "[API] No dd_id provided. Auto-selected the latest DeploymentDocument: %s", dd_id
                    )
                else:
                    return error(msg.COMPLIANCE_AGENT_MESSAGES["NO_DEPLOYMENT_DOCUMENT_FOUND"], 404)
        except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
            logger.exception("[API] Failed to retrieve latest DeploymentDocument")
            return error(f"Failed to auto-select document: {exc!s}", 500)

    if ctx.role == ROLE_ORG_FRAMEWORK_SPECIALIST:
        async with session_scope() as session:
            framework_ids = await get_org_framework_specialist_framework_ids(session, ctx)
            document = (
                await session.execute(
                    select(DeploymentDocument.id).where(
                        DeploymentDocument.id == dd_id,
                        DeploymentDocument.tenantId == ctx.tenant_id,
                        DeploymentDocument.deploymentFrameworkId.in_(framework_ids or set()),
                    )
                )
            ).scalar_one_or_none()
            if not document:
                return forbidden(msg.AUTH_MESSAGES["UNAUTHORIZED_ACTION"])
    logger.info("[API] Compliance evaluation requested via body for DeploymentDocument: %s", dd_id)
    schedule_compliance_evaluation(dd_id)
    return success(
        message=msg.COMPLIANCE_AGENT_MESSAGES["EVALUATION_STARTED_BACKGROUND"],
        data={"dd_id": dd_id, "status": "processing"},
    )


def _dedupe_dds_by_framework(all_dds: Sequence[DeploymentDocument]) -> list[DeploymentDocument]:
    """Keep one representative DeploymentDocument per framework since evaluations are consolidated."""
    unique_dds: list[DeploymentDocument] = []
    seen_frameworks: set[str] = set()
    for dd in all_dds:
        fw_key = str(dd.deploymentFrameworkId or dd.id)
        if fw_key in seen_frameworks:
            continue
        seen_frameworks.add(fw_key)
        unique_dds.append(dd)
    return unique_dds


@router.post("/evaluate-all")
async def evaluate_all_compliance(ctx: Annotated[RequestContext, Depends(get_context)]):
    """Evaluate compliance for ALL deployment documents in the system."""
    try:
        async with session_scope() as session:
            framework_ids = await get_org_framework_specialist_framework_ids(session, ctx)
            document_filters = []
            if framework_ids is not None:
                document_filters = [
                    DeploymentDocument.tenantId == ctx.tenant_id,
                    DeploymentDocument.deploymentFrameworkId.in_(framework_ids),
                ]
            all_dds = (
                (
                    await session.execute(
                        select(DeploymentDocument)
                        .where(*document_filters)
                        .order_by(DeploymentDocument.createdAt.desc())
                    )
                )
                .scalars()
                .all()
            )

            if not all_dds:
                return error(msg.COMPLIANCE_AGENT_MESSAGES["NO_DEPLOYMENT_DOCUMENTS_FOUND"], 404)

            unique_dds = _dedupe_dds_by_framework(all_dds)
            logger.info(
                "[API-ALL] Scheduling %s consolidated framework evaluation(s) for %s DeploymentDocuments",
                len(unique_dds),
                len(all_dds),
            )

            for dd in unique_dds:
                schedule_compliance_evaluation(dd.id)

            return success(
                message=msg.format_message(
                    msg.COMPLIANCE_AGENT_MESSAGES["BULK_EVALUATION_STARTED_BACKGROUND"],
                    count=len(all_dds),
                ),
                data={
                    "total_documents": len(all_dds),
                    "status": "processing",
                    "document_ids": [dd.id for dd in all_dds],
                },
            )
    except (SQLAlchemyError, OSError, RuntimeError, ValueError, TypeError, LookupError) as exc:
        logger.exception("[API-ALL] Failed to start bulk evaluation")
        return error(
            msg.format_message(
                msg.COMPLIANCE_AGENT_MESSAGES["FAILED_TO_START_BULK_EVALUATION"],
                error=str(exc),
            ),
            500,
        )
