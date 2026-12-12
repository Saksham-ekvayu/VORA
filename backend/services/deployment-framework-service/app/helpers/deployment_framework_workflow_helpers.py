"""Workflow, notification, and evidence-setup helpers for deployment frameworks."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from fastapi import BackgroundTasks, Request
from sqlalchemy import select
from vora_shared.messages import FRAMEWORK_MESSAGES
from vora_shared.models import (
    DeploymentFramework,
    EndpointDevice,
    FrameworkAssignmentMembership,
    WorkflowTask,
)
from vora_shared.models.workflow import ACTIVE_WORKFLOW_TASK_STATUSES
from vora_shared.notifications import NotificationContent, notify_org_admins, schedule_notification
from vora_shared.responses import error, not_found
from vora_shared.roles import (
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_ORG_IT_ADMIN,
)
from vora_shared.security import RequestContext
from vora_shared.workflow import (
    complete_workflow_tasks,
    record_workflow_event,
    transition_task_status,
    upsert_workflow_task,
)

from app.helpers.assignment_access import resolve_assigned_expert

logger = logging.getLogger(__name__)
_EVIDENCE_OPERATOR_ROLES = {
    "primary_it_admin": ROLE_ORG_IT_ADMIN,
    "primary_specialist": ROLE_ORG_FRAMEWORK_SPECIALIST,
}


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class ReviewNotificationContext:
    background_tasks: BackgroundTasks
    request: Request


@dataclass(frozen=True)
class ReviewPackageContext:
    package_version: str
    framework_id: str
    framework_name: str


@dataclass(frozen=True)
class ReviewRequestNotification:
    notification_context: ReviewNotificationContext
    tenant_id: str | None
    user_name: str
    expert_user: Any
    package: ReviewPackageContext


@dataclass(frozen=True)
class ReviewOutcomeNotification:
    notification_context: ReviewNotificationContext
    tenant_id: str | None
    user_name: str
    action: str
    package: ReviewPackageContext
    requested_by_user_id: str | None
    comments: str | None = None


@dataclass(frozen=True)
class DeploymentMemberNotification:
    background_tasks: BackgroundTasks
    request: Request
    framework: DeploymentFramework
    tenant_id: str | None
    event_type: str
    title: str
    message: str


@dataclass(frozen=True)
class PackageReturnWorkflow:
    framework: DeploymentFramework
    package_version: str
    review_remarks: str | None
    requested_by_user_id: str | None
    context: RequestContext


@dataclass(frozen=True)
class DeploymentActivation:
    background_tasks: BackgroundTasks
    request: Request
    framework: DeploymentFramework
    package_version: str
    context: RequestContext


async def notify_review_request(
    session: Any,
    notification: ReviewRequestNotification,
) -> None:
    if not notification.tenant_id:
        return

    package = notification.package
    delivery = notification.notification_context
    expert_email_text = f" ({notification.expert_user.email})" if notification.expert_user.email else ""
    await notify_org_admins(
        session,
        delivery.background_tasks,
        delivery.request,
        notification.tenant_id,
        NotificationContent(
            event_type="deployment.review_requested",
            title="Deployment Review Requested",
            message=f"{notification.user_name} requested expert review from "
            f"{notification.expert_user.name}{expert_email_text} for package "
            f"{package.package_version} in {package.framework_name}.",
            target_path=f"/deployment-frameworks/{package.framework_id}",
            entity_id=str(package.framework_id),
        ),
    )
    schedule_notification(
        delivery.background_tasks,
        delivery.request,
        str(notification.expert_user.id),
        NotificationContent(
            event_type="deployment.review_assigned",
            title="Review Assigned",
            message=f"{notification.user_name} requested you to review package "
            f"{package.package_version} in {package.framework_name}.",
            target_path=f"/requested-deployment-frameworks/{package.framework_id}"
            f"/deployment-package-analysis?package-version={package.package_version}",
            entity_id=str(package.framework_id),
        ),
        tenant_id=notification.tenant_id,
    )


async def notify_review_outcome(
    session: Any,
    notification: ReviewOutcomeNotification,
) -> None:
    if not notification.tenant_id:
        return

    package = notification.package
    delivery = notification.notification_context
    action_label = "Approved" if notification.action == "approve" else "Returned"
    comment_snippet = f' Remark: "{notification.comments}"' if notification.comments else ""

    await notify_org_admins(
        session,
        delivery.background_tasks,
        delivery.request,
        notification.tenant_id,
        NotificationContent(
            event_type="deployment.review_submitted",
            title=f"Deployment Package {action_label}",
            message=f"{notification.user_name} {notification.action}d package "
            f"{package.package_version} in {package.framework_name}.{comment_snippet}",
            target_path=f"/deployment-frameworks/{package.framework_id}",
            entity_id=str(package.framework_id),
        ),
    )
    if notification.requested_by_user_id:
        schedule_notification(
            delivery.background_tasks,
            delivery.request,
            notification.requested_by_user_id,
            NotificationContent(
                event_type="deployment.review_completed",
                title=f"Deployment Package {action_label}",
                message=f"{notification.user_name} {notification.action}d package "
                f"{package.package_version} in {package.framework_name}.{comment_snippet}",
                target_path=f"/deployment-frameworks/{package.framework_id}",
                entity_id=str(package.framework_id),
            ),
            tenant_id=notification.tenant_id,
        )


def format_expert_review_response(
    framework_id: str,
    package_version: str,
    found_package: Any,
    expert_user: Any,
) -> dict[str, Any]:
    return {
        "frameworkId": framework_id,
        "packageVersion": package_version,
        "expertReview": {
            "status": found_package.expertReview.status,
            "assignedExpert": {
                "id": str(expert_user.id) if expert_user and getattr(expert_user, "id", None) else None,
                "name": expert_user.name,
                "email": expert_user.email,
                "role": expert_user.role,
                "avatar": expert_user.avatar,
            },
            "requestedAt": found_package.expertReview.requestedAt,
        },
    }


async def notify_assigned_deployment_members(
    session,
    notification: DeploymentMemberNotification,
) -> None:
    """Notify active primary members for a deployment framework."""
    framework = notification.framework
    if not framework.assignedFrameworkId or not notification.tenant_id:
        return
    stmt = select(FrameworkAssignmentMembership).where(
        FrameworkAssignmentMembership.assignmentId == str(framework.assignedFrameworkId),
        FrameworkAssignmentMembership.tenantId == str(notification.tenant_id),
        FrameworkAssignmentMembership.status == "active",
        FrameworkAssignmentMembership.membershipType.in_(
            ("primary_auditor", "primary_expert", "primary_it_admin", "primary_specialist")
        ),
    )
    memberships = (await session.execute(stmt)).scalars().all()
    notified_ids: set[str] = set()
    for membership in memberships:
        uid = str(membership.userId)
        if not uid or uid in notified_ids:
            continue
        notified_ids.add(uid)
        target_paths = {
            "primary_expert": f"/requested-deployment-frameworks/{framework.id}",
            "primary_it_admin": "/evidence-collector-monitoring",
            "primary_specialist": "/evidence-collector-monitoring",
        }
        target_path = target_paths.get(membership.membershipType, f"/deployment-frameworks/{framework.id}")
        schedule_notification(
            notification.background_tasks,
            notification.request,
            uid,
            NotificationContent(
                event_type=notification.event_type,
                title=notification.title,
                message=notification.message,
                target_path=target_path,
                entity_id=str(framework.id),
                dedupe_key=f"notif:{notification.event_type}:{framework.id}:{uid}",
            ),
            tenant_id=notification.tenant_id,
        )


async def record_upload_workflow(
    session,
    deployment_framework: DeploymentFramework,
    version: str,
    ctx: RequestContext,
) -> None:
    """Complete upload task and record package preparation task/event."""
    user_id = str(ctx.user.id)
    if deployment_framework.assignedFrameworkId:
        await complete_workflow_tasks(
            session,
            dedupe_key=f"asgn:{deployment_framework.assignedFrameworkId}:deploy_upload",
            completed_by_user_id=user_id,
        )
    await upsert_workflow_task(
        session,
        task_type="package_preparation",
        title=f"Prepare & Submit Deployment Package — {deployment_framework.frameworkName} ({version})",
        description="Complete extraction, merge, and gap analysis, then explicitly submit for Expert review.",
        assigned_role=ROLE_ORG_AUDITOR,
        assigned_user_id=user_id,
        requester_user_id=user_id,
        requester_name=ctx.user.name,
        requester_role=str(ctx.user.role),
        tenant_id=ctx.tenant_id,
        assignment_id=str(deployment_framework.assignedFrameworkId or ""),
        framework_id=str(deployment_framework.frameworkId or ""),
        entity_type="deployment_framework",
        entity_id=str(deployment_framework.id),
        framework_name=deployment_framework.frameworkName,
        framework_version=version,
        action_label="Open Deployment Package",
        action_path=f"/deployment-frameworks/{deployment_framework.id}",
        dedupe_key=f"deploy:{deployment_framework.id}:{version}:prep",
    )
    await record_workflow_event(
        session,
        entity_type="deployment_framework",
        entity_id=str(deployment_framework.id),
        assignment_id=str(deployment_framework.assignedFrameworkId or ""),
        framework_id=str(deployment_framework.frameworkId or ""),
        tenant_id=ctx.tenant_id,
        event_type="deployment.uploaded",
        stage="Package Prep",
        title=f"Deployment Package {version} Uploaded",
        actor_user_id=user_id,
        actor_name=ctx.user.name,
        actor_role=str(ctx.user.role),
        version=version,
        dedupe_key=f"evt:deploy-upload:{deployment_framework.id}:{version}",
        metadata={"frameworkName": deployment_framework.frameworkName},
    )


async def resolve_valid_review_expert(session, assigned_framework_id: str, tenant_id: str | None):
    """Resolve active assigned Org Expert or return an error response."""
    expert_user, expert_code = await resolve_assigned_expert(session, assigned_framework_id, tenant_id or "")
    if expert_code == "NO_ASSIGNED_EXPERT":
        return None, error(
            "No Org Expert is assigned to this framework yet. Please ask your Organization Administrator to assign an Org Expert before submitting for review.",
            400,
        )
    if expert_code == "ASSIGNED_EXPERT_INACTIVE":
        return None, error(
            "The assigned Org Expert is currently inactive. Please ask your Organization Administrator to assign an active Org Expert.",
            400,
        )
    if not expert_user:
        return None, not_found(FRAMEWORK_MESSAGES["EXPERT_NOT_FOUND"])
    return expert_user, None


async def record_review_request_workflow(
    session,
    framework: DeploymentFramework,
    package_version: str,
    expert_user,
    ctx: RequestContext,
) -> None:
    """Complete prep/returned tasks and create review task/event for Org Expert."""
    user_id = str(ctx.user.id)
    await complete_workflow_tasks(
        session,
        dedupe_key=f"deploy:{framework.id}:{package_version}:prep",
        completed_by_user_id=user_id,
    )
    await complete_workflow_tasks(
        session,
        assignment_id=str(framework.assignedFrameworkId or ""),
        task_type="package_returned",
        completed_by_user_id=user_id,
    )
    await upsert_workflow_task(
        session,
        task_type="package_review",
        item_type="request",
        title=f"Review Submitted Package — {framework.frameworkName} ({package_version})",
        description=f"{ctx.user.name} submitted {package_version} for formal Expert review.",
        assigned_role=ROLE_ORG_EXPERT,
        assigned_user_id=str(expert_user.id),
        requester_user_id=user_id,
        requester_name=ctx.user.name,
        requester_role=str(ctx.user.role),
        tenant_id=ctx.tenant_id,
        assignment_id=str(framework.assignedFrameworkId or ""),
        framework_id=str(framework.frameworkId or ""),
        entity_type="deployment_framework",
        entity_id=str(framework.id),
        framework_name=framework.frameworkName,
        framework_version=framework.frameworkVersion,
        priority="high",
        action_label="Review Package",
        action_path="/requested-deployment-frameworks",
        dedupe_key=f"deploy:{framework.id}:{package_version}:review",
    )
    await record_workflow_event(
        session,
        entity_type="deployment_framework",
        entity_id=str(framework.id),
        assignment_id=str(framework.assignedFrameworkId or ""),
        framework_id=str(framework.frameworkId or ""),
        tenant_id=ctx.tenant_id,
        event_type="deployment.review_submitted",
        stage="Expert Review",
        title=f"Package {package_version} Submitted for Expert Review",
        actor_user_id=user_id,
        actor_name=ctx.user.name,
        actor_role=str(ctx.user.role),
        version=package_version,
        dedupe_key=f"evt:deploy-submit:{framework.id}:{package_version}",
        metadata={"frameworkName": framework.frameworkName},
    )


async def record_package_approval_workflow(
    session,
    framework: DeploymentFramework,
    package_version: str,
    review_remarks: str | None,
    ctx: RequestContext,
) -> None:
    """Create deploy-to-LIVE task and record package approval workflow event."""
    user_id = str(ctx.user.id)
    await upsert_workflow_task(
        session,
        task_type="deploy_live",
        title=f"Deploy Approved Package to LIVE — {framework.frameworkName} ({package_version})",
        description="Org Expert approved deployment package. Ready for Org Admin LIVE activation.",
        assigned_role=ROLE_ORG_ADMIN,
        requester_user_id=user_id,
        requester_name=ctx.user.name,
        requester_role=str(ctx.user.role),
        tenant_id=ctx.tenant_id,
        assignment_id=str(framework.assignedFrameworkId or ""),
        framework_id=str(framework.frameworkId or ""),
        entity_type="deployment_framework",
        entity_id=str(framework.id),
        framework_name=framework.frameworkName,
        framework_version=framework.frameworkVersion,
        priority="high",
        action_label="Deploy to LIVE",
        action_path=f"/deployment-frameworks/{framework.id}",
        dedupe_key=f"deploy:{framework.id}:{package_version}:live",
    )
    await record_workflow_event(
        session,
        entity_type="deployment_framework",
        entity_id=str(framework.id),
        assignment_id=str(framework.assignedFrameworkId or ""),
        framework_id=str(framework.frameworkId or ""),
        tenant_id=ctx.tenant_id,
        event_type="deployment.review_completed",
        stage="Approved",
        title=f"Package {package_version} Approved by Org Expert",
        actor_user_id=user_id,
        actor_name=ctx.user.name,
        actor_role=str(ctx.user.role),
        version=package_version,
        remarks=review_remarks,
        dedupe_key=f"evt:deploy-approve:{framework.id}:{package_version}",
        metadata={"frameworkName": framework.frameworkName},
    )


async def record_package_return_workflow(
    session,
    workflow: PackageReturnWorkflow,
) -> None:
    """Create returned-remarks task for auditor and record package return event."""
    framework = workflow.framework
    package_version = workflow.package_version
    review_remarks = workflow.review_remarks
    requested_by_user_id = workflow.requested_by_user_id
    ctx = workflow.context
    user_id = str(ctx.user.id)
    if requested_by_user_id:
        await upsert_workflow_task(
            session,
            task_type="package_returned",
            item_type="request",
            title=f"Address Returned Review Remarks — {framework.frameworkName} ({package_version})",
            description=review_remarks
            or "Org Expert returned package with remarks. Create next Minor/Major version and resubmit.",
            assigned_role=ROLE_ORG_AUDITOR,
            assigned_user_id=str(requested_by_user_id),
            requester_user_id=user_id,
            requester_name=ctx.user.name,
            requester_role=str(ctx.user.role),
            tenant_id=ctx.tenant_id,
            assignment_id=str(framework.assignedFrameworkId or ""),
            framework_id=str(framework.frameworkId or ""),
            entity_type="deployment_framework",
            entity_id=str(framework.id),
            framework_name=framework.frameworkName,
            framework_version=package_version,
            priority="high",
            action_label="Open Deployment Package",
            action_path=f"/deployment-frameworks/{framework.id}",
            dedupe_key=f"deploy:{framework.id}:{package_version}:returned",
        )
    await record_workflow_event(
        session,
        entity_type="deployment_framework",
        entity_id=str(framework.id),
        assignment_id=str(framework.assignedFrameworkId or ""),
        framework_id=str(framework.frameworkId or ""),
        tenant_id=ctx.tenant_id,
        event_type="deployment.review_returned",
        stage="Expert Review",
        title=f"Package {package_version} Returned for Correction",
        actor_user_id=user_id,
        actor_name=ctx.user.name,
        actor_role=str(ctx.user.role),
        version=package_version,
        remarks=review_remarks,
        dedupe_key=f"evt:deploy-return:{framework.id}:{package_version}",
        metadata={"frameworkName": framework.frameworkName},
    )


def supersede_live_packages(packages: list[Any], active_version: str) -> None:
    """Mark any previously live packages as superseded when a new version goes live."""
    now = utcnow()
    for pkg in packages:
        if pkg.status == "live" and pkg.packageVersion != active_version:
            pkg.status = "superseded"
            pkg.type = "archived"
            pkg.updatedAt = now


async def record_deploy_workflow_and_notify(
    session,
    activation: DeploymentActivation,
) -> None:
    """Complete deploy task, record live deployment event, and notify org admins and members."""
    background_tasks = activation.background_tasks
    request = activation.request
    framework = activation.framework
    package_version = activation.package_version
    ctx = activation.context
    await complete_workflow_tasks(
        session,
        dedupe_key=f"deploy:{framework.id}:{package_version}:live",
        completed_by_user_id=str(ctx.user.id),
    )
    await record_workflow_event(
        session,
        entity_type="deployment_framework",
        entity_id=str(framework.id),
        assignment_id=str(framework.assignedFrameworkId or ""),
        framework_id=str(framework.frameworkId or ""),
        tenant_id=ctx.tenant_id,
        event_type="deployment.deployed",
        stage="LIVE Deployed",
        title=f"Package {package_version} Deployed to LIVE",
        actor_user_id=str(ctx.user.id),
        actor_name=ctx.user.name,
        actor_role=str(ctx.user.role),
        version=package_version,
        dedupe_key=f"evt:deploy-live:{framework.id}:{package_version}",
        metadata={"frameworkName": framework.frameworkName},
    )

    if ctx.tenant_id:
        deploy_title = "Deployment Framework Deployed"
        deploy_message = f"{ctx.user.name} deployed framework {framework.frameworkName} (Package: {package_version}) to live."
        await notify_org_admins(
            session,
            background_tasks,
            request,
            ctx.tenant_id,
            NotificationContent(
                event_type="deployment.deployed",
                title=deploy_title,
                message=deploy_message,
                target_path=f"/deployment-frameworks/{framework.id}",
                entity_id=str(framework.id),
            ),
        )
        await notify_assigned_deployment_members(
            session,
            DeploymentMemberNotification(
                background_tasks=background_tasks,
                request=request,
                framework=framework,
                tenant_id=ctx.tenant_id,
                event_type="deployment.deployed",
                title=deploy_title,
                message=deploy_message,
            ),
        )
        await create_evidence_collector_setup_work(
            session,
            activation,
        )


async def create_evidence_collector_setup_work(
    session,
    activation: DeploymentActivation,
) -> None:
    """Create one framework/package setup task for each active evidence operator."""
    framework = activation.framework
    ctx = activation.context
    assignment_id = str(framework.assignedFrameworkId or "")
    if not assignment_id or not ctx.tenant_id:
        return
    memberships = await _load_active_evidence_operators(session, assignment_id, ctx.tenant_id)
    active_tasks, completed_tasks = await _load_evidence_setup_tasks(
        session, assignment_id, str(framework.id)
    )
    _cancel_superseded_evidence_setup_tasks(active_tasks, activation.package_version)
    if not memberships:
        return
    if _has_completed_evidence_setup(completed_tasks, activation.package_version):
        _cancel_completed_evidence_setup_tasks(active_tasks)
        return

    await _record_evidence_setup_required_event(session, activation, assignment_id)
    for membership in memberships:
        await _upsert_evidence_setup_task(session, activation, assignment_id, membership)


async def _load_active_evidence_operators(session, assignment_id: str, tenant_id: str) -> list[Any]:
    result = await session.execute(
        select(FrameworkAssignmentMembership).where(
            FrameworkAssignmentMembership.assignmentId == assignment_id,
            FrameworkAssignmentMembership.tenantId == tenant_id,
            FrameworkAssignmentMembership.status == "active",
            FrameworkAssignmentMembership.membershipType.in_(_EVIDENCE_OPERATOR_ROLES),
        )
    )
    return list(result.scalars().all())


async def _load_evidence_setup_tasks(
    session, assignment_id: str, deployment_framework_id: str
) -> tuple[list[Any], list[Any]]:
    active_result = await session.execute(
        select(WorkflowTask).where(
            WorkflowTask.assignmentId == assignment_id,
            WorkflowTask.taskType == "evidence_collector_setup",
            WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES),
        )
    )
    completed_result = await session.execute(
        select(WorkflowTask).where(
            WorkflowTask.assignmentId == assignment_id,
            WorkflowTask.entityType == "deployment_framework",
            WorkflowTask.entityId == deployment_framework_id,
            WorkflowTask.taskType == "evidence_collector_setup",
            WorkflowTask.status == "completed",
        )
    )
    return list(active_result.scalars().all()), list(completed_result.scalars().all())


def _cancel_superseded_evidence_setup_tasks(tasks: list[Any], package_version: str) -> None:
    for task in tasks:
        if (task.metadataJson or {}).get("packageVersion") != package_version:
            transition_task_status(task, "cancelled", reason="LIVE package was superseded")


def _has_completed_evidence_setup(tasks: list[Any], package_version: str) -> bool:
    return any((task.metadataJson or {}).get("packageVersion") == package_version for task in tasks)


def _cancel_completed_evidence_setup_tasks(tasks: list[Any]) -> None:
    for task in tasks:
        transition_task_status(task, "cancelled", reason="Evidence Collector setup is already complete")


async def _record_evidence_setup_required_event(
    session, activation: DeploymentActivation, assignment_id: str
) -> None:
    framework = activation.framework
    ctx = activation.context
    package_version = activation.package_version
    await record_workflow_event(
        session,
        entity_type="deployment_framework",
        entity_id=str(framework.id),
        assignment_id=assignment_id,
        framework_id=str(framework.frameworkId or ""),
        tenant_id=ctx.tenant_id,
        event_type="evidence_collector.setup_required",
        stage="Evidence Collector Setup",
        title=f"Evidence Collector Setup Required — {framework.frameworkName}",
        actor_user_id=str(ctx.user.id),
        actor_name=ctx.user.name,
        actor_role=str(ctx.user.role),
        version=package_version,
        description="A LIVE deployment package is ready for framework-specific Evidence Collector setup.",
        dedupe_key=f"evt:ec-setup-required:{assignment_id}:{framework.id}:{package_version}",
        metadata={"packageVersion": package_version, "deploymentFrameworkId": str(framework.id)},
    )


async def _upsert_evidence_setup_task(
    session,
    activation: DeploymentActivation,
    assignment_id: str,
    membership: FrameworkAssignmentMembership,
) -> None:
    framework = activation.framework
    package_version = activation.package_version
    ctx = activation.context
    role = _EVIDENCE_OPERATOR_ROLES[membership.membershipType]
    user_id = str(membership.userId)
    dedupe_key = f"ec-setup:{assignment_id}:{framework.id}:{package_version}:{role}"
    existing_task = await session.scalar(
        select(WorkflowTask).where(
            WorkflowTask.dedupeKey == dedupe_key,
            WorkflowTask.status.in_(ACTIVE_WORKFLOW_TASK_STATUSES),
        )
    )
    await upsert_workflow_task(
        session,
        task_type="evidence_collector_setup",
        title=f"Set Up Evidence Collector — {framework.frameworkName} ({package_version})",
        description="Configure the Evidence Collector for this LIVE framework package and verify its collection points and agents.",
        assigned_role=role,
        assigned_user_id=user_id,
        requester_user_id=str(ctx.user.id),
        requester_name=ctx.user.name,
        requester_role=str(ctx.user.role),
        tenant_id=ctx.tenant_id,
        assignment_id=assignment_id,
        framework_id=str(framework.frameworkId or ""),
        entity_type="deployment_framework",
        entity_id=str(framework.id),
        framework_name=framework.frameworkName,
        framework_version=framework.frameworkVersion,
        action_label="Open Evidence Collector Setup",
        action_path=f"/evidence-collector-setup?frameworkId={framework.id}",
        dedupe_key=dedupe_key,
        metadata={"packageVersion": package_version, "deploymentFrameworkId": str(framework.id)},
    )
    if not existing_task:
        schedule_notification(
            activation.background_tasks,
            activation.request,
            user_id,
            NotificationContent(
                event_type="evidence_collector.setup_required",
                title="Evidence Collector Setup Required",
                message=f"Package {package_version} for {framework.frameworkName} is LIVE and ready for Evidence Collector setup.",
                target_path=f"/evidence-collector-setup?frameworkId={framework.id}",
                entity_id=str(framework.id),
                dedupe_key=f"notif:ec-setup:{assignment_id}:{framework.id}:{package_version}:{role}:{user_id}",
            ),
            tenant_id=ctx.tenant_id,
        )


def _extract_merge_points(controls_data: list[Any]) -> list[dict[str, Any]]:
    points: list[dict[str, Any]] = []
    for section in controls_data:
        if not isinstance(section, dict):
            continue
        for control in section.get("controls") or []:
            if isinstance(control, dict):
                points.extend(p for p in (control.get("deployment_points") or []) if isinstance(p, dict))
    return points


async def _are_agents_ready(session, framework_id: str, points: list[dict[str, Any]]) -> bool:
    required_agents = {
        str(p.get("path") or "").strip()
        for p in points
        if str(p.get("source") or "").strip().lower() == "remote_agent"
    }
    if not required_agents:
        return True
    reporting = set(
        (
            await session.execute(
                select(EndpointDevice.hostname).where(
                    EndpointDevice.deployment_framework_id == framework_id,
                    EndpointDevice.last_checkin_at.is_not(None),
                )
            )
        )
        .scalars()
        .all()
    )
    return required_agents.issubset(reporting)


def _is_point_configured(point: dict[str, Any]) -> bool:
    return bool(str(point.get("source") or "").strip() and str(point.get("path") or "").strip())


async def _mark_evidence_setup_ready(
    session,
    framework: DeploymentFramework,
    package_merge: Any,
    package_version: str,
    ctx: RequestContext,
) -> None:
    assignment_id = str(framework.assignedFrameworkId or "")
    await complete_workflow_tasks(
        session,
        assignment_id=assignment_id,
        entity_type="deployment_framework",
        entity_id=str(framework.id),
        task_type="evidence_collector_setup",
        completed_by_user_id=str(ctx.user.id),
    )
    points_count = len(_extract_merge_points(list((package_merge.controls or {}).get("controls_data") or [])))
    await record_workflow_event(
        session,
        entity_type="deployment_framework",
        entity_id=str(framework.id),
        assignment_id=assignment_id,
        framework_id=str(framework.frameworkId or ""),
        tenant_id=str(framework.tenantId) if framework.tenantId else None,
        event_type="evidence_collector.setup_ready",
        stage="Evidence Collector Ready",
        title=f"Evidence Collector Setup Ready — {framework.frameworkName}",
        actor_user_id=str(ctx.user.id),
        actor_name=ctx.user.name,
        actor_role=str(ctx.user.role),
        version=str(framework.frameworkVersion or package_version),
        description=f"All {points_count} deployment points are configured for Evidence Collector.",
        dedupe_key=f"evt:ec-setup-ready:{package_merge.id}",
        metadata={"mergeId": str(package_merge.id), "packageVersion": package_version},
    )


async def sync_evidence_setup_completion(
    session,
    framework: DeploymentFramework,
    package_merge: Any,
    package_version: str,
    ctx: RequestContext,
) -> None:
    """Complete or advance evidence_collector_setup tasks after deployment points are saved."""
    assignment_id = str(framework.assignedFrameworkId or "")
    if not assignment_id:
        return

    points = _extract_merge_points(list((package_merge.controls or {}).get("controls_data") or []))
    configured_count = sum(1 for p in points if _is_point_configured(p))
    if not points or configured_count == 0:
        return

    if configured_count == len(points) and await _are_agents_ready(session, str(framework.id), points):
        await _mark_evidence_setup_ready(session, framework, package_merge, package_version, ctx)
        return

    active_tasks = (
        (
            await session.execute(
                select(WorkflowTask).where(
                    WorkflowTask.assignmentId == assignment_id,
                    WorkflowTask.entityType == "deployment_framework",
                    WorkflowTask.entityId == str(framework.id),
                    WorkflowTask.taskType == "evidence_collector_setup",
                    WorkflowTask.status == "pending",
                )
            )
        )
        .scalars()
        .all()
    )
    for task in active_tasks:
        transition_task_status(task, "in_progress", actor_user_id=str(ctx.user.id))
