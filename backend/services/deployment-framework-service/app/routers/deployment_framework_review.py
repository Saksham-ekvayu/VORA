"""Port of deployment-framework-service-main/src/routes/deployment-framework.routes.js
+ src/controllers/deployment-framework.controller.js (excluding assignment/dashboard routes,
which live in framework_assignment.py / dashboard.py)."""

import logging
import os
import re
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Depends,
    Path,
    Request,
    Response,
)
from fastapi.responses import FileResponse
from sqlalchemy import delete, select
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import file_storage
from vora_shared import messages as msg
from vora_shared.compliance_history import delete_compliance_results_for_parents
from vora_shared.database import session_scope
from vora_shared.deployment_package import is_package_locked_for_review
from vora_shared.messages import (
    FRAMEWORK_MESSAGES,
)
from vora_shared.models import (
    DeploymentComplianceAnalysis,
    DeploymentFramework,
    PackageComparison,
    PackageGapAnalysis,
)
from vora_shared.models.deployment_framework import (
    ExpertReview,
)
from vora_shared.notifications import NotificationContent, notify_org_admins
from vora_shared.responses import error, forbidden, success
from vora_shared.roles import (
    ROLE_GLOBAL_EXPERT,
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
)
from vora_shared.security import RequestContext, get_context
from vora_shared.workflow import complete_workflow_tasks

from app.helpers import deployment_framework_control_helpers as control_helpers
from app.helpers import deployment_framework_helpers as helpers
from app.helpers import deployment_framework_route_helpers as route_helpers
from app.helpers import deployment_framework_workflow_helpers as workflow_helpers
from app.helpers.assignment_access import AssignmentAccessOptions, assigned_framework_error
from app.helpers.deployment_framework_helpers import coerce_packages, dump_packages
from app.helpers.reports.deployment_framework_report import (
    generate_deployment_framework_report_pdf,
)
from app.services import (
    data_formatter,
)

logger = logging.getLogger("deployment_framework_router")

router = APIRouter(tags=["deployment-framework"])

_RESOURCE_DEPLOYMENT_FRAMEWORK = "Deployment framework"
_RESOURCE_PACKAGE_VERSION = "Package version"


class ReviewRequestDependencies:
    def __init__(self, request: Request, background_tasks: BackgroundTasks):
        self.request = request
        self.background_tasks = background_tasks


class DocumentControlPath:
    def __init__(
        self,
        item_id: Annotated[str, Path(alias="id")],
        package_version: Annotated[str, Path(alias="packageVersion")],
        file_id: Annotated[str, Path(alias="fileId")],
        control_id: Annotated[str, Path(alias="controlId")],
    ):
        self.item_id = item_id
        self.package_version = package_version
        self.file_id = file_id
        self.control_id = control_id


# ─── GET /:frameworkId/files/:fileId/preview ────────────────────────────────


@router.get("/{frameworkId}/files/{fileId}/preview")
async def preview_framework_file(
    framework_id: Annotated[str, Path(alias="frameworkId")],
    file_id: Annotated[str, Path(alias="fileId")],
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    logger.info("[PREVIEW-FILE] Preview request | framework_id=%s | file_id=%s", framework_id, file_id)
    async with session_scope() as session:
        framework = await session.get(DeploymentFramework, str(framework_id))
        if not framework or not helpers.find_framework_document(framework, file_id):
            logger.warning(
                "[PREVIEW-FILE] Framework or file not found | framework_id=%s | file_id=%s",
                framework_id,
                file_id,
            )
            return route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])

        assignment_failure = await assigned_framework_error(
            session,
            framework,
            ctx.tenant_id or framework.tenantId,
            AssignmentAccessOptions(allow_revoked=True, allow_unfinalized=True),
        )
        if assignment_failure:
            return assignment_failure

        document = helpers.find_framework_document(framework, file_id)
        if not document:
            return route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DOCUMENT_NOT_FOUND"])

        actual_file_path = helpers.get_upload_file_path(document.fileUrl)
        if not actual_file_path or not os.path.exists(actual_file_path):
            return route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FILE_ON_DISK_NOT_FOUND"])

        mime = file_storage.PREVIEW_MIME_TYPES.get(str(document.fileType).lower(), "application/octet-stream")
        return FileResponse(
            actual_file_path,
            media_type=mime,
            filename=document.originalFileName,
            content_disposition_type="inline",
        )


# ─── GET /:frameworkId/files/:fileId/download ───────────────────────────────


@router.get("/{frameworkId}/files/{fileId}/download")
async def download_framework_file(
    framework_id: Annotated[str, Path(alias="frameworkId")],
    file_id: Annotated[str, Path(alias="fileId")],
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    logger.info("[DOWNLOAD-FILE] Download request | framework_id=%s | file_id=%s", framework_id, file_id)
    async with session_scope() as session:
        framework = await session.get(DeploymentFramework, str(framework_id))
        if not framework or not helpers.find_framework_document(framework, file_id):
            return route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])

        assignment_failure = await assigned_framework_error(
            session,
            framework,
            ctx.tenant_id or framework.tenantId,
            AssignmentAccessOptions(allow_revoked=True, allow_unfinalized=True),
        )
        if assignment_failure:
            return assignment_failure

        document = helpers.find_framework_document(framework, file_id)
        if not document:
            return route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DOCUMENT_NOT_FOUND"])

        actual_file_path = helpers.get_upload_file_path(document.fileUrl)
        if not actual_file_path or not os.path.exists(actual_file_path):
            return route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FILE_ON_DISK_NOT_FOUND"])

        mime = file_storage.PREVIEW_MIME_TYPES.get(str(document.fileType).lower(), "application/octet-stream")
        return FileResponse(
            actual_file_path,
            media_type=mime,
            filename=document.originalFileName,
            content_disposition_type="attachment",
        )


# ─── DELETE /:frameworkId/packages/:packageVersion ──────────────────────────


@router.delete("/{frameworkId}/packages/{packageVersion}")
async def delete_deployment_framework_package(
    framework_id: Annotated[str, Path(alias="frameworkId")],
    package_version: Annotated[str, Path(alias="packageVersion")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    background_tasks: BackgroundTasks,
    request: Request,
):
    logger.info(
        "[DELETE-PACKAGE] Delete request | framework_id=%s | package_version=%s | user_id=%s",
        framework_id,
        package_version,
        ctx.user.id,
    )
    tenant_id = ctx.tenant_id

    async with session_scope() as session:
        framework = (
            await session.execute(
                select(DeploymentFramework).where(
                    DeploymentFramework.id == str(framework_id),
                    DeploymentFramework.tenantId == tenant_id,
                )
            )
        ).scalar_one_or_none()
        if not framework:
            return route_helpers.not_found(_RESOURCE_DEPLOYMENT_FRAMEWORK)
        assignment_failure = await assigned_framework_error(
            session,
            framework,
            tenant_id,
            AssignmentAccessOptions(allow_revoked=True, allow_unfinalized=True, for_write=True),
        )
        if assignment_failure:
            return assignment_failure

        packages = coerce_packages(framework.packages)
        package_index = next((i for i, p in enumerate(packages) if p.packageVersion == package_version), -1)
        if package_index == -1:
            return route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_NOT_FOUND"])

        package_to_delete = packages[package_index]
        if is_package_locked_for_review(package_to_delete):
            return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_LOCKED_FOR_REVIEW"], 403)

        if len(packages) == 1:
            return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["CANNOT_DELETE_ONLY_PACKAGE"], 400)

        is_deleting_current = package_to_delete.packageVersion == framework.currentPackageVersion

        route_helpers.delete_unreferenced_package_files(packages, package_index, package_to_delete)

        packages.pop(package_index)

        if is_deleting_current:
            latest_package = helpers.get_latest_package(packages)
            if latest_package:
                framework.currentPackageVersion = latest_package.packageVersion

        analyses = list(
            (
                await session.execute(
                    select(DeploymentComplianceAnalysis).where(
                        DeploymentComplianceAnalysis.deploymentFrameworkId == str(framework_id),
                        DeploymentComplianceAnalysis.packageVersion == package_version,
                    )
                )
            )
            .scalars()
            .all()
        )
        await delete_compliance_results_for_parents(session, analyses)
        await session.execute(
            delete(DeploymentComplianceAnalysis).where(
                DeploymentComplianceAnalysis.deploymentFrameworkId == str(framework_id),
                DeploymentComplianceAnalysis.packageVersion == package_version,
            )
        )

        framework.packages = dump_packages(packages)
        framework.updatedAt = route_helpers.utcnow()

        if ctx.tenant_id:
            await notify_org_admins(
                session,
                background_tasks,
                request,
                ctx.tenant_id,
                NotificationContent(
                    event_type="deployment.package_deleted",
                    title="Deployment Framework Package Deleted",
                    message=f"{ctx.user.name} deleted package {package_version} from framework {framework.frameworkName}.",
                    target_path=f"/deployment-frameworks/{framework_id}",
                    entity_id=str(framework_id),
                ),
            )

        return success(
            {"currentPackageVersion": framework.currentPackageVersion},
            msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_DELETED_SUCCESS"],
        )


# ─── GET /:id/packages/:packageVersion/report ───────────────────────────────


@router.get("/{id}/packages/{packageVersion}/report")
async def download_deployment_framework_report(
    item_id: Annotated[str, Path(alias="id")],
    package_version: Annotated[str, Path(alias="packageVersion")],
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    logger.info(
        "[DOWNLOAD-REPORT] Report download request | id=%s | package_version=%s | user_id=%s",
        item_id,
        package_version,
        ctx.user.id,
    )
    user = ctx.user
    async with session_scope() as session:
        stmt = select(DeploymentFramework).where(DeploymentFramework.id == str(item_id))
        if user.role not in (ROLE_GLOBAL_EXPERT, ROLE_ORG_EXPERT):
            stmt = stmt.where(DeploymentFramework.tenantId == ctx.tenant_id)

        framework = (await session.execute(stmt)).scalar_one_or_none()
        if not framework:
            return route_helpers.not_found(_RESOURCE_DEPLOYMENT_FRAMEWORK)

        assignment_failure = await assigned_framework_error(
            session,
            framework,
            ctx.tenant_id or framework.tenantId,
            AssignmentAccessOptions(allow_revoked=True),
        )
        if assignment_failure:
            return assignment_failure

        packages = coerce_packages(framework.packages)
        found_package = next((p for p in packages if p.packageVersion == package_version), None)
        if not found_package:
            return route_helpers.not_found(_RESOURCE_PACKAGE_VERSION)

        maps = await data_formatter.hydrate_maps(session, [framework])
        validation_error = control_helpers.validate_report_statuses(found_package, maps)
        if validation_error:
            return validation_error

        package_dict = data_formatter.format_package(found_package, maps, exclude_details=False)
        pdf_bytes = generate_deployment_framework_report_pdf(framework, package_dict)  # type: ignore
        filename = (
            f"{re.sub(r'[^a-zA-Z0-9]', '_', framework.frameworkName or 'framework')}_"  # type: ignore
            f"{package_version.replace('.', '_')}_report.pdf"
        )

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )


# ─── POST /:id/request-review ───────────────────────────────────────────────


async def _load_writable_package(session, item_id: str, package_version: str, ctx: RequestContext):
    framework = (
        await session.execute(
            select(DeploymentFramework).where(
                DeploymentFramework.id == str(item_id),
                DeploymentFramework.tenantId == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not framework:
        return None, None, None, route_helpers.not_found(_RESOURCE_DEPLOYMENT_FRAMEWORK)
    if assignment_failure := await assigned_framework_error(
        session, framework, ctx.tenant_id, AssignmentAccessOptions(for_write=True, user=ctx.user)
    ):
        return None, None, None, assignment_failure
    packages = coerce_packages(framework.packages)
    found_package = next((p for p in packages if p.packageVersion == package_version), None)
    if not found_package:
        return None, None, None, route_helpers.not_found(_RESOURCE_PACKAGE_VERSION)
    return framework, packages, found_package, None


@router.post("/{id}/request-review")
async def request_expert_review(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    body: Annotated[dict[str, Any], Body(...)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    package_version = body.get("packageVersion")
    logger.info(
        "[REQUEST-REVIEW] Review request | id=%s | user_id=%s | package_version=%s | expert_id=%s",
        item_id,
        ctx.user.id,
        package_version,
        body.get("expertId"),
    )
    if ctx.user.role != ROLE_ORG_AUDITOR:
        return forbidden(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["ONLY_INTERNAL_AUDITORS_REQUEST_REVIEW"])
    if not package_version:
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_VERSION_REQUIRED"], 400)

    async with session_scope() as session:
        framework, packages, found_package, failure = await _load_writable_package(
            session, item_id, package_version, ctx
        )
        if failure:
            return failure
        if found_package.expertReview and found_package.expertReview.status not in ("pending", "requested"):
            return error(FRAMEWORK_MESSAGES["REVIEW_ALREADY_REQUESTED"], 400)
        expert_user, expert_error = await workflow_helpers.resolve_valid_review_expert(
            session, str(framework.assignedFrameworkId or ""), ctx.tenant_id
        )
        if expert_error:
            return expert_error

        now = route_helpers.utcnow()
        existing_history = list(getattr(found_package.expertReview, "history", None) or [])
        existing_history.append(
            {
                "action": "submitted_for_review",
                "actorId": str(ctx.user.id),
                "actorRole": ctx.user.role,
                "expertId": str(expert_user.id),
                "expertName": expert_user.name,
                "timestamp": now.isoformat(),
                "packageVersion": package_version,
            }
        )
        found_package.expertReview = ExpertReview(
            status="requested",
            assignedExpert=expert_user.id,
            requestedBy=str(ctx.user.id),
            requestedAt=now,
            reviewedAt=None,
            comments=None,
            history=existing_history,
        )
        found_package.type = "in-review"
        framework.packages = dump_packages(packages)
        framework.updatedAt = now
        await workflow_helpers.record_review_request_workflow(
            session, framework, package_version, expert_user, ctx
        )
        await workflow_helpers.notify_review_request(
            session,
            workflow_helpers.ReviewRequestNotification(
                notification_context=workflow_helpers.ReviewNotificationContext(
                    background_tasks=background_tasks,
                    request=request,
                ),
                tenant_id=ctx.tenant_id or "",
                user_name=ctx.user.name,
                expert_user=expert_user,
                package=workflow_helpers.ReviewPackageContext(
                    package_version=package_version,
                    framework_id=str(item_id),
                    framework_name=framework.frameworkName,
                ),
            ),
        )
        return success(
            workflow_helpers.format_expert_review_response(
                framework_id=str(framework.id),
                package_version=package_version,
                found_package=found_package,
                expert_user=expert_user,
            ),
            FRAMEWORK_MESSAGES["REVIEW_REQUESTED"],
        )


# ─── PATCH /:id/packages/:packageVersion/review ─────────────────────────────


@router.patch("/{id}/packages/{packageVersion}/review")
async def review_deployment_package(
    item_id: Annotated[str, Path(alias="id")],
    package_version: Annotated[str, Path(alias="packageVersion")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    body: Annotated[dict[str, Any], Body(...)],
    request_context: Annotated[ReviewRequestDependencies, Depends()],
):
    action = body.get("action")
    comments = body.get("comments")
    logger.info(
        "[REVIEW-PACKAGE] Review action | id=%s | package_version=%s | action=%s | user_id=%s",
        item_id,
        package_version,
        action,
        ctx.user.id,
    )
    if ctx.user.role != ROLE_ORG_EXPERT:
        return forbidden(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["ONLY_INTERNAL_EXPERTS_REVIEW_PACKAGES"])

    async with session_scope() as session:
        framework, packages, found_package, failure = await _load_writable_package(
            session, item_id, package_version, ctx
        )
        if failure:
            return failure
        if validation_failure := route_helpers.validate_package_review_prerequisites(
            found_package, str(ctx.user.id), comments, action=str(action)
        ):
            return validation_failure

        requested_by_user_id = (
            str(found_package.expertReview.requestedBy)
            if found_package.expertReview and found_package.expertReview.requestedBy
            else None
        )
        review_remarks = str(comments).strip() if comments else None
        route_helpers.apply_package_review_action(
            route_helpers.PackageReviewAction(
                action=str(action),
                package=found_package,
                comments=review_remarks,
                actor_id=str(ctx.user.id),
                actor_role=ctx.user.role,
                actor_name=ctx.user.name,
            ),
        )
        framework.packages = dump_packages(packages)
        framework.updatedAt = route_helpers.utcnow()

        await complete_workflow_tasks(
            session,
            dedupe_key=f"deploy:{framework.id}:{package_version}:review",
            completed_by_user_id=str(ctx.user.id),
        )
        if action == "approve":
            await workflow_helpers.record_package_approval_workflow(
                session, framework, package_version, review_remarks, ctx
            )
        else:
            await workflow_helpers.record_package_return_workflow(
                session,
                workflow_helpers.PackageReturnWorkflow(
                    framework=framework,
                    package_version=package_version,
                    review_remarks=review_remarks,
                    requested_by_user_id=requested_by_user_id,
                    context=ctx,
                ),
            )
        await workflow_helpers.notify_review_outcome(
            session,
            workflow_helpers.ReviewOutcomeNotification(
                notification_context=workflow_helpers.ReviewNotificationContext(
                    background_tasks=request_context.background_tasks,
                    request=request_context.request,
                ),
                tenant_id=ctx.tenant_id or "",
                user_name=ctx.user.name,
                action=str(action),
                package=workflow_helpers.ReviewPackageContext(
                    package_version=package_version,
                    framework_id=str(item_id),
                    framework_name=framework.frameworkName,
                ),
                requested_by_user_id=requested_by_user_id,
                comments=review_remarks,
            ),
        )
        return success(
            {
                "frameworkId": str(framework.id),
                "packageVersion": package_version,
                "type": found_package.type,
                "status": found_package.status,
                "expertReview": {
                    "status": found_package.expertReview.status,
                    "reviewedAt": found_package.expertReview.reviewedAt,
                    "comments": found_package.expertReview.comments,
                },
            },
            (
                FRAMEWORK_MESSAGES["FRAMEWORK_APPROVED"]
                if action == "approve"
                else FRAMEWORK_MESSAGES["FRAMEWORK_RETURNED"]
            ),
        )


# ─── PATCH /:id/packages/:packageVersion/deploy ─────────────────────────────


@router.patch("/{id}/packages/{packageVersion}/deploy")
async def deploy_deployment_package(
    item_id: Annotated[str, Path(alias="id")],
    package_version: Annotated[str, Path(alias="packageVersion")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    logger.info(
        "[DEPLOY-PACKAGE] Deploy action | id=%s | package_version=%s | user_id=%s",
        item_id,
        package_version,
        ctx.user.id,
    )
    if ctx.user.role != ROLE_ORG_ADMIN:
        return forbidden(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["ONLY_INTERNAL_AUDITORS_DEPLOY_PACKAGES"])

    async with session_scope() as session:
        framework, packages, found_package, failure = await _load_writable_package(
            session, item_id, package_version, ctx
        )
        if failure:
            return failure
        if not found_package.expertReview or found_package.expertReview.status != "approved":
            return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_MUST_BE_APPROVED"], 400)
        if found_package.status == "live":
            return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_ALREADY_LIVE"], 400)

        workflow_helpers.supersede_live_packages(packages, package_version)
        found_package.type = "deployed"
        found_package.status = "live"
        found_package.updatedAt = route_helpers.utcnow()
        framework.currentPackageVersion = package_version

        if found_package.mergeDocument:
            await control_helpers.approve_deployment_points(session, found_package.mergeDocument)

        framework.packages = dump_packages(packages)
        framework.updatedAt = route_helpers.utcnow()
        await workflow_helpers.record_deploy_workflow_and_notify(
            session,
            workflow_helpers.DeploymentActivation(
                background_tasks=background_tasks,
                request=request,
                framework=framework,
                package_version=package_version,
                context=ctx,
            ),
        )
        return success(
            {
                "frameworkId": str(framework.id),
                "packageVersion": package_version,
                "type": found_package.type,
                "status": found_package.status,
            },
            msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_DEPLOYED_SUCCESS"],
        )


# ─── POST /:id/packegeVersion/:packegeVersion/add-comparison-review-remark ──


def _validate_remark_record(record: Any, not_found_key: str, comment: Any):
    if not record:
        return route_helpers.not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES[not_found_key])
    return route_helpers.validate_remark(comment)


async def _load_remark_record(
    session,
    item_id: str,
    package_version: str,
    ctx: RequestContext,
    target_spec: tuple[str, Any, str, str, Any],
):
    if ctx.user.role != ROLE_ORG_EXPERT:
        return None, forbidden(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["ONLY_INTERNAL_EXPERTS_ADD_REMARKS"])
    framework, found_package, package_error = await route_helpers.get_open_expert_review_package(
        session, item_id, ctx.tenant_id, package_version, str(ctx.user.id)
    )
    if package_error or found_package is None or framework is None:
        return None, package_error or route_helpers.not_found(_RESOURCE_PACKAGE_VERSION)
    if not (ref_id := getattr(found_package, target_spec[0], None)):
        return None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES[target_spec[2]], 400)
    record = await session.get(target_spec[1], str(ref_id))
    if validation_error := _validate_remark_record(record, target_spec[3], target_spec[4]):
        return None, validation_error
    return record, None


@router.post("/{id}/packegeVersion/{packegeVersion}/add-comparison-review-remark")
async def add_review_remark(
    item_id: Annotated[str, Path(alias="id")],
    package_version: Annotated[str, Path(alias="packegeVersion")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    body: Annotated[dict[str, Any], Body(...)],
):
    comment = body.get("comment")
    logger.info(
        "[ADD-COMPARISON-REMARK] Adding comparison remark | id=%s | package_version=%s | user_id=%s | assigned_control_id=%s",
        item_id,
        package_version,
        ctx.user.id,
        body.get("assignedControlId"),
    )
    async with session_scope() as session:
        package_comparison, failure = await _load_remark_record(
            session,
            item_id,
            package_version,
            ctx,
            (
                "comparison",
                PackageComparison,
                "COMPARISON_NOT_COMPLETED_FOR_PACKAGE",
                "PACKAGE_COMPARISON_DATA_NOT_FOUND",
                comment,
            ),
        )
        if failure:
            return failure
        comp = dict(package_comparison.comparison or {})
        results = list(comp.get("comparison_result") or [])
        if not control_helpers.update_comparison_review_remark(
            results,
            str(body.get("assignedControlId")),
            str(body.get("deploymentControlId")),
            route_helpers.normalized_remark(comment),
        ):
            return route_helpers.not_found(
                msg.DEPLOYMENT_FRAMEWORK_MESSAGES["CONTROL_ALIGNMENT_NOT_FOUND_COMPARISON"]
            )
        comp["comparison_result"] = results
        package_comparison.comparison = comp
        flag_modified(package_comparison, "comparison")
        return success(
            {"reviewComment": comment}, msg.DEPLOYMENT_FRAMEWORK_MESSAGES["REVIEW_REMARK_ADDED_SUCCESS"]
        )


@router.post("/{id}/packegeVersion/{packegeVersion}/add-gap-review-remark")
async def add_gap_review_remark(
    item_id: Annotated[str, Path(alias="id")],
    package_version: Annotated[str, Path(alias="packegeVersion")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    body: Annotated[dict[str, Any], Body(...)],
):
    comment = body.get("comment")
    logger.info(
        "[ADD-GAP-REMARK] Adding gap analysis remark | id=%s | package_version=%s | user_id=%s | assigned_control_id=%s",
        item_id,
        package_version,
        ctx.user.id,
        body.get("assignedControlId"),
    )
    async with session_scope() as session:
        package_gap_analysis, failure = await _load_remark_record(
            session,
            item_id,
            package_version,
            ctx,
            (
                "gapAnalysis",
                PackageGapAnalysis,
                "GAP_ANALYSIS_NOT_COMPLETED_FOR_PACKAGE",
                "PACKAGE_GAP_ANALYSIS_DATA_NOT_FOUND",
                comment,
            ),
        )
        if failure:
            return failure
        gap = dict(package_gap_analysis.gapAnalysis or {})
        results = list(gap.get("deployment_gap_results") or [])
        if not helpers.update_gap_review_comment(
            results,
            helpers.GapPointReference(
                assigned_control_id=body.get("assignedControlId"),  # type: ignore
                assigned_point_id=body.get("assignedPointId"),
                deployment_control_id=body.get("deploymentControlId"),  # type: ignore
                deployment_point_id=body.get("deploymentPointId"),
            ),
            comment,
        ):
            return route_helpers.not_found(
                msg.DEPLOYMENT_FRAMEWORK_MESSAGES["POINT_ALIGNMENT_NOT_FOUND_GAP_ANALYSIS"]
            )
        gap["deployment_gap_results"] = results
        package_gap_analysis.gapAnalysis = gap
        flag_modified(package_gap_analysis, "gapAnalysis")
        return success(
            {"reviewComment": comment}, msg.DEPLOYMENT_FRAMEWORK_MESSAGES["GAP_REMARK_ADDED_SUCCESS"]
        )


# ─── Document Controls CRUD ──────────────────────────────────────────────────


def _append_control_to_extraction(
    extraction: Any, ai_data: dict[str, Any], control_data: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    controls_dict = ai_data.get("controls") or {}
    controls_data = controls_dict.get("controls_data") or []
    target_section, section_id = control_helpers.get_or_create_section(
        controls_data, control_data.get("sectionId")
    )
    if "controls" not in target_section:
        target_section["controls"] = []
    formatted_points = control_helpers.format_deployment_points(control_data.get("deployment_points", []))
    new_control_id = control_data.get("id") or control_helpers.generate_control_id(
        section_id, target_section.get("controls", [])
    )
    new_control = {
        "id": new_control_id,
        "name": control_data.get("name", "New Control"),
        "description": control_data.get("description", ""),
        "deployment_points": formatted_points,
    }
    target_section["controls"].append(new_control)
    controls_dict["total_sections"] = len(controls_data)
    controls_dict["total_controls"] = sum(len(s.get("controls", [])) for s in controls_data)
    controls_dict["controls_data"] = controls_data
    ai_data["controls"] = controls_dict
    extraction.aiExtraction = ai_data
    flag_modified(extraction, "aiExtraction")
    return section_id, new_control


@router.post("/{id}/packages/{packageVersion}/files/{fileId}/controls")
async def add_document_control(
    item_id: Annotated[str, Path(alias="id")],
    package_version: Annotated[str, Path(alias="packageVersion")],
    file_id: Annotated[str, Path(alias="fileId")],
    control_data: dict[str, Any],
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    async with session_scope() as session:
        extraction, ai_data, failure = await route_helpers.load_document_control_context(
            session,
            route_helpers.DocumentControlRequest(
                framework_id=item_id,
                package_version=package_version,
                file_id=file_id,
                tenant_id=ctx.tenant_id or "",
                user=ctx.user,
            ),
        )
        if failure:
            return failure
        section_id, new_control = _append_control_to_extraction(extraction, ai_data, control_data)
        return success(
            {"sectionId": section_id, "control": new_control},
            msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DOCUMENT_CONTROL_ADDED_SUCCESS"],
        )


@router.put("/{id}/packages/{packageVersion}/files/{fileId}/controls/{controlId}")
async def update_document_control(
    path: Annotated[DocumentControlPath, Depends()],
    control_data: dict[str, Any],
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    tenant_id = ctx.tenant_id

    async with session_scope() as session:
        extraction, ai_data, failure = await route_helpers.load_document_control_context(
            session,
            route_helpers.DocumentControlRequest(
                framework_id=path.item_id,
                package_version=path.package_version,
                file_id=path.file_id,
                tenant_id=tenant_id or "",
                user=ctx.user,
            ),
        )
        if failure:
            return failure
        controls_dict = ai_data.get("controls") or {}
        controls_data = controls_dict.get("controls_data") or []

        # Find control
        found_control = control_helpers.find_control_in_sections(controls_data, path.control_id)
        if found_control is None:
            return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DOCUMENT_CONTROL_NOT_FOUND"], 404)

        # Update control properties
        found_control["name"] = control_data.get("name", found_control.get("name"))
        found_control["description"] = control_data.get("description", found_control.get("description"))
        if "weightage" in control_data:
            found_control["weightage"] = control_data.get("weightage")

        # Update deployment points
        raw_points = control_data.get("deployment_points", found_control.get("deployment_points", []))
        max_dp = control_helpers.get_max_dp_number(raw_points)
        formatted_points = control_helpers.format_deployment_points(raw_points, max_dp)
        found_control["deployment_points"] = formatted_points

        # Save changes
        controls_dict["controls_data"] = controls_data
        ai_data["controls"] = controls_dict

        extraction.aiExtraction = ai_data
        flag_modified(extraction, "aiExtraction")

        return success(
            {"control": found_control},
            msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DOCUMENT_CONTROL_UPDATED_SUCCESS"],
        )


@router.delete("/{id}/packages/{packageVersion}/files/{fileId}/controls/{controlId}")
async def delete_document_control(
    item_id: Annotated[str, Path(alias="id")],
    package_version: Annotated[str, Path(alias="packageVersion")],
    file_id: Annotated[str, Path(alias="fileId")],
    control_id: Annotated[str, Path(alias="controlId")],
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    tenant_id = ctx.tenant_id

    async with session_scope() as session:
        extraction, ai_data, failure = await route_helpers.load_document_control_context(
            session,
            route_helpers.DocumentControlRequest(
                framework_id=item_id,
                package_version=package_version,
                file_id=file_id,
                tenant_id=tenant_id or "",
                user=ctx.user,
            ),
        )
        if failure:
            return failure
        controls_dict = ai_data.get("controls") or {}
        controls_data = controls_dict.get("controls_data") or []

        # Find and delete control
        if not control_helpers.find_and_remove_control(controls_data, control_id):
            return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DOCUMENT_CONTROL_NOT_FOUND"], 404)

        # Update and save
        controls_dict["total_controls"] = sum(len(s.get("controls", [])) for s in controls_data)
        controls_dict["controls_data"] = controls_data
        ai_data["controls"] = controls_dict

        extraction.aiExtraction = ai_data
        flag_modified(extraction, "aiExtraction")

        return success(None, msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DOCUMENT_CONTROL_DELETED_SUCCESS"])
