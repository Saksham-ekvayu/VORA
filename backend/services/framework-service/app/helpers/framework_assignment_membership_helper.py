"""Persistence and read helpers for assignment primary memberships."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified
from vora_shared.models import (
    FrameworkAssignmentMembership,
    FrameworkAssignmentMembershipHistory,
)

MEMBERSHIP_AUDITOR = "primary_auditor"
MEMBERSHIP_EXPERT = "primary_expert"
MEMBERSHIP_IT_ADMIN = "primary_it_admin"
MEMBERSHIP_ORG_FRAMEWORK_SPECIALIST = "primary_specialist"
PRIMARY_MEMBERSHIP_TYPES = (
    MEMBERSHIP_AUDITOR,
    MEMBERSHIP_EXPERT,
    MEMBERSHIP_IT_ADMIN,
    MEMBERSHIP_ORG_FRAMEWORK_SPECIALIST,
)

_MEMBERSHIP_DETAIL_KEYS = {
    MEMBERSHIP_AUDITOR: ("previousAuditorId", "newAuditorId", "auditor"),
    MEMBERSHIP_EXPERT: ("previousExpertId", "newExpertId", "expert"),
    MEMBERSHIP_IT_ADMIN: ("previousItAdminId", "newItAdminId", "it_admin"),
    MEMBERSHIP_ORG_FRAMEWORK_SPECIALIST: (
        "previousOrgFrameworkSpecialistId",
        "newOrgFrameworkSpecialistId",
        "specialist",
    ),
}


@dataclass(frozen=True)
class PrimaryMembershipChange:
    assignment: Any
    membership_type: str
    next_user_id: str | None
    actor_id: str
    reason: str | None
    timestamp: datetime


async def load_active_primary_memberships(session, assignments):
    assignment_ids = [str(item.id) for item in assignments if item.id]
    if not assignment_ids:
        return {}
    records = (
        (
            await session.execute(
                select(FrameworkAssignmentMembership).where(
                    FrameworkAssignmentMembership.assignmentId.in_(assignment_ids),
                    FrameworkAssignmentMembership.membershipType.in_(PRIMARY_MEMBERSHIP_TYPES),
                    FrameworkAssignmentMembership.status == "active",
                )
            )
        )
        .scalars()
        .all()
    )
    return {(str(record.assignmentId), record.membershipType): record for record in records}


async def record_primary_membership_change(session, change: PrimaryMembershipChange):
    assignment = change.assignment
    membership_type = change.membership_type
    next_user_id = change.next_user_id
    actor_id = change.actor_id
    reason = change.reason
    now = change.timestamp
    current = await session.scalar(
        select(FrameworkAssignmentMembership)
        .where(
            FrameworkAssignmentMembership.assignmentId == str(assignment.id),
            FrameworkAssignmentMembership.membershipType == membership_type,
            FrameworkAssignmentMembership.status == "active",
        )
        .with_for_update()
    )
    legacy_auditor_id = (
        str(assignment.assignedAuditorId)
        if membership_type == MEMBERSHIP_AUDITOR and assignment.assignedAuditorId
        else None
    )
    previous_user_id = str(current.userId) if current else legacy_auditor_id
    next_user_id = str(next_user_id) if next_user_id else None

    # Keep the legacy Auditor pointer in sync even when the normalized
    # membership already points at the requested user. Reassignment can clear
    # this column while leaving an old membership row behind.
    if membership_type == MEMBERSHIP_AUDITOR:
        assignment.assignedAuditorId = next_user_id
    if current and previous_user_id == next_user_id:
        return previous_user_id, next_user_id, False

    if current:
        current.status = "replaced" if next_user_id else "revoked"
        current.effectiveUntil = now
        current.updatedAt = now

    if next_user_id:
        session.add(
            FrameworkAssignmentMembership(
                assignmentId=str(assignment.id),
                tenantId=str(assignment.tenantId),
                userId=next_user_id,
                membershipType=membership_type,
                status="active",
                effectiveFrom=now,
                effectiveUntil=None,
                reason=reason,
                createdBy=str(actor_id),
                createdAt=now,
                updatedAt=now,
            )
        )

    action = _history_action(membership_type, previous_user_id, next_user_id)
    prev_key, next_key, _ = _MEMBERSHIP_DETAIL_KEYS[membership_type]
    details = {"reason": reason, prev_key: previous_user_id, next_key: next_user_id}
    if membership_type == MEMBERSHIP_AUDITOR:
        assignment.assignedAuditorId = next_user_id

    session.add(
        FrameworkAssignmentMembershipHistory(
            assignmentId=str(assignment.id),
            tenantId=str(assignment.tenantId),
            membershipType=membership_type,
            action=action,
            previousUserId=previous_user_id,
            newUserId=next_user_id,
            actorId=str(actor_id),
            reason=reason,
            createdAt=now,
        )
    )
    assignment.assignmentHistory = [
        *(assignment.assignmentHistory or []),
        {
            "action": action,
            "by": str(actor_id),
            "date": now.isoformat(),
            "details": details,
        },
    ]
    assignment.updatedAt = now
    flag_modified(assignment, "assignmentHistory")
    return previous_user_id, next_user_id, True


async def end_active_primary_memberships(session, assignment, actor_id, now, reason):
    records = (
        (
            await session.execute(
                select(FrameworkAssignmentMembership)
                .where(
                    FrameworkAssignmentMembership.assignmentId == str(assignment.id),
                    FrameworkAssignmentMembership.membershipType.in_(PRIMARY_MEMBERSHIP_TYPES),
                    FrameworkAssignmentMembership.status == "active",
                )
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    for record in records:
        record.status = "revoked"
        record.effectiveUntil = now
        record.updatedAt = now
        action = _history_action(record.membershipType, str(record.userId), None)
        session.add(
            FrameworkAssignmentMembershipHistory(
                assignmentId=str(assignment.id),
                tenantId=str(assignment.tenantId),
                membershipType=record.membershipType,
                action=action,
                previousUserId=str(record.userId),
                newUserId=None,
                actorId=str(actor_id) if actor_id else None,
                reason=reason,
                createdAt=now,
            )
        )
        prev_key, next_key, _ = _MEMBERSHIP_DETAIL_KEYS[record.membershipType]
        details = {"reason": reason, prev_key: str(record.userId), next_key: None}
        assignment.assignmentHistory = [
            *(assignment.assignmentHistory or []),
            {
                "action": action,
                "by": str(actor_id) if actor_id else None,
                "date": now.isoformat(),
                "details": details,
            },
        ]
    assignment.assignedAuditorId = None
    assignment.updatedAt = now
    if records:
        flag_modified(assignment, "assignmentHistory")


def _history_action(membership_type, previous_user_id, next_user_id):
    _, _, role_prefix = _MEMBERSHIP_DETAIL_KEYS[membership_type]
    if not previous_user_id:
        return f"{role_prefix}_assigned"
    if not next_user_id:
        return f"{role_prefix}_unassigned"
    return f"{role_prefix}_reassigned"
