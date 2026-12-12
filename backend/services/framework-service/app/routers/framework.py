"""Port of framework.controller.js + framework.routes.js."""

from __future__ import annotations

import json
import logging
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
)
from fastapi import Path as ApiPath
from fastapi import (
    Query,
    Request,
    Response,
    UploadFile,
    WebSocket,
)
from pydantic import BaseModel, Field
from vora_shared import file_storage
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.database import session_scope
from vora_shared.models import Framework
from vora_shared.query_builder import build_pagination_meta
from vora_shared.responses import error, paginated, success
from vora_shared.roles import ROLE_GLOBAL_EXPERT, ROLE_SUPERADMIN
from vora_shared.websockets import authenticate_ws, handle_polling_websocket
from vora_shared.workflow import complete_workflow_tasks, record_workflow_event, upsert_workflow_task

from app.helpers import framework_controls_helper as controls_helper
from app.helpers import framework_file_helper as file_helper
from app.helpers import (
    framework_helper,
)
from app.helpers import framework_lifecycle_helper as lifecycle_helper
from app.helpers import framework_listing_helper as listing_helper
from app.helpers import framework_report_helper as report_helper
from app.helpers.framework_listing_helper import FrameworkDetailPoller
from app.schemas.framework import (
    AddControlBody,
    RejectFrameworkBody,
    UpdateControlBody,
    UpdateControlWeightageBody,
    UpdateSectionBody,
)

router = APIRouter(tags=["framework"])
logger = logging.getLogger(__name__)


class AvailableCategoriesQuery(BaseModel):
    page: int = 1
    limit: int = 10
    search: str | None = None
    is_active: str | None = Field(default=None, alias="isActive")
    access_status: str | None = Field(default=None, alias="accessStatus")
    sort_by: str | None = Field(default=None, alias="sortBy")
    sort_order: str | None = Field(default=None, alias="sortOrder")


class FrameworkListQuery(BaseModel):
    page: int = 1
    limit: int = 10
    search: str | None = None
    ai_status: str | None = Field(default=None, alias="aiStatus")
    framework_type: str | None = Field(default=None, alias="frameworkType")
    approval_status: str | None = Field(default=None, alias="approvalStatus")
    sort_by: str | None = Field(default=None, alias="sortBy")
    sort_order: str | None = Field(default=None, alias="sortOrder")


class FrameworkUpdateForm:
    def __init__(
        self,
        metadata: Annotated[str | None, Form()] = None,
        files: Annotated[list[UploadFile] | None, File()] = None,
    ):
        self.metadata = metadata
        self.files = files


# ─── Categories ───────────────────────────────────────────────────────────────


@router.get("/categories/available")
async def get_available_categories(
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    query: Annotated[AvailableCategoriesQuery, Query()],
):
    logger.info(
        "[GET-CATEGORIES] user_id=%s page=%s limit=%s",
        ctx.user.id,
        query.page,
        query.limit,
    )
    options = {
        "page": query.page,
        "limit": query.limit,
        "search": query.search,
        "is_active": query.is_active,
        "access_status": query.access_status,
        "sort_by": query.sort_by,
        "sort_order": query.sort_order,
    }
    async with session_scope() as session:
        data, page_num, limit_num, total = await listing_helper.list_available_categories(
            session, str(ctx.user.id), options
        )
    message = (
        "Available framework categories retrieved successfully"
        if data
        else listing_helper.category_empty_message(query.search)
    )
    return paginated(data, build_pagination_meta(page_num, limit_num, total), message)


# ─── Listing ──────────────────────────────────────────────────────────────────


@router.get("/all-frameworks")
async def get_all_frameworks(
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    query: Annotated[FrameworkListQuery, Query()],
):
    logger.info(
        "[LIST-FRAMEWORKS] user_id=%s page=%s limit=%s",
        ctx.user.id,
        query.page,
        query.limit,
    )
    options = {
        "page": query.page,
        "limit": query.limit,
        "search": query.search,
        "ai_status": query.ai_status,
        "framework_type": query.framework_type,
        "approval_status": query.approval_status,
        "sort_by": query.sort_by,
        "sort_order": query.sort_order,
    }
    async with session_scope() as session:
        data, page_num, limit_num, total = await listing_helper.list_frameworks(session, ctx.user, options)
    message = framework_helper.get_framework_message(
        len(data), query.search, query.ai_status, query.approval_status
    )
    return paginated(data, build_pagination_meta(page_num, limit_num, total), message)


# ─── Single framework ─────────────────────────────────────────────────────────


@router.get("/{id}")
async def get_framework_by_id(
    item_id: Annotated[str, ApiPath(alias="id")], ctx: Annotated[AuthenticatedUser, Depends(authenticate)]
):
    if str(ctx.user.id) != "ws-client":
        logger.info("[GET-FRAMEWORK] Fetching framework | id=%s | user_id=%s", item_id, ctx.user.id)

    async with session_scope() as session:
        response_data = await listing_helper.framework_detail(session, item_id)
        if response_data is None:
            logger.warning("[GET-FRAMEWORK] Framework not found: %s", item_id)
            return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"], 404)

    return success(response_data, msg.FRAMEWORK_MESSAGES["FRAMEWORK_RETRIEVED_SUCCESS"])


@router.websocket("/{id}/ws")
async def framework_detail_ws(
    websocket: WebSocket,
    item_id: Annotated[str, ApiPath(alias="id")],
    token: Annotated[str | None, Query()] = None,
    tenant_id: Annotated[str | None, Query(alias="tenantId")] = None,
):
    ctx = await authenticate_ws(websocket, token, tenant_id)
    if not ctx:
        return

    poller = FrameworkDetailPoller(item_id, ctx, get_framework_by_id)
    await handle_polling_websocket(websocket, poll_func=poller, poll_interval=5)


@router.get("/{id}/download-report")
async def download_framework_report(
    item_id: Annotated[str, ApiPath(alias="id")], ctx: Annotated[AuthenticatedUser, Depends(authenticate)]
):
    logger.info("[DOWNLOAD-FRAMEWORK-REPORT] id=%s user_id=%s", item_id, ctx.user.id)
    async with session_scope() as session:
        pdf_bytes, filename, failure = await report_helper.prepare_framework_report(session, item_id)
    if failure:
        return failure

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{id}/approve")
async def approve_framework(
    item_id: Annotated[str, ApiPath(alias="id")],
    request: Request,
    background_tasks: BackgroundTasks,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        result = await lifecycle_helper.approve_framework(session, item_id, ctx.user)
        if result.status_code < 400:
            framework = await session.get(Framework, item_id)
            await complete_workflow_tasks(
                session,
                dedupe_key=f"official:finalize:{item_id}",
                completed_by_user_id=str(ctx.user.id),
            )
            if getattr(framework, "frameworkCategoryId", None):
                await complete_workflow_tasks(
                    session,
                    dedupe_key=f"official:upload:{ctx.user.id}:{framework.frameworkCategoryId}",
                    completed_by_user_id=str(ctx.user.id),
                )
            await upsert_workflow_task(
                session,
                task_type="framework_assignment",
                title=f"Assign Finalized Framework — {framework.frameworkName} ({framework.frameworkVersion})",
                description="Global Expert finalized official framework. Available for Super Admin to assign to organizations.",
                assigned_role=ROLE_SUPERADMIN,
                requester_user_id=str(ctx.user.id),
                requester_name=ctx.user.name,
                requester_role=ROLE_GLOBAL_EXPERT,
                scope="official",
                priority="low",
                entity_type="framework",
                entity_id=item_id,
                framework_id=item_id,
                framework_name=framework.frameworkName,
                framework_version=framework.frameworkVersion,
                organization_name="Global",
                action_label="Assign Framework",
                action_path="/framework-assignments",
                dedupe_key=f"official:assign:{item_id}",
            )
            await record_workflow_event(
                session,
                entity_type="framework",
                entity_id=item_id,
                framework_id=item_id,
                event_type="framework.finalized",
                stage="Official Governance",
                title="Finalized by Global Expert",
                actor_user_id=str(ctx.user.id),
                actor_name=ctx.user.name,
                actor_role=str(ctx.user.role),
                version="Master",
                dedupe_key=f"evt:fw-finalized:{item_id}",
                metadata={"frameworkName": framework.frameworkName},
            )
            await lifecycle_helper.notify_superadmins(
                background_tasks,
                request,
                session,
                lifecycle_helper.FrameworkLifecycleNotification(
                    event_type="framework.finalized",
                    title="Framework finalized",
                    action=f"{ctx.user.name} finalized",
                    framework_id=item_id,
                    framework_name=framework.frameworkName,
                    framework_version=framework.frameworkVersion,
                ),
            )
            result.background = background_tasks
        return result


@router.post("/{id}/reject")
async def reject_framework(
    item_id: Annotated[str, ApiPath(alias="id")],
    body: RejectFrameworkBody,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        return await lifecycle_helper.reject_framework(session, item_id, ctx.user, body.rejectionReason)


@router.post("/upload")
async def upload_framework(
    request: Request,
    background_tasks: BackgroundTasks,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    metadata: Annotated[str, Form()],
    files: Annotated[list[UploadFile], File()],
):
    async with session_scope() as session:
        result = await lifecycle_helper.create_framework(session, metadata, files, ctx.user)
        if result.status_code < 400:
            framework_id = result.body and json.loads(result.body).get("data", {}).get("id")
            if framework_id:
                framework_data = json.loads(result.body)["data"]
                fw_obj = await session.get(Framework, framework_id)
                category_id = (
                    str(fw_obj.frameworkCategoryId)
                    if fw_obj and getattr(fw_obj, "frameworkCategoryId", None)
                    else framework_data.get("frameworkCategoryId")
                )
                if category_id:
                    await complete_workflow_tasks(
                        session,
                        dedupe_key=f"official:upload:{ctx.user.id}:{category_id}",
                        completed_by_user_id=str(ctx.user.id),
                    )
                await upsert_workflow_task(
                    session,
                    task_type="official_framework_finalisation",
                    title=f"Finalize Extracted Controls — {framework_data['frameworkName']} ({framework_data['frameworkVersion']})",
                    description="Review extracted controls and weights, then finalize the official framework directly in the catalog.",
                    assigned_role=ROLE_GLOBAL_EXPERT,
                    assigned_user_id=str(ctx.user.id),
                    requester_user_id=str(ctx.user.id),
                    requester_name="AI Extraction Pipeline",
                    requester_role=ROLE_GLOBAL_EXPERT,
                    scope="official",
                    priority="high",
                    entity_type="framework",
                    entity_id=framework_id,
                    framework_id=framework_id,
                    framework_name=framework_data["frameworkName"],
                    framework_version=framework_data["frameworkVersion"],
                    organization_name="Global",
                    action_label="Open Framework",
                    action_path="/frameworks",
                    dedupe_key=f"official:finalize:{framework_id}",
                )
                await record_workflow_event(
                    session,
                    entity_type="framework",
                    entity_id=framework_id,
                    framework_id=framework_id,
                    event_type="framework.uploaded",
                    stage="Official Governance",
                    title="Framework Uploaded & Controls Extracted",
                    actor_user_id=str(ctx.user.id),
                    actor_name=ctx.user.name,
                    actor_role=str(ctx.user.role),
                    version="Master",
                    dedupe_key=f"evt:fw-uploaded:{framework_id}",
                    metadata={"frameworkName": framework_data["frameworkName"]},
                )
                await lifecycle_helper.notify_superadmins(
                    background_tasks,
                    request,
                    session,
                    lifecycle_helper.FrameworkLifecycleNotification(
                        event_type="framework.uploaded",
                        title="Framework uploaded",
                        action=f"{ctx.user.name} uploaded",
                        framework_id=framework_id,
                        framework_name=framework_data["frameworkName"],
                        framework_version=framework_data["frameworkVersion"],
                    ),
                )
            result.background = background_tasks
        return result


@router.put("/{id}")
async def update_framework(
    item_id: Annotated[str, ApiPath(alias="id")],
    request: Request,
    background_tasks: BackgroundTasks,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    form: Annotated[FrameworkUpdateForm, Depends()],
):
    upload_files = form.files or []
    async with session_scope() as session:
        result, failure = await lifecycle_helper.update_framework(
            session, item_id, form.metadata, upload_files, ctx.user
        )
        if failure:
            return failure
        response_data = result["payload"]
        paths_to_delete = result["paths_to_delete"]
        await lifecycle_helper.notify_superadmins(
            background_tasks,
            request,
            session,
            lifecycle_helper.FrameworkLifecycleNotification(
                event_type="framework.updated",
                title="Framework updated",
                action=f"{ctx.user.name} updated",
                framework_id=item_id,
                framework_name=response_data["frameworkName"],
                framework_version=response_data["frameworkVersion"],
            ),
        )
    for path in paths_to_delete:
        file_storage.delete_file(path)
    response = success(response_data, msg.FRAMEWORK_MESSAGES["FRAMEWORK_UPDATED_SUCCESSFULLY"])
    response.background = background_tasks
    return response


@router.delete("/{id}")
async def delete_framework(
    item_id: Annotated[str, ApiPath(alias="id")], ctx: Annotated[AuthenticatedUser, Depends(authenticate)]
):
    async with session_scope() as session:
        framework_id, paths, failure = await lifecycle_helper.delete_framework(session, item_id, ctx.user)
        if failure:
            return failure
    for path in paths:
        file_storage.delete_file(path)
    return success({"id": framework_id}, msg.FRAMEWORK_MESSAGES["FRAMEWORK_DELETED_SUCCESSFULLY"])


# ─── Files ────────────────────────────────────────────────────────────────────


@router.get("/{frameworkId}/files")
async def get_framework_files(
    framework_id: Annotated[str, ApiPath(alias="frameworkId")],
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        return await file_helper.list_framework_files(session, framework_id, ctx.user)


@router.get("/{frameworkId}/files/{fileId}")
async def get_framework_file_by_id(
    framework_id: Annotated[str, ApiPath(alias="frameworkId")],
    file_id: Annotated[str, ApiPath(alias="fileId")],
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        return await file_helper.get_framework_file(session, framework_id, file_id, ctx.user)


@router.get("/{frameworkId}/files/{fileId}/download")
async def download_framework_file(
    framework_id: Annotated[str, ApiPath(alias="frameworkId")],
    file_id: Annotated[str, ApiPath(alias="fileId")],
):
    async with session_scope() as session:
        return await file_helper.download_framework_file(session, framework_id, file_id)


@router.get("/{frameworkId}/files/{fileId}/preview")
async def preview_framework_file(
    framework_id: Annotated[str, ApiPath(alias="frameworkId")],
    file_id: Annotated[str, ApiPath(alias="fileId")],
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        return await file_helper.preview_framework_file(session, framework_id, file_id, ctx.user)


# ─── Merged control CRUD ──────────────────────────────────────────────────────


@router.post("/{id}/controls")
async def add_framework_control(
    item_id: Annotated[str, ApiPath(alias="id")],
    body: AddControlBody,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        return await controls_helper.add_merged_control(session, item_id, ctx.user, body)


@router.patch("/{id}/controls/{control_id}")
async def update_framework_control(
    item_id: Annotated[str, ApiPath(alias="id")],
    control_id: str,
    body: UpdateControlBody,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        return await controls_helper.update_merged_control(session, item_id, control_id, ctx.user, body)


@router.patch("/{id}/controls/{control_id}/weightage")
async def update_framework_control_weightage(
    item_id: Annotated[str, ApiPath(alias="id")],
    control_id: str,
    body: UpdateControlWeightageBody,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        return await controls_helper.update_merged_control_weightage(
            session, item_id, control_id, ctx.user, body.weightage
        )


@router.delete("/{id}/controls/{control_id}")
async def delete_framework_control(
    item_id: Annotated[str, ApiPath(alias="id")],
    control_id: str,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        return await controls_helper.delete_merged_control(session, item_id, control_id, ctx.user)


@router.patch("/{id}/sections/{section_id}")
async def update_framework_section(
    item_id: Annotated[str, ApiPath(alias="id")],
    section_id: str,
    body: UpdateSectionBody,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    async with session_scope() as session:
        return await controls_helper.rename_merged_section(session, item_id, section_id, ctx.user, body.name)
