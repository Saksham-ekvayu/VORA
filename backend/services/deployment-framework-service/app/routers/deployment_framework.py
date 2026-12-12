"""Port of deployment-framework-service-main/src/routes/deployment-framework.routes.js
+ src/controllers/deployment-framework.controller.js (excluding assignment/dashboard routes,
which live in framework_assignment.py / dashboard.py)."""

import json
import logging
import os
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Depends,
    File,
    Form,
    Path,
    Query,
    Request,
    UploadFile,
    WebSocket,
)
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import messages as msg
from vora_shared import query_builder
from vora_shared.compliance_history import delete_compliance_results_for_parents
from vora_shared.database import session_scope
from vora_shared.ids import new_id
from vora_shared.messages import (
    format_message,
)
from vora_shared.models import (
    DeploymentComplianceAnalysis,
    DeploymentDocument,
    DeploymentFramework,
    PackageComparison,
    PackageGapAnalysis,
)
from vora_shared.models.deployment_framework import (
    FrameworkPackageDocument,
    PackageVersion,
)
from vora_shared.notifications import NotificationContent, notify_org_admins
from vora_shared.responses import error, forbidden, paginated, success
from vora_shared.roles import (
    ROLE_GLOBAL_EXPERT,
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_SUPERADMIN,
)
from vora_shared.security import RequestContext, get_context
from vora_shared.validators import validate_evidence_path
from vora_shared.websockets import authenticate_ws, handle_polling_websocket

from app.helpers import deployment_framework_control_helpers as control_helpers
from app.helpers import deployment_framework_helpers as helpers
from app.helpers import deployment_framework_route_helpers as route_helpers
from app.helpers import deployment_framework_workflow_helpers as workflow_helpers
from app.helpers.assignment_access import AssignmentAccessOptions, assigned_framework_error
from app.helpers.deployment_framework_helpers import coerce_packages, dump_packages
from app.routers.deployment_framework_review import (
    ReviewRequestDependencies,
)
from app.routers.deployment_framework_review import router as review_router
from app.services import (
    data_formatter,
)

logger = logging.getLogger("deployment_framework_router")

router = APIRouter(tags=["deployment-framework"])

_RESOURCE_DEPLOYMENT_FRAMEWORK = "Deployment framework"
_RESOURCE_PACKAGE_VERSION = "Package version"


class DeploymentFrameworkListQuery(BaseModel):
    page: int | None = None
    limit: int = 10
    search: str | None = None
    sort_by: str | None = Field(default=None, alias="sortBy")
    sort_order: str | None = Field(default=None, alias="sortOrder")
    ai_extraction_status: str | None = Field(default=None, alias="aiExtractionStatus")
    request_review_status: str | None = Field(default=None, alias="requestReviewStatus")


class DeploymentFrameworkUploadForm:
    def __init__(
        self,
        file: Annotated[list[UploadFile] | None, File()] = None,
        files: Annotated[list[UploadFile] | None, File()] = None,
        metadata: Annotated[str | None, Form()] = None,
    ):
        self.file = file
        self.files = files
        self.metadata = metadata


class DeploymentFrameworkUpdateForm:
    def __init__(
        self,
        files: Annotated[list[UploadFile] | None, File()] = None,
        metadata: Annotated[str | None, Form()] = None,
    ):
        self.files = files
        self.metadata = metadata


# ─── GET / (list) ───────────────────────────────────────────────────────────


_ALLOWED_SORT_FIELDS = (
    "createdAt",
    "updatedAt",
    "frameworkName",
    "fileType",
    "fileSize",
    "originalFileName",
)


@router.get("/")
async def get_deployment_frameworks(
    ctx: Annotated[RequestContext, Depends(get_context)],
    query: Annotated[DeploymentFrameworkListQuery, Query()],
):
    logger.info(
        "[LIST-DEPLOYMENT-FRAMEWORKS] Request | user_id=%s | role=%s | page=%s | limit=%s | search=%s",
        ctx.user.id,
        ctx.user.role,
        query.page,
        query.limit,
        query.search,
    )

    async with session_scope() as session:
        all_docs = await route_helpers.load_visible_frameworks(session, ctx)
        all_docs = route_helpers.filter_frameworks_by_search(all_docs, query.search)

        sort_field = query.sort_by if query.sort_by in _ALLOWED_SORT_FIELDS else "createdAt"
        reverse = (query.sort_order or "").lower() != "asc"
        all_docs.sort(key=lambda d: getattr(d, sort_field, None) or d.createdAt, reverse=reverse)

        maps = await data_formatter.hydrate_maps(session, all_docs)
        formatted = [data_formatter.format_deployment_framework_list_item(doc, maps) for doc in all_docs]

        if query.ai_extraction_status:
            formatted = [
                d
                for d in formatted
                if (d.get("aiExtraction") or {}).get("status") == query.ai_extraction_status
            ]
        if query.request_review_status:
            formatted = [
                d
                for d in formatted
                if (d.get("requestReview") or {}).get("status") == query.request_review_status
            ]

        page_num = query_builder.clamp_page(query.page)
        limit_num = query_builder.clamp_limit(query.limit)
        total = len(formatted)
        start = (page_num - 1) * limit_num
        pagination_meta = query_builder.build_pagination_meta(page_num, limit_num, total)
        page_items = formatted[start : start + limit_num]

        message = control_helpers.get_list_response_message(
            ctx.user.role,
            bool(page_items),
            query.search,
            query.ai_extraction_status,
            query.request_review_status,
        )

        logger.info(
            "[LIST-DEPLOYMENT-FRAMEWORKS] Retrieved %s from %s total | user_id=%s",
            len(page_items),
            total,
            ctx.user.id,
        )
        return paginated(page_items, pagination_meta, message)


# ─── GET /client-controls ───────────────────────────────────────────────────


@router.get("/client-controls")
async def get_deployment_framework_package_client_controls(
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    logger.info("[GET-CLIENT-CONTROLS] Fetching client controls | user_id=%s", ctx.user.id)
    async with session_scope() as session:
        frameworks = list(
            (
                await session.execute(
                    select(DeploymentFramework).where(DeploymentFramework.tenantId == ctx.tenant_id)
                )
            )
            .scalars()
            .all()
        )
        live_by_fw = []
        for fw in frameworks:
            if await assigned_framework_error(
                session,
                fw,
                ctx.tenant_id,
                AssignmentAccessOptions(allow_revoked=True, user=ctx.user),
            ):
                continue
            live_package = control_helpers.get_live_package(fw)
            if live_package:
                live_by_fw.append((fw, live_package))

        merges, assignments = await route_helpers.load_client_control_relations(session, live_by_fw)

        client_controls = [
            control_helpers.format_client_control(
                fw,
                live_package,
                merges.get(str(live_package.mergeDocument)) if live_package.mergeDocument else None,
                (
                    assignments.get(str(fw.assignedFrameworkId))
                    if getattr(fw, "assignedFrameworkId", None)
                    else None
                ),
            )
            for fw, live_package in live_by_fw
        ]

        return success(
            client_controls, msg.DEPLOYMENT_FRAMEWORK_MESSAGES["CLIENT_CONTROLS_RETRIEVED_SUCCESS"]
        )


# ─── PATCH /:id/deployment-points ───────────────────────────────────────────


def _parse_point_path_update(
    body: dict[str, Any],
) -> tuple[str | None, control_helpers.DeploymentPointPathUpdate | None, Any]:
    control_id = body.get("controlId")
    point_id = body.get("pointId")
    path_value = body.get("path")
    source_value = body.get("source")
    package_version = body.get("packageVersion")
    if not control_id or not point_id or not package_version or path_value is None:
        return None, None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["CONTROL_POINT_PATH_REQUIRED"], 400)
    try:
        validated_path = validate_evidence_path(path_value, source_value)
    except ValueError as e:
        return None, None, error(str(e), 400)
    return (
        package_version,
        control_helpers.DeploymentPointPathUpdate(
            section_id=body.get("sectionId"),
            control_id=control_id,
            point_id=point_id,
            path=validated_path,
            source=source_value,
        ),
        None,
    )


@router.patch("/{id}/deployment-points")
async def update_deployment_package_point_path(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    body: Annotated[dict[str, Any], Body(...)],
):
    logger.info("[UPDATE-DEPLOYMENT-POINTS] Update request | id=%s | user_id=%s", item_id, ctx.user.id)
    package_version, update, parse_error = _parse_point_path_update(body)
    if parse_error or not package_version or not update:
        return parse_error

    async with session_scope() as session:
        framework, package_merge, failure = await route_helpers.load_writable_package_merge(
            session, item_id, ctx.tenant_id or "", package_version, ctx.user
        )
        if failure:
            return failure
        merge_data = dict(package_merge.controls or {})
        controls_data = list(merge_data.get("controls_data") or [])
        if not control_helpers.update_deployment_point_path(controls_data, update):
            return route_helpers.not_found(
                msg.DEPLOYMENT_FRAMEWORK_MESSAGES["CONTROL_OR_DEPLOYMENT_POINT_NOT_FOUND"]
            )

        merge_data["controls_data"] = controls_data
        package_merge.controls = merge_data
        flag_modified(package_merge, "controls")
        await workflow_helpers.sync_evidence_setup_completion(
            session, framework, package_merge, package_version, ctx
        )
        return success(
            {
                "frameworkId": (str(framework.id) if framework and getattr(framework, "id", None) else None),
                "packageVersion": package_version,
                "sectionId": update.section_id,
                "controlId": update.control_id,
                "pointId": update.point_id,
                "path": update.path,
                "source": update.source,
            },
            msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DEPLOYMENT_POINT_PATH_UPDATED_SUCCESS"],
        )


# ─── PATCH /:id/bulk-update-points ──────────────────────────────────────────


@router.patch("/{id}/bulk-update-points")
async def bulk_update_deployment_package_points_path(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    body: Annotated[dict[str, Any], Body(...)],
):
    logger.info("[BULK-UPDATE-DEPLOYMENT-POINTS] Request | id=%s | user_id=%s", item_id, ctx.user.id)
    path_value = body.get("path")
    source_value = body.get("source")
    package_version = body.get("packageVersion")

    if not package_version or path_value is None or source_value is None:
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["CONTROL_POINT_PATH_SOURCE_REQUIRED"], 400)

    try:
        path_value = validate_evidence_path(path_value, source_value)
    except ValueError as e:
        return error(str(e), 400)

    async with session_scope() as session:
        framework, package_merge, failure = await route_helpers.load_writable_package_merge(
            session, item_id, ctx.tenant_id or "", package_version, ctx.user
        )
        if failure:
            return failure
        merge_data = dict(package_merge.controls or {})
        controls_data = list(merge_data.get("controls_data") or [])

        updated_count = control_helpers.bulk_update_deployment_point_paths(
            controls_data, path_value, source_value
        )

        merge_data["controls_data"] = controls_data
        package_merge.controls = merge_data
        flag_modified(package_merge, "controls")
        await workflow_helpers.sync_evidence_setup_completion(
            session, framework, package_merge, package_version, ctx
        )

        return success(
            {
                "frameworkId": (str(framework.id) if framework and getattr(framework, "id", None) else None),
                "packageVersion": package_version,
                "path": path_value,
                "source": source_value,
                "updatedCount": updated_count,
            },
            format_message(
                msg.DEPLOYMENT_FRAMEWORK_MESSAGES["BULK_UPDATED_DEPLOYMENT_POINTS_SUCCESS"],
                count=updated_count,
            ),
        )


def _validate_section_package_writable(target_package: Any, user_role: str, package_version: str):
    if edit_error := control_helpers.package_edit_error(target_package):
        return edit_error
    if user_role not in [ROLE_ORG_AUDITOR, ROLE_ORG_ADMIN]:
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["YOU_DON_T_HAVE_PERMISSION_TO_MODIFY_THIS"], 403)
    if target_package.status == "live" or (
        target_package.expertReview and target_package.expertReview.status == "approved"
    ):
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["CANNOT_EDIT_SECTIONS_APPROVED_LIVE"], 403)
    if not getattr(target_package, "documents", None):
        return error(
            format_message(
                msg.DEPLOYMENT_FRAMEWORK_MESSAGES["NO_DOCUMENTS_IN_PACKAGE"],
                packageVersion=package_version,
            ),
            404,
        )
    return None


async def _validate_section_rename_target(
    session,
    item_id: str,
    package_version: str,
    ctx: RequestContext,
):
    framework = (
        await session.execute(
            select(DeploymentFramework).where(
                DeploymentFramework.id == str(item_id),
                DeploymentFramework.tenantId == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not framework:
        return None, None, route_helpers.not_found(_RESOURCE_DEPLOYMENT_FRAMEWORK)
    if assignment_failure := await assigned_framework_error(
        session, framework, ctx.tenant_id, AssignmentAccessOptions(for_write=True, user=ctx.user)
    ):
        return None, None, assignment_failure
    target_package = next(
        (p for p in coerce_packages(framework.packages) if p.packageVersion == package_version), None
    )
    if not target_package:
        return None, None, route_helpers.not_found(_RESOURCE_PACKAGE_VERSION)
    if package_error := _validate_section_package_writable(target_package, ctx.user.role, package_version):
        return None, None, package_error
    return framework, target_package, None


@router.patch("/{id}/packages/{packageVersion}/sections/{sectionId}")
async def update_deployment_framework_section(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    package_version: Annotated[str, Path(alias="packageVersion")],
    section_id: Annotated[str, Path(alias="sectionId")],
    body: Annotated[dict, Body(...)],
):
    logger.info(
        "[UPDATE-SECTION] Updating section | id=%s | package_version=%s | section_id=%s | user_id=%s",
        item_id,
        package_version,
        section_id,
        ctx.user.id,
    )
    name = body.get("name")
    if not name:
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["SECTION_NAME_REQUIRED"], 400)

    async with session_scope() as session:
        framework, target_package, failure = await _validate_section_rename_target(
            session, item_id, package_version, ctx
        )
        if failure:
            return failure
        target_section = await route_helpers.rename_section_in_package(
            session, target_package.documents, section_id, name.strip()
        )
        if not target_section:
            return error(
                format_message(
                    msg.DEPLOYMENT_FRAMEWORK_MESSAGES["SECTION_NOT_FOUND_IN_PACKAGE"],
                    sectionId=section_id,
                    packageVersion=package_version,
                ),
                404,
            )
        framework.updatedAt = route_helpers.utcnow()
        return success(
            {
                "section": {"id": target_section.get("id"), "name": target_section.get("name")},
                "packageVersion": package_version,
            },
            f"Section {section_id} updated successfully in package {package_version}",
        )


# ─── GET /:id ────────────────────────────────────────────────────────────────


@router.get("/{id}")
async def get_deployment_framework_by_id(
    item_id: Annotated[str, Path(alias="id")], ctx: Annotated[RequestContext, Depends(get_context)]
):
    async with session_scope() as session:
        framework = await session.get(DeploymentFramework, str(item_id))
        if not framework:
            logger.warning("[GET-DEPLOYMENT-FRAMEWORK] Framework not found: %s", item_id)
            return route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])

        access_err = await route_helpers.validate_framework_get_access(session, framework, ctx)
        if access_err:
            return access_err

        view_framework, view_err = route_helpers.resolve_framework_detail_view(framework, ctx.user)
        if view_err:
            return view_err

        maps = await data_formatter.hydrate_maps(session, [framework])
        response_data = data_formatter.format_deployment_framework(view_framework, maps, True)
        return success(response_data, msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_RETRIEVED_SUCCESS"])


@router.websocket("/{id}/ws")
async def deployment_framework_detail_ws(
    websocket: WebSocket,
    item_id: Annotated[str, Path(alias="id")],
    token: str | None = Query(None),
    tenant_id: Annotated[str | None, Query(alias="tenantId")] = None,
):
    auth_user = await authenticate_ws(websocket, token, tenant_id)
    if not auth_user:
        return
    ctx = RequestContext(user=auth_user.user, tenant_id=auth_user.tenant_id)

    async def poll_deployment_framework():
        res = await get_deployment_framework_by_id(item_id, ctx)
        if hasattr(res, "body"):
            data_dict = json.loads(res.body.decode("utf-8"))
            return data_dict.get("data") if data_dict.get("success") else None
        return res.get("data") if isinstance(res, dict) and res.get("success") else None

    await handle_polling_websocket(websocket, poll_func=poll_deployment_framework, poll_interval=5)


@router.websocket("/{id}/packages/{packageVersion}/ws")
async def deployment_framework_package_ws(
    websocket: WebSocket,
    item_id: Annotated[str, Path(alias="id")],
    package_version: Annotated[str, Path(alias="packageVersion")],
    token: str | None = Query(None),
    tenant_id: Annotated[str | None, Query(alias="tenantId")] = None,
):
    auth_user = await authenticate_ws(websocket, token, tenant_id)
    if not auth_user:
        return
    ctx = RequestContext(user=auth_user.user, tenant_id=auth_user.tenant_id)

    async def poll_deployment_framework_package():
        res = await get_deployment_framework_package_by_version(item_id, package_version, ctx)
        if hasattr(res, "body"):
            data_dict = json.loads(res.body.decode("utf-8"))
            return data_dict.get("data") if data_dict.get("success") else None
        return res.get("data") if isinstance(res, dict) and res.get("success") else None

    await handle_polling_websocket(websocket, poll_func=poll_deployment_framework_package, poll_interval=5)


# ─── GET /:id/packages/:packageVersion ──────────────────────────────────────


async def _resolve_package_version_view(session, item_id: str, package_version: str, ctx: RequestContext):
    user = ctx.user
    framework = await session.get(DeploymentFramework, str(item_id))
    if not framework or (user.role != ROLE_GLOBAL_EXPERT and framework.tenantId != ctx.tenant_id):
        return None, None, route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])
    assignment_failure = await assigned_framework_error(
        session,
        framework,
        ctx.tenant_id or framework.tenantId,
        AssignmentAccessOptions(allow_revoked=True, allow_unfinalized=True),
    )
    if assignment_failure:
        return None, None, assignment_failure
    if user.role == ROLE_ORG_AUDITOR and not await route_helpers.check_auditor_ownership(
        session,
        str(framework.assignedFrameworkId or ""),
        str(ctx.tenant_id or framework.tenantId),
        str(user.id),
    ):
        return None, None, route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])
    found_package = next(
        (p for p in coerce_packages(framework.packages) if p.packageVersion == package_version), None
    )
    if not found_package:
        return None, None, route_helpers.not_found(_RESOURCE_PACKAGE_VERSION)
    if validation_error := route_helpers.validate_package_access(user.role, str(user.id), found_package):
        return None, None, validation_error
    return framework, found_package, None


@router.get("/{id}/packages/{packageVersion}")
async def get_deployment_framework_package_by_version(
    item_id: Annotated[str, Path(alias="id")],
    package_version: Annotated[str, Path(alias="packageVersion")],
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    logger.info(
        "[GET-PACKAGE-VERSION] Fetching package | id=%s | version=%s | user_id=%s",
        item_id,
        package_version,
        ctx.user.id,
    )
    async with session_scope() as session:
        framework, found_package, failure = await _resolve_package_version_view(
            session, item_id, package_version, ctx
        )
        if failure:
            return failure
        view_framework = route_helpers.FrameworkView(framework, [found_package])
        maps = await data_formatter.hydrate_maps(session, [framework])
        response_data = data_formatter.format_deployment_framework(view_framework, maps, False)
        return success(response_data, msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_RETRIEVED_SUCCESS"])


# ─── PUT /:id (update / new patch) ──────────────────────────────────────────


async def _validate_patch_request(session, item_id: str, ctx: RequestContext, meta_dict: dict[str, Any]):
    framework = await route_helpers.get_framework_for_update(session, item_id, ctx.tenant_id or "")
    if not framework:
        logger.warning("[UPDATE-DEPLOYMENT-FRAMEWORK] Framework not found: %s", item_id)
        return None, None, route_helpers.not_found(_RESOURCE_DEPLOYMENT_FRAMEWORK)
    if assignment_failure := await assigned_framework_error(
        session, framework, ctx.tenant_id, AssignmentAccessOptions(for_write=True, user=ctx.user)
    ):
        return None, None, assignment_failure
    patch_type = meta_dict.get("patchType", "minor")
    if patch_type not in ("minor", "major"):
        logger.warning("[UPDATE-DEPLOYMENT-FRAMEWORK] Invalid patch type: %s", patch_type)
        return None, None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["INVALID_PATCH_TYPE"], 400)
    current_package = next(
        (
            p
            for p in coerce_packages(framework.packages)
            if p.packageVersion == framework.currentPackageVersion
        ),
        None,
    )
    if (
        current_package
        and control_helpers.blob_get(control_helpers.blob_get(current_package, "expertReview"), "status")
        == "requested"
    ):
        return None, None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_LOCKED_FOR_REVIEW"], 403)
    return framework, patch_type, None


async def _apply_framework_patch(
    session,
    framework: DeploymentFramework,
    result: dict[str, Any],
    meta_dict: dict[str, Any],
    ctx: RequestContext,
) -> PackageVersion:
    new_documents = [FrameworkPackageDocument(**d) for d in result["newPackage"]["documents"]]
    await helpers.ensure_document_extraction_refs(session, new_documents)
    result["newPackage"]["documents"] = [d.model_dump(mode="json") for d in new_documents]
    result["newPackage"]["uploadedBy"] = str(ctx.user.id)
    await helpers.ensure_package_analysis_refs(session, result["newPackage"], framework.id)

    new_package = PackageVersion(**result["newPackage"])
    packages = coerce_packages(framework.packages)
    packages.append(new_package)
    framework.packages = dump_packages(packages)
    framework.currentPackageVersion = new_package.packageVersion
    route_helpers.update_framework_metadata(framework, meta_dict)
    framework.updatedAt = route_helpers.utcnow()
    return new_package


@router.put("/{id}")
async def update_deployment_framework(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    background_tasks: BackgroundTasks,
    request: Request,
    form: Annotated[DeploymentFrameworkUpdateForm, Depends()],
):
    files = form.files or []
    logger.info(
        "[UPDATE-DEPLOYMENT-FRAMEWORK] Update request | id=%s | user_id=%s | files=%s",
        item_id,
        ctx.user.id,
        len(files),
    )
    meta_dict = route_helpers.parse_metadata(form.metadata)
    async with session_scope() as session:
        framework, patch_type, failure = await _validate_patch_request(session, item_id, ctx, meta_dict)
        if failure:
            return failure
        try:
            logger.info("[UPDATE-DEPLOYMENT-FRAMEWORK] Processing %s patch | id=%s", patch_type, item_id)
            result, preparation_error = await route_helpers.build_validated_patch(
                route_helpers.ValidatedPatchRequest(
                    framework=framework,
                    files=files,
                    document_updates=helpers.parse_document_updates(meta_dict.get("documents")),
                    patch_type=patch_type,
                    user_id=str(ctx.user.id),
                    framework_id=item_id,
                    validation_hooks=route_helpers.PatchValidationHooks(
                        process_uploaded_files=route_helpers.process_uploaded_files,
                        check_missing_files=route_helpers.check_missing_files,
                    ),
                )
            )
            if preparation_error:
                return preparation_error
            if result is None:
                return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_VALIDATION_FAILED"], 400)
            new_package = await _apply_framework_patch(session, framework, result, meta_dict, ctx)
            if ctx.tenant_id:
                await notify_org_admins(
                    session,
                    background_tasks,
                    request,
                    ctx.tenant_id,
                    NotificationContent(
                        event_type="deployment.patched",
                        title=f"Deployment Framework {patch_type.capitalize()} Patch Created",
                        message=f"{ctx.user.name} created a {patch_type} patch for {framework.frameworkName} (Package: {new_package.packageVersion}).",
                        target_path=f"/deployment-frameworks/{item_id}",
                        entity_id=str(item_id),
                    ),
                )
            return success(
                route_helpers.format_patch_response(framework, new_package, patch_type),
                format_message(
                    msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_PATCH_CREATED_SUCCESS"], patchType=patch_type
                ),
            )
        except (SQLAlchemyError, OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
            logger.exception("[UPDATE-DEPLOYMENT-FRAMEWORK] Error")
            return error(str(exc), 500)


# ─── DELETE /:id ─────────────────────────────────────────────────────────────


@router.delete("/{id}")
async def delete_deployment_framework(
    item_id: Annotated[str, Path(alias="id")], ctx: Annotated[RequestContext, Depends(get_context)]
):
    tenant_id = ctx.tenant_id
    user = ctx.user

    async with session_scope() as session:
        framework = (
            await session.execute(
                select(DeploymentFramework).where(
                    DeploymentFramework.id == str(item_id),
                    DeploymentFramework.tenantId == tenant_id,
                )
            )
        ).scalar_one_or_none()
        if not framework:
            logger.warning("[DELETE-DEPLOYMENT-FRAMEWORK] Framework not found: %s", item_id)
            return route_helpers.not_found(_RESOURCE_DEPLOYMENT_FRAMEWORK)
        assignment_failure = await assigned_framework_error(
            session,
            framework,
            tenant_id,
            AssignmentAccessOptions(allow_revoked=True, allow_unfinalized=True, for_write=True),
        )
        if assignment_failure:
            return assignment_failure

        is_owner = str(framework.uploadedBy) == str(user.id)
        is_admin = user.role in (ROLE_SUPERADMIN, ROLE_ORG_ADMIN)
        if not is_owner and not is_admin:
            logger.warning(
                "[DELETE-DEPLOYMENT-FRAMEWORK] Permission denied | id=%s | user_id=%s", item_id, ctx.user.id
            )
            return forbidden(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["CANNOT_DELETE_FRAMEWORK"])

        packages = coerce_packages(framework.packages)
        file_urls = {doc.fileUrl for pkg in packages for doc in (pkg.documents or []) if doc.fileUrl}
        deleted_count = 0
        for file_url in file_urls:
            try:
                file_path = helpers.get_upload_file_path(file_url)
                if file_path and os.path.exists(file_path):
                    os.remove(file_path)
                    deleted_count += 1
            except (OSError, ValueError, RuntimeError) as exc:
                logger.warning(
                    "[DELETE-DEPLOYMENT-FRAMEWORK] Failed to delete file | file_url=%s | error=%s",
                    file_url,
                    exc,
                )

        await session.execute(
            delete(PackageComparison).where(
                or_(
                    PackageComparison.deploymentFrameworkId == str(item_id),
                    PackageComparison.comparison["deployment_framework_id"].astext == str(item_id),
                )
            )
        )
        await session.execute(
            delete(PackageGapAnalysis).where(
                or_(
                    PackageGapAnalysis.deploymentFrameworkId == str(item_id),
                    PackageGapAnalysis.gapAnalysis["deployment_framework_id"].astext == str(item_id),
                )
            )
        )
        await session.execute(
            delete(DeploymentDocument).where(DeploymentDocument.deploymentFrameworkId == str(item_id))
        )
        analyses = list(
            (
                await session.execute(
                    select(DeploymentComplianceAnalysis).where(
                        DeploymentComplianceAnalysis.deploymentFrameworkId == str(item_id)
                    )
                )
            )
            .scalars()
            .all()
        )
        await delete_compliance_results_for_parents(session, analyses)
        await session.execute(
            delete(DeploymentComplianceAnalysis).where(
                DeploymentComplianceAnalysis.deploymentFrameworkId == str(item_id)
            )
        )

        await session.delete(framework)
        logger.info(
            "[DELETE-DEPLOYMENT-FRAMEWORK] Framework deleted | id=%s | files_deleted=%s | user_id=%s",
            item_id,
            deleted_count,
            ctx.user.id,
        )

        return success(None, msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_DELETED_SUCCESS"])


# ─── POST /upload ────────────────────────────────────────────────────────────


async def _prepare_initial_upload(
    ctx: RequestContext,
    form: DeploymentFrameworkUploadForm,
    meta: dict[str, Any],
):
    if ctx.user.role != ROLE_ORG_AUDITOR:
        return None, forbidden(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["ONLY_INTERNAL_AUDITORS_REQUEST_REVIEW"])
    all_files: list[UploadFile] = [*(form.file or []), *(form.files or [])]
    if not all_files:
        return None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["AT_LEAST_ONE_FILE_REQUIRED"], 400)
    if assignment_failure := await route_helpers.validate_upload_assignment(
        meta.get("assignedFrameworkId"), ctx.tenant_id, user=ctx.user
    ):
        return None, assignment_failure
    version = meta.get("fileVersion") or "1.0.0"
    document_data_array, file_error = await route_helpers.process_initial_upload_files(
        all_files, str(ctx.user.id), meta.get("frameworkVersion"), version
    )
    if file_error:
        return None, file_error
    if document_data_array is None:
        return None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["UPLOADED_FILES_PROCESSING_FAILED"], 400)
    return (version, document_data_array), None


@router.post("/upload", status_code=201)
async def upload_deployment_framework(
    ctx: Annotated[RequestContext, Depends(get_context)],
    request_context: Annotated[ReviewRequestDependencies, Depends()],
    form: Annotated[DeploymentFrameworkUploadForm, Depends()],
):
    logger.info(
        "[UPLOAD-DEPLOYMENT-FRAMEWORK] Upload request | user_id=%s | files=%s",
        ctx.user.id,
        len(form.file or []) + len(form.files or []),
    )
    meta = route_helpers.parse_metadata(form.metadata)
    prepared, prep_error = await _prepare_initial_upload(ctx, form, meta)
    if prep_error:
        return prep_error
    version, document_data_array = prepared

    async with session_scope() as session:
        if await helpers.check_existing_framework(
            session,
            ctx.tenant_id or "",
            meta.get("frameworkVersion"),
            meta.get("frameworkId"),
            meta.get("frameworkCode"),
        ):
            return error(
                format_message(
                    msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_VERSION_ALREADY_EXISTS"],
                    version=meta.get("frameworkVersion"),
                ),
                409,
            )
        document_models = [FrameworkPackageDocument(**d) for d in document_data_array]
        await helpers.ensure_document_extraction_refs(session, document_models)
        package_data: dict[str, Any] = {
            "packageVersion": version,
            "uploadedBy": str(ctx.user.id),
            "type": "pre-release",
            "trigger": msg.DEPLOYMENT_FRAMEWORK_MESSAGES["INITIAL_PACKAGE_DRAFT"],
            "status": "pending",
            "documents": [d.model_dump(mode="json") for d in document_models],
            "expertReview": {"status": "pending"},
        }
        new_framework_id = new_id()
        await helpers.ensure_package_analysis_refs(session, package_data, new_framework_id)
        deployment_framework = DeploymentFramework(
            id=new_framework_id,
            tenantId=ctx.tenant_id,
            frameworkName=meta.get("frameworkName"),
            frameworkId=meta.get("frameworkId"),
            assignedFrameworkId=(
                str(meta.get("assignedFrameworkId")) if meta.get("assignedFrameworkId") else new_framework_id
            ),
            frameworkCategoryId=meta.get("frameworkCategoryId"),
            frameworkCode=meta.get("frameworkCode"),
            frameworkVersion=meta.get("frameworkVersion"),
            currentPackageVersion=version,
            packages=dump_packages([PackageVersion(**package_data)]),
            uploadedBy=str(ctx.user.id),
        )
        session.add(deployment_framework)
        await session.flush()
        await workflow_helpers.record_upload_workflow(session, deployment_framework, version, ctx)
        if ctx.tenant_id:
            await notify_org_admins(
                session,
                request_context.background_tasks,
                request_context.request,
                ctx.tenant_id,
                NotificationContent(
                    event_type="deployment.uploaded",
                    title="Deployment Framework Uploaded",
                    message=f"{ctx.user.name} uploaded deployment framework {deployment_framework.frameworkName} (Package: {version}).",
                    target_path=f"/deployment-frameworks/{deployment_framework.id}",
                    entity_id=str(deployment_framework.id),
                ),
            )
        return success(
            {
                "frameworkId": str(deployment_framework.id),
                "fileIds": [d.fileId for d in document_models],
                "fileNames": [d.originalFileName for d in document_models],
                "packageVersion": version,
                "frameworkName": deployment_framework.frameworkName,
                "uploadUrls": [d.fileUrl for d in document_models],
            },
            msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FILE_UPLOADED_SUCCESS"],
            201,
        )


router.include_router(review_router)
