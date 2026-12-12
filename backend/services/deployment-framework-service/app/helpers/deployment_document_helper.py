"""Helpers for tenant-scoped DeploymentDocument queries and serialization."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from fastapi.responses import FileResponse
from sqlalchemy import String, cast, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared import file_storage, query_builder
from vora_shared.database import session_scope
from vora_shared.ids import is_valid_id
from vora_shared.models import DeploymentDocument, DocumentExtraction, User
from vora_shared.responses import error, not_found
from vora_shared.security import RequestContext

from app.helpers.assignment_access import resolve_it_admin_deployment_framework_ids
from app.helpers.deployment_framework_helpers import get_upload_file_path

ALLOWED_SORT_FIELDS = [
    "createdAt",
    "updatedAt",
    "frameworkName",
    "frameworkCode",
    "frameworkVersion",
    "packageVersion",
]


@dataclass(frozen=True)
class DeploymentDocumentListOptions:
    page: int | str = 1
    limit: int | str = 10
    search: str | None = None
    sort_by: str | None = "createdAt"
    sort_order: str | None = "desc"


async def _load_uploaders(
    session: AsyncSession,
    uploader_ids: list[str],
) -> dict[str, dict[str, Any]]:
    unique_ids = [uid for uid in set(uploader_ids) if uid]
    if not unique_ids:
        return {}
    rows = await session.execute(select(User.id, User.name, User.email).where(User.id.in_(unique_ids)))
    return {row.id: {"id": row.id, "name": row.name, "email": row.email} for row in rows.all()}


def _apply_document_search(stmt: Any, search: str | None) -> Any:
    term = (search or "").strip()
    if not term:
        return stmt
    pattern = f"%{term}%"
    file_name_expr = cast(DeploymentDocument.document["originalFileName"].astext, String)
    file_source_expr = cast(DeploymentDocument.document["fileSource"].astext, String)
    return stmt.where(
        or_(
            DeploymentDocument.frameworkName.ilike(pattern),
            DeploymentDocument.frameworkCode.ilike(pattern),
            DeploymentDocument.frameworkVersion.ilike(pattern),
            DeploymentDocument.packageVersion.ilike(pattern),
            file_name_expr.ilike(pattern),
            file_source_expr.ilike(pattern),
        )
    )


def serialize_deployment_document(
    doc: DeploymentDocument,
    uploader: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Serialize a DeploymentDocument row into a JSON-ready dictionary."""
    doc_payload = doc.document or {}
    return {
        "id": doc.id,
        "tenantId": doc.tenantId,
        "deploymentFrameworkId": doc.deploymentFrameworkId,
        "frameworkName": doc.frameworkName,
        "frameworkCode": doc.frameworkCode,
        "frameworkVersion": doc.frameworkVersion,
        "packageVersion": doc.packageVersion or doc_payload.get("fileVersion"),
        "uploadedBy": uploader or {"id": doc.uploadedBy},
        "document": doc_payload,
        "createdAt": doc.createdAt,
        "updatedAt": doc.updatedAt,
    }


async def list_deployment_documents(
    session: AsyncSession,
    tenant_id: str,
    options: DeploymentDocumentListOptions,
    user: Any = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return paginated tenant-scoped deployment documents and pagination metadata."""
    allowed_df_ids = await resolve_it_admin_deployment_framework_ids(session, tenant_id, user)
    if allowed_df_ids is not None and not allowed_df_ids:
        return [], query_builder.build_pagination_meta(
            page=query_builder.clamp_page(options.page),
            limit=query_builder.clamp_limit(options.limit),
            total=0,
        )
    stmt = select(DeploymentDocument).where(DeploymentDocument.tenantId == tenant_id)
    if allowed_df_ids is not None:
        stmt = stmt.where(DeploymentDocument.deploymentFrameworkId.in_(list(allowed_df_ids)))
    stmt = _apply_document_search(stmt, options.search)
    stmt = query_builder.apply_sort(
        DeploymentDocument,
        stmt,
        query_builder.SortOptions(
            field=options.sort_by,
            order=options.sort_order,
            allowed_fields=ALLOWED_SORT_FIELDS,
            default_field="createdAt",
        ),
    )
    rows, pagination_meta = await query_builder.paginate_stmt(
        session,
        stmt,
        page=options.page,
        limit=options.limit,
    )
    uploaders = await _load_uploaders(session, [row.uploadedBy for row in rows])
    items = [serialize_deployment_document(row, uploaders.get(row.uploadedBy)) for row in rows]
    return items, pagination_meta


async def _load_document_extraction(
    session: AsyncSession,
    doc: DeploymentDocument,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    doc_payload = doc.document or {}
    extraction_id = doc_payload.get("aiExtraction")
    file_hash = doc_payload.get("fileHash")

    extraction_row = None
    if extraction_id:
        extraction_row = (
            await session.execute(
                select(DocumentExtraction).where(DocumentExtraction.id == str(extraction_id))
            )
        ).scalar_one_or_none()
    if not extraction_row and file_hash:
        extraction_row = (
            await session.execute(
                select(DocumentExtraction).where(DocumentExtraction.fileHash == str(file_hash))
            )
        ).scalar_one_or_none()

    if not extraction_row:
        return None, []

    ai_extraction = extraction_row.aiExtraction or {}
    controls_obj = ai_extraction.get("controls") or {}
    sections = controls_obj.get("controls_data") or []
    summary = {
        "id": extraction_row.id,
        "status": ai_extraction.get("status"),
        "message": ai_extraction.get("message"),
        "timestamp": ai_extraction.get("timestamp"),
        "statusHistory": ai_extraction.get("statusHistory"),
        "totalSections": controls_obj.get("total_sections", len(sections)),
        "totalControls": controls_obj.get("total_controls", 0),
    }
    return summary, sections


async def get_deployment_document_by_id(
    session: AsyncSession,
    tenant_id: str,
    doc_id: str,
    *,
    user: Any = None,
) -> dict[str, Any] | None:
    """Return a single tenant-scoped deployment document by ID, or None if not found."""
    allowed_df_ids = await resolve_it_admin_deployment_framework_ids(session, tenant_id, user)
    if allowed_df_ids is not None and not allowed_df_ids:
        return None
    stmt = select(DeploymentDocument).where(
        DeploymentDocument.id == doc_id,
        DeploymentDocument.tenantId == tenant_id,
    )
    if allowed_df_ids is not None:
        stmt = stmt.where(DeploymentDocument.deploymentFrameworkId.in_(list(allowed_df_ids)))
    result = await session.execute(stmt)
    doc = result.scalar_one_or_none()
    if not doc:
        return None
    uploaders = await _load_uploaders(session, [doc.uploadedBy])
    serialized = serialize_deployment_document(doc, uploaders.get(doc.uploadedBy))
    extraction_summary, sections = await _load_document_extraction(session, doc)
    serialized["extraction"] = extraction_summary
    serialized["sections"] = sections
    return serialized


async def get_deployment_document_file_info(
    session: AsyncSession,
    tenant_id: str,
    doc_id: str,
    *,
    user: Any = None,
) -> tuple[str | None, str, str] | None:
    """Return (resolved_file_path, original_file_name, file_type) or None if doc missing."""
    allowed_df_ids = await resolve_it_admin_deployment_framework_ids(session, tenant_id, user)
    if allowed_df_ids is not None and not allowed_df_ids:
        return None
    stmt = select(DeploymentDocument).where(
        DeploymentDocument.id == doc_id,
        DeploymentDocument.tenantId == tenant_id,
    )
    if allowed_df_ids is not None:
        stmt = stmt.where(DeploymentDocument.deploymentFrameworkId.in_(list(allowed_df_ids)))
    result = await session.execute(stmt)
    doc = result.scalar_one_or_none()
    if not doc:
        return None

    doc_payload = doc.document or {}
    file_url = doc_payload.get("fileUrl") or ""
    resolved = get_upload_file_path(file_url)
    if (not resolved or not os.path.exists(resolved)) and file_url and os.path.exists(file_url):
        resolved = file_url
    file_name = doc_payload.get("originalFileName") or f"evidence-{doc.id}"
    file_type = str(doc_payload.get("fileType") or "").lower()
    return resolved, file_name, file_type


async def serve_deployment_document_file(
    ctx: RequestContext,
    doc_id: str,
    disposition: str,
):
    """Validate request context/ID and return a FileResponse for a deployment document."""
    if not ctx.tenant_id:
        return error("Tenant context is required", 400)
    if not is_valid_id(doc_id):
        return error("Invalid deployment document ID", 400)

    async with session_scope() as session:
        file_info = await get_deployment_document_file_info(session, ctx.tenant_id, doc_id, user=ctx.user)

    if file_info is None:
        return not_found("Deployment document not found")

    actual_path, file_name, file_type = file_info
    if not actual_path or not os.path.exists(actual_path):
        return not_found("Deployment document file not found on disk")

    mime = file_storage.PREVIEW_MIME_TYPES.get(file_type, "application/octet-stream")
    return FileResponse(
        actual_path,
        media_type=mime,
        filename=file_name,
        content_disposition_type=disposition,
    )
