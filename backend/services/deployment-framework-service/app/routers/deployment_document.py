"""Tenant-scoped DeploymentDocument list and detail API routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field
from vora_shared.database import session_scope
from vora_shared.ids import is_valid_id
from vora_shared.responses import error, not_found, paginated, success
from vora_shared.security import RequestContext, get_context

from app.helpers.deployment_document_helper import (
    DeploymentDocumentListOptions,
    get_deployment_document_by_id,
    list_deployment_documents,
    serve_deployment_document_file,
)

router = APIRouter(tags=["deployment-documents"])


class DeploymentDocumentListQuery(BaseModel):
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=10, ge=1, le=100)
    search: str | None = None
    sort_by: str | None = Field(default="createdAt", alias="sortBy")
    sort_order: str | None = Field(default="desc", alias="sortOrder")


@router.get("")
async def get_deployment_documents(
    ctx: Annotated[RequestContext, Depends(get_context)],
    query: Annotated[DeploymentDocumentListQuery, Depends()],
):
    """List deployment documents scoped to the current tenant."""
    if not ctx.tenant_id:
        return error("Tenant context is required", 400)

    async with session_scope() as session:
        items, pagination_meta = await list_deployment_documents(
            session,
            ctx.tenant_id,
            DeploymentDocumentListOptions(
                page=query.page,
                limit=query.limit,
                search=query.search,
                sort_by=query.sort_by,
                sort_order=query.sort_order,
            ),
            user=ctx.user,
        )
    return paginated(items, pagination_meta, "Deployment documents retrieved successfully")


@router.get("/{doc_id}")
async def get_deployment_document_detail(
    ctx: Annotated[RequestContext, Depends(get_context)],
    doc_id: Annotated[str, Path()],
):
    """Retrieve a single deployment document by ID within the current tenant."""
    if not ctx.tenant_id:
        return error("Tenant context is required", 400)
    if not is_valid_id(doc_id):
        return error("Invalid deployment document ID", 400)

    async with session_scope() as session:
        document = await get_deployment_document_by_id(session, ctx.tenant_id, doc_id, user=ctx.user)
    if not document:
        return not_found("Deployment document not found")
    return success(document, "Deployment document retrieved successfully")


@router.get("/{doc_id}/preview")
async def preview_deployment_document(
    ctx: Annotated[RequestContext, Depends(get_context)],
    doc_id: Annotated[str, Path()],
):
    """Preview the stored file inline for a tenant-scoped deployment document."""
    return await serve_deployment_document_file(ctx, doc_id, "inline")


@router.get("/{doc_id}/files/{file_id}/preview")
async def preview_deployment_document_file(
    ctx: Annotated[RequestContext, Depends(get_context)],
    doc_id: Annotated[str, Path()],
    file_id: Annotated[str, Path()],
):
    """Preview the stored file inline via file-scoped URL for FilePreviewModal."""
    _ = file_id
    return await serve_deployment_document_file(ctx, doc_id, "inline")


@router.get("/{doc_id}/download")
async def download_deployment_document(
    ctx: Annotated[RequestContext, Depends(get_context)],
    doc_id: Annotated[str, Path()],
):
    """Download the stored file for a tenant-scoped deployment document."""
    return await serve_deployment_document_file(ctx, doc_id, "attachment")
