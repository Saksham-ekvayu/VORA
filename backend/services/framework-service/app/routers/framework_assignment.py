"""Port of framework-assignment routes embedded in deployment-framework.routes.js
+ src/controllers/framework-assignment.controller.js."""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Path, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.database import session_scope
from vora_shared.messages import format_message
from vora_shared.models import (
    DeploymentFramework,
    FrameworkAssignment,
)
from vora_shared.notifications import NotificationContent, notify_org_admins, schedule_notification
from vora_shared.responses import error, paginated, success
from vora_shared.roles import (
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_SUPERADMIN,
)
from vora_shared.security import RequestContext, get_context
from vora_shared.workflow import (
    cancel_workflow_tasks,
    complete_workflow_tasks,
    reassign_workflow_tasks,
    record_workflow_event,
    upsert_workflow_task,
)

from app.helpers import framework_access_helper as access_helper
from app.helpers import framework_assignment_controls_helper as controls_helper
from app.helpers import framework_assignment_helper as helper
from app.helpers import framework_assignment_lifecycle_helper as lifecycle_helper
from app.helpers import framework_assignment_read_helper as read_helper
from app.helpers import framework_assignment_workflow_helper as workflow_helper
from app.helpers import org_framework_specialist as org_framework_specialist_helper
from app.helpers.framework_evidence_setup_helper import sync_evidence_setup_tasks
from app.helpers.reports import framework_assignment_report as report_helper
from app.schemas.framework import (
    AssignAuditorBody,
    AssignExpertBody,
    AssignFrameworkToOrganizationBody,
    AssignItAdminBody,
    AssignOrgFrameworkSpecialistBody,
    RenewSubscriptionBody,
)

logger = logging.getLogger("framework_assignment_router")

router = APIRouter(tags=["framework-assignment"])


class FrameworkAssignmentListQuery(BaseModel):
    search: str | None = None
    assignment_status: str | None = Field(default=None, alias="assignmentStatus")
    subscription_status: str | None = Field(default=None, alias="subscriptionStatus")
    finalization_status: str | None = Field(default=None, alias="finalizationStatus")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    page: int | None = None
    limit: int = 10
    sort_by: str | None = Field(default=None, alias="sortBy")
    sort_order: str | None = Field(default=None, alias="sortOrder")


# ─── GET /assignments ────────────────────────────────────────────────────────


@router.get("/assignments")
async def get_all_framework_assignments(
    ctx: Annotated[RequestContext, Depends(get_context)],
    query: Annotated[FrameworkAssignmentListQuery, Query()],
):
    failure = access_helper.require_assignment_viewer(ctx)
    if failure:
        return failure

    tenant_id = query.tenant_id if ctx.user.role == ROLE_SUPERADMIN and query.tenant_id else ctx.tenant_id
    async with session_scope() as session:
        result, invalid_field = await read_helper.list_assignments(
            session,
            read_helper.AssignmentListOptions(
                filters=read_helper.AssignmentFilterOptions(
                    tenant_id=tenant_id,
                    assignment_status=query.assignment_status,
                    finalization_status=query.finalization_status,
                    subscription_status=query.subscription_status,
                ),
                pagination=read_helper.AssignmentPaginationOptions(
                    page=query.page,
                    limit=query.limit,
                    sort_by=query.sort_by,
                    sort_order=query.sort_order,
                ),
                search=query.search,
                assigned_auditor_id=(
                    str(ctx.user.id) if ctx.user.role in (ROLE_ORG_AUDITOR, ROLE_ORG_EXPERT) else None
                ),
                user_role=ctx.user.role,
            ),
        )
    if invalid_field == "assignmentStatus":
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["INVALID_ASSIGNMENT_STATUS_FILTER"], 400)
    if invalid_field == "finalizationStatus":
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["INVALID_FINALIZATION_STATUS_FILTER"], 400)
    if invalid_field == "subscriptionStatus":
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["INVALID_SUBSCRIPTION_STATUS_FILTER"], 400)
    data, pagination, message = result
    return paginated(data, pagination, message)


@router.get("/assignments/deployment-options")
async def get_deployment_assignment_options(
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    failure = access_helper.require_deployment_assignment_picker(ctx)
    if failure:
        return failure
    async with session_scope() as session:
        options, message = await read_helper.deployment_assignment_options(
            session,
            ctx.tenant_id,
            user_id=str(ctx.user.id) if ctx.user.role == access_helper.ROLE_ORG_AUDITOR else None,
            user_role=ctx.user.role,
        )
    return success(options, message)


# ─── GET /assignments/:id ────────────────────────────────────────────────────


@router.get("/assignments/{id}")
async def get_framework_assignment_by_id(
    item_id: Annotated[str, Path(alias="id")], ctx: Annotated[RequestContext, Depends(get_context)]
):
    failure = access_helper.require_assignment_viewer(ctx)
    if failure:
        return failure
    async with session_scope() as session:
        formatted, failure = await read_helper.assignment_detail(session, item_id, ctx)
        if failure:
            return failure
    return success(
        formatted,
        format_message(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNED_FRAMEWORKS_RETRIEVED"], status="Assigned"),
    )


# ─── GET /assignments/:id/report ────────────────────────────────────────────


@router.get("/assignments/{id}/report")
async def download_framework_assignment_report(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    failure = access_helper.require_assignment_viewer(ctx)
    if failure:
        return failure
    async with session_scope() as session:
        pdf_bytes, filename, failure = await report_helper.prepare_assignment_report(session, item_id, ctx)
    if failure:
        return failure
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.patch("/assignments/{id}/auditor")
async def update_framework_assignment_auditor(
    item_id: Annotated[str, Path(alias="id")],
    body: AssignAuditorBody,
    ctx: Annotated[RequestContext, Depends(get_context)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    failure = access_helper.require_assignment_auditor_manager(ctx)
    if failure:
        return failure
    if ctx.tenant_id is None:
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["TENANT_CONTEXT_REQUIRED"], 403)
    async with session_scope() as session:
        res, assignment_info = await workflow_helper.update_assignment_auditor(
            session, item_id, body.auditorId, body.reason or "", ctx
        )
        if ctx.tenant_id and assignment_info:
            fw_name = assignment_info.get("name") or "framework"
            fw_version = f" ({assignment_info.get('version')})" if assignment_info.get("version") else ""
            framework_title = f"{fw_name}{fw_version}"
            next_auditor_id = assignment_info.get("nextAuditorId")
            if next_auditor_id:
                await complete_workflow_tasks(
                    session,
                    dedupe_key=f"asgn:{item_id}:roles",
                    completed_by_user_id=str(ctx.user.id),
                )
                await reassign_workflow_tasks(
                    session,
                    assignment_id=item_id,
                    assigned_role=ROLE_ORG_AUDITOR,
                    new_user_id=str(next_auditor_id),
                )
                await upsert_workflow_task(
                    session,
                    task_type="assessment_finalisation",
                    title=f"Complete Control Applicability & Assessment — {framework_title}",
                    description="Mark applicable controls and finalize assessment before package preparation.",
                    assigned_role=ROLE_ORG_AUDITOR,
                    assigned_user_id=str(next_auditor_id),
                    requester_user_id=str(ctx.user.id),
                    requester_name=ctx.user.name,
                    requester_role=str(ctx.user.role),
                    tenant_id=ctx.tenant_id,
                    assignment_id=item_id,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    framework_name=fw_name,
                    framework_version=assignment_info.get("version"),
                    action_label="Open Assessment",
                    action_path=f"/assigned-frameworks/{item_id}",
                    dedupe_key=f"asgn:{item_id}:assessment",
                )
                await record_workflow_event(
                    session,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    assignment_id=item_id,
                    tenant_id=ctx.tenant_id,
                    event_type="framework.auditor_assigned",
                    stage="Org Assigned",
                    title=f"Primary Auditor Assigned — {framework_title}",
                    actor_user_id=str(ctx.user.id),
                    actor_name=ctx.user.name,
                    actor_role=str(ctx.user.role),
                    dedupe_key=f"evt:asgn-aud:{item_id}:{next_auditor_id}",
                    metadata={"frameworkName": fw_name},
                )

            await notify_org_admins(
                session,
                background_tasks,
                request,
                ctx.tenant_id,
                NotificationContent(
                    event_type="framework.auditor_assigned",
                    title="Auditor Assigned",
                    message=f"{ctx.user.name} assigned/updated auditor for {framework_title}.",
                    target_path=f"/assigned-frameworks/{item_id}",
                    entity_id=item_id,
                ),
                exclude_user_id=str(ctx.user.id),
            )

            if next_auditor_id and next_auditor_id != str(ctx.user.id):
                schedule_notification(
                    background_tasks,
                    request,
                    next_auditor_id,
                    NotificationContent(
                        event_type="framework.auditor_assigned",
                        title="Framework Assigned to You",
                        message=f"{ctx.user.name} assigned framework {framework_title} to you.",
                        target_path=f"/assigned-frameworks/{item_id}",
                        entity_id=item_id,
                    ),
                    tenant_id=ctx.tenant_id,
                )
        return res


@router.patch("/assignments/{id}/expert")
async def update_framework_assignment_expert(
    item_id: Annotated[str, Path(alias="id")],
    body: AssignExpertBody,
    ctx: Annotated[RequestContext, Depends(get_context)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    failure = access_helper.require_assignment_auditor_manager(ctx)
    if failure:
        return failure
    if ctx.tenant_id is None:
        return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["TENANT_CONTEXT_REQUIRED"], 403)
    async with session_scope() as session:
        res, assignment_info = await workflow_helper.update_assignment_expert(
            session, item_id, body.expertId, body.reason or "", ctx
        )
        if getattr(res, "status_code", 200) < 400 and assignment_info and assignment_info.get("newExpertId"):
            await reassign_workflow_tasks(
                session,
                assignment_id=item_id,
                assigned_role=ROLE_ORG_EXPERT,
                new_user_id=str(assignment_info["newExpertId"]),
            )
            await record_workflow_event(
                session,
                entity_type="framework_assignment",
                entity_id=item_id,
                assignment_id=item_id,
                tenant_id=ctx.tenant_id,
                event_type="framework.expert_assigned",
                stage="Org Assigned",
                title=f"Primary Expert Assigned — {assignment_info['frameworkName']}",
                actor_user_id=str(ctx.user.id),
                actor_name=ctx.user.name,
                actor_role=str(ctx.user.role),
                dedupe_key=f"evt:asgn-exp:{item_id}:{assignment_info['newExpertId']}",
                metadata={"frameworkName": assignment_info["frameworkName"]},
            )
            if assignment_info.get("isPendingApproval"):
                message = (
                    f"{ctx.user.name} reassigned {assignment_info['frameworkName']} to you. "
                    "It is waiting for your final approval; you can review and update controls before approving."
                )
                title = "Framework Approval Reassigned to You"
            else:
                message = f"{ctx.user.name} assigned {assignment_info['frameworkName']} to you as the primary Expert."
                title = "Framework Assigned to You"
            schedule_notification(
                background_tasks,
                request,
                assignment_info["newExpertId"],
                NotificationContent(
                    event_type="framework.expert_assigned",
                    title=title,
                    message=message,
                    target_path=f"/assigned-frameworks/{item_id}",
                    entity_id=item_id,
                ),
                tenant_id=ctx.tenant_id,
            )
        return res


@router.patch("/assignments/{id}/it-admin")
async def update_framework_assignment_it_admin(
    item_id: Annotated[str, Path(alias="id")],
    body: AssignItAdminBody,
    ctx: Annotated[RequestContext, Depends(get_context)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    failure = access_helper.require_assignment_auditor_manager(ctx)
    if failure:
        return failure
    async with session_scope() as session:
        res, assignment_info = await workflow_helper.update_assignment_it_admin(
            session, item_id, body.itAdminId, body.reason, ctx
        )
        if getattr(res, "status_code", 200) < 400 and assignment_info:
            await sync_evidence_setup_tasks(session, item_id, ctx, request, background_tasks)
            fw_name = assignment_info.get("frameworkName") or "framework"
            fw_version = (
                f" ({assignment_info.get('frameworkVersion')})"
                if assignment_info.get("frameworkVersion")
                else ""
            )
            framework_title = f"{fw_name}{fw_version}"
            new_it_admin_id = assignment_info.get("newItAdminId")
            if new_it_admin_id:
                await record_workflow_event(
                    session,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    assignment_id=item_id,
                    tenant_id=ctx.tenant_id,
                    event_type="framework.it_admin_assigned",
                    stage="Org Assigned",
                    title=f"Primary Org IT Admin Assigned — {framework_title}",
                    actor_user_id=str(ctx.user.id),
                    actor_name=ctx.user.name,
                    actor_role=str(ctx.user.role),
                    dedupe_key=f"evt:asgn-itadmin:{item_id}:{new_it_admin_id}",
                    metadata={"frameworkName": fw_name},
                )
                if new_it_admin_id != str(ctx.user.id):
                    schedule_notification(
                        background_tasks,
                        request,
                        new_it_admin_id,
                        NotificationContent(
                            event_type="framework.it_admin_assigned",
                            title="Framework Assigned to You",
                            message=f"{ctx.user.name} assigned {framework_title} to you as the Primary Org IT Admin for Evidence Collector.",
                            target_path="/evidence-collector-monitoring",
                            entity_id=item_id,
                            dedupe_key=f"notif:it-admin-assigned:{item_id}:{new_it_admin_id}:{assignment_info.get('assignedAt', '')}",
                        ),
                        tenant_id=ctx.tenant_id,
                    )
        return res


@router.patch("/assignments/{id}/org-framework-specialist")
async def update_framework_assignment_org_framework_specialist(
    item_id: Annotated[str, Path(alias="id")],
    body: AssignOrgFrameworkSpecialistBody,
    ctx: Annotated[RequestContext, Depends(get_context)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    failure = access_helper.require_assignment_auditor_manager(ctx)
    if failure:
        return failure
    async with session_scope() as session:
        res, assignment_info = (
            await org_framework_specialist_helper.update_assignment_org_framework_specialist(
                session, item_id, body.orgFrameworkSpecialistId, body.reason, ctx
            )
        )
        if getattr(res, "status_code", 200) < 400 and assignment_info:
            await sync_evidence_setup_tasks(session, item_id, ctx, request, background_tasks)
            fw_name = assignment_info.get("frameworkName") or "framework"
            fw_version = (
                f" ({assignment_info.get('frameworkVersion')})"
                if assignment_info.get("frameworkVersion")
                else ""
            )
            framework_title = f"{fw_name}{fw_version}"
            new_org_framework_specialist_id = assignment_info.get("newOrgFrameworkSpecialistId")
            if new_org_framework_specialist_id:
                await record_workflow_event(
                    session,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    assignment_id=item_id,
                    tenant_id=ctx.tenant_id,
                    event_type="framework.org_framework_specialist_assigned",
                    stage="Org Assigned",
                    title=f"Primary Org Framework Specialist Assigned — {framework_title}",
                    actor_user_id=str(ctx.user.id),
                    actor_name=ctx.user.name,
                    actor_role=str(ctx.user.role),
                    dedupe_key=f"evt:asgn-org-framework-specialist:{item_id}:{new_org_framework_specialist_id}",
                    metadata={"frameworkName": fw_name},
                )
                if new_org_framework_specialist_id != str(ctx.user.id):
                    schedule_notification(
                        background_tasks,
                        request,
                        new_org_framework_specialist_id,
                        NotificationContent(
                            event_type="framework.org_framework_specialist_assigned",
                            title="Framework Assigned to You",
                            message=f"{ctx.user.name} assigned {framework_title} to you as the Primary Org Framework Specialist for Compliance Dashboard & Reports.",
                            target_path="/compliance-dashboard",
                            entity_id=item_id,
                            dedupe_key=f"notif:specialist-assigned:{item_id}:{new_org_framework_specialist_id}:{assignment_info.get('assignedAt', '')}",
                        ),
                        tenant_id=ctx.tenant_id,
                    )
        return res


# ─── PATCH /assignments/:frameworkId/:organizationId/revoke ─────────────────────


@router.patch("/assignments/{frameworkId}/{organizationId}/revoke")
async def revoke_framework_assignment(
    framework_id: Annotated[str, Path(alias="frameworkId")],
    organization_id: Annotated[str, Path(alias="organizationId")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    async with session_scope() as session:
        res, tenant_id, assignment_id, fw_info = await workflow_helper.revoke_assignment(
            session, framework_id, organization_id, ctx
        )
        if tenant_id:
            if assignment_id:
                await cancel_workflow_tasks(
                    session,
                    assignment_id=assignment_id,
                    reason="Framework assignment revoked by Super Admin",
                )
                await record_workflow_event(
                    session,
                    entity_type="framework_assignment",
                    entity_id=assignment_id,
                    assignment_id=assignment_id,
                    framework_id=framework_id,
                    tenant_id=tenant_id,
                    event_type="framework.revoked_from_org",
                    stage="Org Assigned",
                    title="Assignment Revoked by Super Admin",
                    actor_user_id=str(ctx.user.id),
                    actor_name=ctx.user.name,
                    actor_role=str(ctx.user.role),
                    dedupe_key=f"evt:asgn-revoke:{assignment_id}",
                )
            framework_desc = (
                f"{fw_info['name']} (v{fw_info['version']})"
                if fw_info and fw_info.get("name") and fw_info.get("version")
                else "a framework assignment"
            )
            await notify_org_admins(
                session,
                background_tasks,
                request,
                tenant_id,
                NotificationContent(
                    event_type="framework.revoked_from_org",
                    title="Framework Revoked",
                    message=f"{ctx.user.name} revoked {framework_desc}.",
                    target_path=(
                        f"/assigned-frameworks/{assignment_id}" if assignment_id else "/assigned-frameworks"
                    ),
                    entity_id=framework_id,
                ),
            )
        return res


# ─── DELETE /assignments/:id ─────────────────────────────────────────────────────


@router.delete("/assignments/{id}")
async def delete_framework_assignment(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    logger.info("[DELETE-ASSIGNMENT] Request started | user_id=%s | assignment_id=%s", ctx.user.id, item_id)
    async with session_scope() as session:
        assignment = await session.get(FrameworkAssignment, item_id)
        if not assignment or assignment.isDeleted:
            logger.warning("[DELETE-ASSIGNMENT] Assignment not found | id=%s", item_id)
            return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ASSIGNMENT_NOT_FOUND"], 404)

        failure = access_helper.require_assignment_administrator(ctx, assignment.tenantId)
        if failure:
            return failure

        if assignment.status != "revoked":
            logger.warning(
                "[DELETE-ASSIGNMENT] Cannot delete active assignment | id=%s | status=%s",
                item_id,
                assignment.status,
            )
            return error(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["CANNOT_DELETE_ACTIVE_ASSIGNMENT"], 400)

        df_stmt = select(DeploymentFramework).where(
            DeploymentFramework.assignedFrameworkId == str(assignment.id),
            DeploymentFramework.isDeleted.is_(False),
        )
        df_res = await session.execute(df_stmt)
        linked_dfs = df_res.scalars().all()
        if linked_dfs:
            names = ", ".join({df.frameworkName for df in linked_dfs if df.frameworkName})
            reason_msg = f"{len(linked_dfs)} deployment framework(s) ({names})"
            user_friendly_msg = format_message(
                msg.FRAMEWORK_ASSIGNMENT_MESSAGES["CANNOT_DELETE_ASSIGNMENT_HAS_DEPENDENCIES"],
                reasons=reason_msg,
            )
            logger.warning(
                "[DELETE-ASSIGNMENT] Blocked due to dependencies | id=%s | reasons=%s", item_id, reason_msg
            )
            return error(user_friendly_msg, 400)

        await session.delete(assignment)
        logger.info("[DELETE-ASSIGNMENT] Assignment deleted | id=%s | user_id=%s", item_id, ctx.user.id)
        return success(
            {"id": item_id}, msg.FRAMEWORK_ASSIGNMENT_MESSAGES["FRAMEWORK_ASSIGNMENT_DELETED_SUCCESS"]
        )


# ─── Control CRUD


@router.post("/{id}/controls")
async def add_assigned_framework_control(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    body: Annotated[dict[str, Any], Body()],
):
    async with session_scope() as session:
        return await controls_helper.add_assigned_control(session, item_id, ctx, body)


@router.put("/{id}/controls/{control_id}")
async def update_assigned_framework_control(
    item_id: Annotated[str, Path(alias="id")],
    control_id: str,
    ctx: Annotated[RequestContext, Depends(get_context)],
    body: Annotated[dict[str, Any], Body()],
):
    async with session_scope() as session:
        return await controls_helper.update_assigned_control(session, item_id, control_id, ctx, body)


@router.delete("/{id}/controls/{control_id}")
async def delete_assigned_framework_control(
    item_id: Annotated[str, Path(alias="id")],
    control_id: str,
    ctx: Annotated[RequestContext, Depends(get_context)],
):
    async with session_scope() as session:
        return await controls_helper.delete_assigned_control(session, item_id, control_id, ctx)


@router.patch("/{id}/controls/{control_id}/weightage")
async def update_assigned_framework_control_weightage(
    item_id: Annotated[str, Path(alias="id")],
    control_id: str,
    ctx: Annotated[RequestContext, Depends(get_context)],
    body: Annotated[dict[str, Any], Body()],
):
    async with session_scope() as session:
        return await controls_helper.update_assigned_control_weightage(
            session, item_id, control_id, ctx, body.get("weightage")
        )


@router.patch("/{id}/controls/applicability")
async def update_control_applicability(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    body: Annotated[dict[str, Any], Body()],
):
    async with session_scope() as session:
        return await controls_helper.update_assigned_control_applicability(
            session, item_id, set(body.get("controlIds") or []), body.get("is_applicable"), ctx
        )


# ─── PATCH /assignments/:id/finalize ─────────────────────────────────────────


@router.patch("/assignments/{id}/finalize")
async def finalize_framework_assignment(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    async with session_scope() as session:
        res, finalization_info = await workflow_helper.finalize_assignment(session, item_id, ctx)
        if getattr(res, "status_code", 200) < 400 and ctx.tenant_id and finalization_info:
            framework_name = finalization_info.get("frameworkName") or "framework assignment"
            await complete_workflow_tasks(
                session,
                dedupe_key=f"asgn:{item_id}:assessment",
                completed_by_user_id=str(ctx.user.id),
            )
            if finalization_info.get("action") == "pending_expert_approval":
                await upsert_workflow_task(
                    session,
                    task_type="assessment_finalisation_review",
                    item_type="request",
                    title=f"Approve Assessment Finalisation — {framework_name}",
                    description=f"{ctx.user.name} submitted assessment controls for Expert finalisation approval.",
                    assigned_role=ROLE_ORG_EXPERT,
                    assigned_user_id=str(finalization_info["expertId"]),
                    requester_user_id=str(ctx.user.id),
                    requester_name=ctx.user.name,
                    requester_role=str(ctx.user.role),
                    tenant_id=ctx.tenant_id,
                    assignment_id=item_id,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    framework_name=framework_name,
                    priority="high",
                    action_label="Review Assessment",
                    action_path=f"/assigned-frameworks/{item_id}",
                    dedupe_key=f"asgn:{item_id}:assessment_review",
                )
                await record_workflow_event(
                    session,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    assignment_id=item_id,
                    tenant_id=ctx.tenant_id,
                    event_type="framework.finalization_approval_requested",
                    stage="Assessment",
                    title="Assessment Submitted for Expert Finalisation",
                    actor_user_id=str(ctx.user.id),
                    actor_name=ctx.user.name,
                    actor_role=str(ctx.user.role),
                    dedupe_key=f"evt:asgn-fin-req:{item_id}",
                    metadata={"frameworkName": framework_name},
                )
                schedule_notification(
                    background_tasks,
                    request,
                    finalization_info["expertId"],
                    NotificationContent(
                        event_type="framework.finalization_approval_requested",
                        title="Framework Approval Requested",
                        message=f"{ctx.user.name} submitted {framework_name} for your final approval.",
                        target_path=f"/assigned-frameworks/{item_id}",
                        entity_id=item_id,
                    ),
                    tenant_id=ctx.tenant_id,
                )
                await notify_org_admins(
                    session,
                    background_tasks,
                    request,
                    ctx.tenant_id,
                    NotificationContent(
                        event_type="framework.finalization_approval_requested",
                        title="Expert Approval Pending",
                        message=f"{framework_name} was submitted to its assigned Expert for final approval.",
                        target_path=f"/assigned-frameworks/{item_id}",
                        entity_id=item_id,
                    ),
                    exclude_user_id=str(ctx.user.id),
                )
            else:
                await upsert_workflow_task(
                    session,
                    task_type="deployment_document_upload",
                    title=f"Upload Deployment Framework Document — {framework_name}",
                    description="Framework assessment is finalized. Upload deployment document(s) to start extraction, merge, and gap analysis.",
                    assigned_role=ROLE_ORG_AUDITOR,
                    assigned_user_id=str(ctx.user.id),
                    requester_user_id=str(ctx.user.id),
                    requester_name=ctx.user.name,
                    requester_role=str(ctx.user.role),
                    tenant_id=ctx.tenant_id,
                    assignment_id=item_id,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    framework_name=framework_name,
                    priority="high",
                    action_label="Upload Deployment Document",
                    action_path="/deployment-frameworks",
                    dedupe_key=f"asgn:{item_id}:deploy_upload",
                )
                await record_workflow_event(
                    session,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    assignment_id=item_id,
                    tenant_id=ctx.tenant_id,
                    event_type="framework.org_finalized",
                    stage="Assessment",
                    title="Assessment Finalized by Auditor",
                    actor_user_id=str(ctx.user.id),
                    actor_name=ctx.user.name,
                    actor_role=str(ctx.user.role),
                    dedupe_key=f"evt:asgn-fin:{item_id}",
                    metadata={"frameworkName": framework_name},
                )
                await notify_org_admins(
                    session,
                    background_tasks,
                    request,
                    ctx.tenant_id,
                    NotificationContent(
                        event_type="framework.org_finalized",
                        title="Framework Finalized",
                        message=f"{ctx.user.name} finalized framework assignment controls for {framework_name}.",
                        target_path=f"/assigned-frameworks/{item_id}",
                        entity_id=item_id,
                    ),
                    exclude_user_id=str(ctx.user.id),
                )
        return res


@router.patch("/assignments/{id}/approve-finalization")
async def approve_framework_assignment_finalization(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[RequestContext, Depends(get_context)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    async with session_scope() as session:
        res, finalization_info = await workflow_helper.approve_assignment_finalization(session, item_id, ctx)
        if getattr(res, "status_code", 200) < 400 and ctx.tenant_id and finalization_info:
            await complete_workflow_tasks(
                session,
                dedupe_key=f"asgn:{item_id}:assessment_review",
                completed_by_user_id=str(ctx.user.id),
            )
            fw_name_approved = finalization_info.get("frameworkName") or "framework assignment"
            action = finalization_info.get("action")
            
            if action == "pending_auditor_approval":
                # Expert approved, now waiting for Auditor
                auditor_id = finalization_info.get("auditorId")
                await upsert_workflow_task(
                    session,
                    task_type="assessment_finalisation_review",
                    item_type="request",
                    title=f"Final Approve Assessment — {fw_name_approved}",
                    description=f"{ctx.user.name} (Expert) approved. Awaiting Auditor final approval.",
                    assigned_role=ROLE_ORG_AUDITOR,
                    assigned_user_id=str(auditor_id),
                    requester_user_id=str(ctx.user.id),
                    requester_name=ctx.user.name,
                    requester_role=str(ctx.user.role),
                    tenant_id=ctx.tenant_id,
                    assignment_id=item_id,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    framework_name=fw_name_approved,
                    priority="high",
                    action_label="Final Approve Assessment",
                    action_path=f"/assigned-frameworks/{item_id}",
                    dedupe_key=f"asgn:{item_id}:auditor_review",
                )
                await record_workflow_event(
                    session,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    assignment_id=item_id,
                    tenant_id=ctx.tenant_id,
                    event_type="framework.finalization_expert_approved",
                    stage="Assessment",
                    title="Assessment Approved by Expert",
                    actor_user_id=str(ctx.user.id),
                    actor_name=ctx.user.name,
                    actor_role=str(ctx.user.role),
                    dedupe_key=f"evt:asgn-fin-exp-app:{item_id}",
                    metadata={"frameworkName": fw_name_approved},
                )
                if auditor_id:
                    schedule_notification(
                        background_tasks,
                        request,
                        auditor_id,
                        NotificationContent(
                            event_type="framework.finalization_expert_approved",
                            title="Awaiting Your Final Approval",
                            message=f"Expert has approved {fw_name_approved}. Your final approval is required.",
                            target_path=f"/assigned-frameworks/{item_id}",
                            entity_id=item_id,
                        ),
                        tenant_id=ctx.tenant_id,
                    )
            elif action == "approved":
                # Fully approved - finalization complete
                auditor_id_approved = finalization_info.get("auditorId")
                await upsert_workflow_task(
                    session,
                    task_type="deployment_document_upload",
                    title=f"Upload Deployment Framework Document — {fw_name_approved}",
                    description="Framework assessment is finalized. Upload deployment document(s) to start extraction, merge, and gap analysis.",
                    assigned_role=ROLE_ORG_AUDITOR,
                    assigned_user_id=str(auditor_id_approved) if auditor_id_approved else None,
                    requester_user_id=str(ctx.user.id),
                    requester_name=ctx.user.name,
                    requester_role=str(ctx.user.role),
                    tenant_id=ctx.tenant_id,
                    assignment_id=item_id,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    framework_name=fw_name_approved,
                    priority="high",
                    action_label="Upload Deployment Document",
                    action_path="/deployment-frameworks",
                    dedupe_key=f"asgn:{item_id}:deploy_upload",
                )
                await record_workflow_event(
                    session,
                    entity_type="framework_assignment",
                    entity_id=item_id,
                    assignment_id=item_id,
                    tenant_id=ctx.tenant_id,
                    event_type="framework.finalization_approved",
                    stage="Assessment",
                    title="Assessment Finalisation Approved",
                    actor_user_id=str(ctx.user.id),
                    actor_name=ctx.user.name,
                    actor_role=str(ctx.user.role),
                    dedupe_key=f"evt:asgn-fin-app:{item_id}",
                    metadata={"frameworkName": fw_name_approved},
                )
                await notify_org_admins(
                    session,
                    background_tasks,
                    request,
                    ctx.tenant_id,
                    NotificationContent(
                        event_type="framework.org_finalized",
                        title="Framework Finalized",
                        message=f"{ctx.user.name} approved and finalized {fw_name_approved}.",
                        target_path=f"/assigned-frameworks/{item_id}",
                        entity_id=item_id,
                    ),
                    exclude_user_id=str(ctx.user.id),
                )
                auditor_id = finalization_info.get("auditorId")
                if auditor_id and auditor_id != str(ctx.user.id):
                    schedule_notification(
                        background_tasks,
                        request,
                        auditor_id,
                        NotificationContent(
                            event_type="framework.finalization_approved",
                            title="Framework Finalized",
                            message=f"{ctx.user.name} approved and finalized {fw_name_approved}.",
                            target_path=f"/assigned-frameworks/{item_id}",
                            entity_id=item_id,
                        ),
                        tenant_id=ctx.tenant_id,
                    )
        return res


@router.patch("/assignments/{id}/renew-subscription")
async def renew_framework_assignment_subscription(
    item_id: Annotated[str, Path(alias="id")],
    body: RenewSubscriptionBody,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    failure = access_helper.require_framework_manager(ctx.user)
    if failure:
        return failure
    async with session_scope() as session:
        res, info = await lifecycle_helper.renew_assignment_subscription(
            session, item_id, body, ctx.user, helper.now()
        )
        if info:
            await complete_workflow_tasks(
                session,
                assignment_id=info["assignmentId"],
                task_type="subscription_renewal",
                completed_by_user_id=str(ctx.user.id),
            )
            await complete_workflow_tasks(
                session,
                assignment_id=info["assignmentId"],
                task_type="subscription_expired_notice",
                completed_by_user_id=str(ctx.user.id),
            )
            await record_workflow_event(
                session,
                entity_type="framework_assignment",
                entity_id=info["assignmentId"],
                assignment_id=info["assignmentId"],
                tenant_id=info["tenantId"],
                event_type="framework.subscription_renewed",
                stage="Org Assigned",
                title="Subscription Renewed by Super Admin",
                actor_user_id=str(ctx.user.id),
                actor_name=ctx.user.name,
                actor_role=str(ctx.user.role),
                dedupe_key=f"evt:asgn-renew:{info['assignmentId']}:{helper.now().isoformat()}",
                metadata={"frameworkName": info.get("frameworkName", "")},
            )
            fw_title = (
                f"{info['frameworkName']} ({info['frameworkVersion']})"
                if info.get("frameworkVersion")
                else info.get("frameworkName", "framework")
            )
            await notify_org_admins(
                session,
                background_tasks,
                request,
                info["tenantId"],
                NotificationContent(
                    event_type="framework.subscription_renewed",
                    title="Subscription Renewed",
                    message=f"Superadmin renewed the subscription for {fw_title}.",
                    target_path=f"/assigned-frameworks/{info['assignmentId']}",
                    entity_id=info["assignmentId"],
                ),
            )
        return res


# ─── Assignment ───────────────────────────────────────────────────────────────


@router.post("/assign-framework-to-organization")
async def assign_framework_to_organization(
    body: AssignFrameworkToOrganizationBody,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    user = ctx.user
    if not body.organizationId or not body.tenantId or not body.frameworkIds:
        return error(msg.FRAMEWORK_MESSAGES["ORGANIZATIONID_TENANTID_AND_FRAMEWORKIDS_NON"], 400)
    failure = access_helper.require_assignment_administrator(ctx, body.tenantId)
    if failure:
        return failure
    async with session_scope() as session:
        res, first_assignment_id, assigned_fws = await workflow_helper.assign_frameworks(
            session, body, user, helper.now()
        )
        message_text = lifecycle_helper.format_assigned_frameworks_message(
            assigned_fws, len(body.frameworkIds)
        )
        if first_assignment_id:
            await lifecycle_helper.record_assignment_workflow_items(
                session, body, user, first_assignment_id, assigned_fws
            )

        target_path = (
            f"/assigned-frameworks/{first_assignment_id}" if first_assignment_id else "/assigned-frameworks"
        )
        await notify_org_admins(
            session,
            background_tasks,
            request,
            body.tenantId,
            NotificationContent(
                event_type="framework.assigned_to_org",
                title="Framework Assigned",
                message=message_text,
                target_path=target_path,
                entity_id=body.frameworkIds[0] if body.frameworkIds else body.organizationId,
            ),
        )
        return res
