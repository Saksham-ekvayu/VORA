"""Notification validation, query, and serialization helpers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import desc, select
from vora_shared.models import (
    DeploymentFramework,
    Framework,
    FrameworkAccess,
    FrameworkAssignment,
    FrameworkAssignmentMembership,
    FrameworkCategory,
    Notification,
    User,
)
from vora_shared.query_builder import apply_search_filter
from vora_shared.roles import (
    ROLE_GLOBAL_EXPERT,
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_ORG_IT_ADMIN,
    ROLE_SUPERADMIN,
)

NOTIFICATION_EVENT_ROLES: dict[str, tuple[str | tuple[str, ...] | None, str | tuple[str, ...]]] = {
    "framework_category.access.requested": (ROLE_GLOBAL_EXPERT, ROLE_SUPERADMIN),
    "framework_category.access.granted": (ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT),
    "framework_category.access.approved": (ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT),
    "framework_category.access.rejected": (ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT),
    "framework_category.access.revoked": (ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT),
    "framework_category.created": (None, ROLE_GLOBAL_EXPERT),
    "framework.uploaded": (ROLE_GLOBAL_EXPERT, ROLE_SUPERADMIN),
    "framework.updated": (ROLE_GLOBAL_EXPERT, ROLE_SUPERADMIN),
    "framework.finalized": (ROLE_GLOBAL_EXPERT, ROLE_SUPERADMIN),
    "user.logged_in": (None, ROLE_ORG_ADMIN),
    "org_user.created": (None, ROLE_ORG_ADMIN),
    "org_user.updated": (None, ROLE_ORG_ADMIN),
    "org_user.status_toggled": (None, ROLE_ORG_ADMIN),
    "org_user.deleted": (None, ROLE_ORG_ADMIN),
    "framework.assigned_to_org": (ROLE_SUPERADMIN, ROLE_ORG_ADMIN),
    "framework.revoked_from_org": (ROLE_SUPERADMIN, ROLE_ORG_ADMIN),
    "framework.auditor_assigned": (ROLE_ORG_ADMIN, (ROLE_ORG_ADMIN, ROLE_ORG_AUDITOR)),
    "framework.expert_assigned": (ROLE_ORG_ADMIN, ROLE_ORG_EXPERT),
    "framework.it_admin_assigned": (
        (ROLE_ORG_ADMIN, ROLE_ORG_AUDITOR),
        ROLE_ORG_IT_ADMIN,
    ),
    "framework.org_framework_specialist_assigned": (
        (ROLE_ORG_ADMIN, ROLE_ORG_AUDITOR),
        ROLE_ORG_FRAMEWORK_SPECIALIST,
    ),
    "evidence_collector.setup_required": (
        (ROLE_ORG_ADMIN, ROLE_ORG_AUDITOR, ROLE_ORG_EXPERT),
        (ROLE_ORG_IT_ADMIN, ROLE_ORG_FRAMEWORK_SPECIALIST),
    ),
    "framework.org_finalized": (None, ROLE_ORG_ADMIN),
    "framework.finalization_approval_requested": (
        ROLE_ORG_AUDITOR,
        (ROLE_ORG_EXPERT, ROLE_ORG_ADMIN),
    ),
    "framework.finalization_approved": (
        ROLE_ORG_EXPERT,
        (ROLE_ORG_AUDITOR, ROLE_ORG_ADMIN),
    ),
    "deployment.uploaded": (None, ROLE_ORG_ADMIN),
    "deployment.review_requested": (None, ROLE_ORG_ADMIN),
    "deployment.review_assigned": (ROLE_ORG_AUDITOR, ROLE_ORG_EXPERT),
    "deployment.review_submitted": (None, ROLE_ORG_ADMIN),
    "deployment.review_completed": (ROLE_ORG_EXPERT, ROLE_ORG_AUDITOR),
    "deployment.deployed": (
        None,
        (
            ROLE_ORG_ADMIN,
            ROLE_ORG_AUDITOR,
            ROLE_ORG_EXPERT,
            ROLE_ORG_IT_ADMIN,
            ROLE_ORG_FRAMEWORK_SPECIALIST,
        ),
    ),
    "deployment.patched": (None, ROLE_ORG_ADMIN),
    "deployment.package_deleted": (None, ROLE_ORG_ADMIN),
    "framework.subscription_renewed": (ROLE_SUPERADMIN, ROLE_ORG_ADMIN),
}

TENANT_SCOPED_EVENTS = {
    "user.logged_in",
    "org_user.created",
    "org_user.updated",
    "org_user.status_toggled",
    "org_user.deleted",
    "framework.assigned_to_org",
    "framework.revoked_from_org",
    "framework.auditor_assigned",
    "framework.expert_assigned",
    "framework.it_admin_assigned",
    "framework.org_framework_specialist_assigned",
    "evidence_collector.setup_required",
    "framework.org_finalized",
    "framework.finalization_approval_requested",
    "framework.finalization_approved",
    "deployment.uploaded",
    "deployment.review_requested",
    "deployment.review_assigned",
    "deployment.review_submitted",
    "deployment.review_completed",
    "deployment.deployed",
    "deployment.patched",
    "deployment.package_deleted",
    "framework.subscription_renewed",
}


class NotificationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipientUserId: str = Field(min_length=24, max_length=24)
    eventType: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=2000)
    targetPath: str | None = Field(default=None, max_length=500)
    entityId: str = Field(min_length=24, max_length=24)
    dedupeKey: str | None = Field(default=None, max_length=200)

    @field_validator("targetPath")
    @classmethod
    def validate_target_path(cls, value: str | None) -> str | None:
        if value is not None and (not value.startswith("/") or value.startswith("//")):
            raise ValueError("Target path must be an internal application path")
        return value


async def _validate_category_event(session, sender: User, body: NotificationCreate) -> tuple[str, int] | None:
    category = await session.get(FrameworkCategory, body.entityId)
    if not category or str(category.createdBy) != str(sender.id):
        return "Notification does not match a category created by the sender.", 403
    return None


async def _validate_framework_event(
    session, sender: User, body: NotificationCreate
) -> tuple[str, int] | None:
    framework = await session.get(Framework, body.entityId)
    if not framework:
        return "Notification does not match an existing framework.", 404
    actor_id = (
        (framework.approval or {}).get("by")
        if body.eventType == "framework.finalized"
        else str(framework.uploadedBy)
    )
    if actor_id != str(sender.id):
        return "Notification does not match a framework action performed by the sender.", 403
    return None


def _validate_tenant_event(sender: User, recipient: User, body: NotificationCreate) -> tuple[str, int] | None:
    if body.eventType == "user.logged_in" and str(sender.id) != body.entityId:
        return "Notification does not match the logged in user.", 403
    cross_tenant_events = {
        "framework.assigned_to_org",
        "framework.revoked_from_org",
        "framework.subscription_renewed",
    }
    if body.eventType not in cross_tenant_events and sender.tenantId != recipient.tenantId:
        return "Notification recipient must belong to the same organization.", 403
    return None


async def _validate_category_access_event(
    session, sender: User, recipient: User, body: NotificationCreate
) -> tuple[str, int] | None:
    expert_id = (
        str(sender.id) if body.eventType == "framework_category.access.requested" else str(recipient.id)
    )
    access = await session.scalar(
        select(FrameworkAccess).where(
            FrameworkAccess.expertId == expert_id,
            FrameworkAccess.frameworkCategoryId == body.entityId,
        )
    )
    if not access:
        return "Notification does not match a framework category access record.", 403

    status_map = {
        "framework_category.access.requested": "pending",
        "framework_category.access.granted": "approved",
        "framework_category.access.approved": "approved",
        "framework_category.access.rejected": "rejected",
        "framework_category.access.revoked": "revoked",
    }
    if access.status != status_map.get(body.eventType):
        return "Notification does not match the current access status.", 403

    actor_id = str(sender.id)
    action_metadata = {
        "framework_category.access.requested": None,
        "framework_category.access.granted": access.approval.get("approvedBy"),
        "framework_category.access.approved": access.approval.get("approvedBy"),
        "framework_category.access.rejected": access.rejection.get("rejectedBy"),
        "framework_category.access.revoked": access.revocation.get("revokedBy"),
    }
    expected_actor = None if body.eventType.endswith(".requested") else actor_id
    if action_metadata.get(body.eventType) != expected_actor:
        return "Notification does not match the actor recorded for this access change.", 403

    return None


async def _validate_expert_assignment_event(session, sender, recipient, body):
    assignment = await session.get(FrameworkAssignment, body.entityId)
    if not assignment or str(assignment.tenantId) != str(recipient.tenantId):
        return "Notification does not match an assignment in the recipient's organization.", 404
    membership = await session.scalar(
        select(FrameworkAssignmentMembership).where(
            FrameworkAssignmentMembership.assignmentId == str(assignment.id),
            FrameworkAssignmentMembership.tenantId == str(assignment.tenantId),
            FrameworkAssignmentMembership.membershipType == "primary_expert",
            FrameworkAssignmentMembership.status == "active",
            FrameworkAssignmentMembership.userId == str(recipient.id),
        )
    )
    if not membership:
        return "Notification recipient is not the assigned primary Expert.", 403
    history = assignment.assignmentHistory or []
    matching_change = any(
        isinstance(event, dict)
        and event.get("action") in {"expert_assigned", "expert_reassigned"}
        and str(event.get("by") or "") == str(sender.id)
        and str((event.get("details") or {}).get("newExpertId") or "") == str(recipient.id)
        for event in history
    )
    if not matching_change:
        return "Notification does not match a primary Expert assignment change.", 403
    return _validate_tenant_event(sender, recipient, body)


def _check_finalization_approval_request(finalization: dict, sender) -> tuple[str, int] | None:
    if finalization.get("approvalStatus") != "pending_expert_approval" or str(
        finalization.get("submittedBy") or ""
    ) != str(sender.id):
        return "Notification does not match a pending Expert approval request.", 403
    return None


def _check_finalization_approval_decision(finalization: dict, sender) -> tuple[str, int] | None:
    if finalization.get("approvalStatus") != "approved" or str(finalization.get("finalizedBy") or "") != str(
        sender.id
    ):
        return "Notification does not match an Expert approval decision.", 403
    return None


async def _load_primary_expert_membership(session, assignment, membership_user_id: str | None):
    membership_query = select(FrameworkAssignmentMembership).where(
        FrameworkAssignmentMembership.assignmentId == str(assignment.id),
        FrameworkAssignmentMembership.tenantId == str(assignment.tenantId),
        FrameworkAssignmentMembership.membershipType == "primary_expert",
        FrameworkAssignmentMembership.status == "active",
    )
    if membership_user_id:
        membership_query = membership_query.where(FrameworkAssignmentMembership.userId == membership_user_id)
    return await session.scalar(membership_query)


def _validate_finalization_recipient(recipient, membership, expected_user_id: str | None):
    if recipient.role == ROLE_ORG_EXPERT and str(recipient.id) != str(membership.userId):
        return "Notification recipient is not the assigned primary Expert.", 403
    if recipient.role == ROLE_ORG_AUDITOR and str(recipient.id) != expected_user_id:
        return "Notification recipient is not the assigned Auditor.", 403
    return None


async def _validate_assignment_finalization_event(session, sender, recipient, body):
    assignment = await session.get(FrameworkAssignment, body.entityId)
    if not assignment:
        return "Notification does not match an existing framework assignment.", 404
    finalization = assignment.finalization or {}
    if body.eventType == "framework.finalization_approval_requested":
        err = _check_finalization_approval_request(finalization, sender)
        if err:
            return err
        expected_user_id = None
        membership_user_id = str(recipient.id) if recipient.role == ROLE_ORG_EXPERT else None
    else:
        err = _check_finalization_approval_decision(finalization, sender)
        if err:
            return err
        expected_user_id = str(assignment.assignedAuditorId or "")
        membership_user_id = str(sender.id)

    membership = await _load_primary_expert_membership(session, assignment, membership_user_id)
    if not membership:
        return "The assignment has no active primary Expert for this notification.", 403
    recipient_error = _validate_finalization_recipient(recipient, membership, expected_user_id)
    if recipient_error:
        return recipient_error
    return _validate_tenant_event(sender, recipient, body)


_PRIMARY_OPERATOR_MEMBERSHIPS = {
    ROLE_ORG_IT_ADMIN: "primary_it_admin",
    ROLE_ORG_FRAMEWORK_SPECIALIST: "primary_specialist",
}


async def _validate_primary_member_assignment_event(
    session,
    sender: User,
    recipient: User,
    body: NotificationCreate,
    membership_type: str,
) -> tuple[str, int] | None:
    assignment = await session.get(FrameworkAssignment, body.entityId)
    if not assignment or str(assignment.tenantId) != str(recipient.tenantId):
        return "Notification does not match an assignment in the recipient's organization.", 404
    membership = await session.scalar(
        select(FrameworkAssignmentMembership).where(
            FrameworkAssignmentMembership.assignmentId == str(assignment.id),
            FrameworkAssignmentMembership.tenantId == str(assignment.tenantId),
            FrameworkAssignmentMembership.membershipType == membership_type,
            FrameworkAssignmentMembership.status == "active",
            FrameworkAssignmentMembership.userId == str(recipient.id),
            FrameworkAssignmentMembership.createdBy == str(sender.id),
        )
    )
    if not membership:
        return "Notification recipient is not the active primary member for this assignment.", 403
    return _validate_tenant_event(sender, recipient, body)


async def _validate_evidence_setup_event(
    session,
    sender: User,
    recipient: User,
    body: NotificationCreate,
) -> tuple[str, int] | None:
    deployment = await session.get(DeploymentFramework, body.entityId)
    if not deployment or str(deployment.tenantId) != str(recipient.tenantId):
        return "Notification does not match a deployment framework in the recipient's organization.", 404
    membership_type = _PRIMARY_OPERATOR_MEMBERSHIPS.get(recipient.role)
    if not deployment.assignedFrameworkId or not membership_type:
        return "Recipient role is not permitted for Evidence Collector setup notifications.", 403
    membership = await session.scalar(
        select(FrameworkAssignmentMembership).where(
            FrameworkAssignmentMembership.assignmentId == str(deployment.assignedFrameworkId),
            FrameworkAssignmentMembership.tenantId == str(deployment.tenantId),
            FrameworkAssignmentMembership.membershipType == membership_type,
            FrameworkAssignmentMembership.status == "active",
            FrameworkAssignmentMembership.userId == str(recipient.id),
        )
    )
    if not membership:
        return "Notification recipient is not an active primary operator for this deployment framework.", 403
    return _validate_tenant_event(sender, recipient, body)


async def _validate_deployment_member_event(
    session,
    sender: User,
    recipient: User,
    body: NotificationCreate,
) -> tuple[str, int] | None:
    membership_type = _PRIMARY_OPERATOR_MEMBERSHIPS.get(recipient.role)
    if membership_type:
        deployment = await session.get(DeploymentFramework, body.entityId)
        if not deployment or not deployment.assignedFrameworkId:
            return "Notification does not match an assigned deployment framework.", 404
        membership = await session.scalar(
            select(FrameworkAssignmentMembership).where(
                FrameworkAssignmentMembership.assignmentId == str(deployment.assignedFrameworkId),
                FrameworkAssignmentMembership.tenantId == str(recipient.tenantId),
                FrameworkAssignmentMembership.membershipType == membership_type,
                FrameworkAssignmentMembership.status == "active",
                FrameworkAssignmentMembership.userId == str(recipient.id),
            )
        )
        if not membership:
            return "Notification recipient is not an active primary member for this deployment.", 403
    return _validate_tenant_event(sender, recipient, body)


async def validate_notification_event(
    session, sender: User, recipient: User, body: NotificationCreate
) -> tuple[str, int] | None:
    role_pair = NOTIFICATION_EVENT_ROLES[body.eventType]
    if isinstance(role_pair[1], (tuple, list, set)):
        if recipient.role not in role_pair[1]:
            return "Recipient role is not permitted for this notification event.", 403
    elif recipient.role != role_pair[1]:
        return "Recipient role is not permitted for this notification event.", 403

    if body.eventType == "framework_category.created":
        return await _validate_category_event(session, sender, body)

    if body.eventType in {
        "framework.finalization_approval_requested",
        "framework.finalization_approved",
    }:
        return await _validate_assignment_finalization_event(session, sender, recipient, body)

    if body.eventType == "framework.expert_assigned":
        return await _validate_expert_assignment_event(session, sender, recipient, body)

    if body.eventType == "framework.it_admin_assigned":
        return await _validate_primary_member_assignment_event(
            session, sender, recipient, body, "primary_it_admin"
        )

    if body.eventType == "framework.org_framework_specialist_assigned":
        return await _validate_primary_member_assignment_event(
            session, sender, recipient, body, "primary_specialist"
        )

    if body.eventType == "evidence_collector.setup_required":
        return await _validate_evidence_setup_event(session, sender, recipient, body)

    if body.eventType == "deployment.deployed":
        return await _validate_deployment_member_event(session, sender, recipient, body)

    if body.eventType in {"framework.uploaded", "framework.updated", "framework.finalized"}:
        return await _validate_framework_event(session, sender, body)

    if body.eventType in TENANT_SCOPED_EVENTS:
        return _validate_tenant_event(sender, recipient, body)

    return await _validate_category_access_event(session, sender, recipient, body)


def build_notifications_stmt(
    user_id: str,
    filter_status: str | None,
    search: str | None,
    time_range: str | None,
):
    stmt = (
        select(Notification)
        .where(Notification.recipientUserId == user_id)
        .order_by(desc(Notification.createdAt))
    )
    if filter_status == "unread":
        stmt = stmt.where(Notification.readAt.is_(None))
    elif filter_status == "read":
        stmt = stmt.where(Notification.readAt.is_not(None))

    if search and search.strip():
        stmt = apply_search_filter(Notification, search.strip(), ["title", "message"], stmt)

    if time_range:
        now = datetime.now(UTC)
        if time_range == "today":
            today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            stmt = stmt.where(Notification.createdAt >= today_start)
        elif time_range == "7d":
            stmt = stmt.where(Notification.createdAt >= (now - timedelta(days=7)))
        elif time_range == "30d":
            stmt = stmt.where(Notification.createdAt >= (now - timedelta(days=30)))
    return stmt


def serialize_notifications(notifications: list[Notification]) -> list[dict[str, Any]]:
    return [
        {
            "id": notification.id,
            "eventType": notification.eventType,
            "title": notification.title,
            "message": notification.message,
            "targetPath": notification.targetPath,
            "createdAt": notification.createdAt,
            "readAt": notification.readAt,
        }
        for notification in notifications
    ]
