"""Shared framework category and approval checks used across services."""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import and_, or_, select
from vora_shared.models import FrameworkAccess, FrameworkAssignment, FrameworkCategory
from vora_shared.roles import ROLE_GLOBAL_EXPERT, ROLE_SUPERADMIN


@dataclass(frozen=True)
class AssignedFrameworkValidationOptions:
    require_finalized: bool = False
    for_write: bool = False
    now: datetime | None = None


async def validate_framework_category_access(session, category_id: str | None, user):
    """Return a stable error code when the user cannot use this category."""
    category, failure = await _load_active_category(session, category_id)
    if failure:
        return failure
    role_failure = _category_role_error(user)
    if role_failure:
        return role_failure
    return await _approved_access_error(session, user, category)


async def _load_active_category(session, category_id):
    category = await session.get(FrameworkCategory, str(category_id)) if category_id else None
    if not category:
        return None, "category_not_found"
    if not category.isActive:
        return None, "category_inactive"
    return category, None


def _category_role_error(user):
    if user.role in {ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT}:
        return None
    return "role_forbidden"


async def _approved_access_error(session, user, category):
    if user.role == ROLE_SUPERADMIN:
        return None
    has_access = await _has_approved_access_record(session, user.id, category.id)
    return None if has_access else "category_access_denied"


async def has_approved_category_access(session, user_id: str, category_id: str) -> bool:
    if not await is_framework_category_active(session, category_id):
        return False
    return await _has_approved_access_record(session, user_id, category_id)


async def _has_approved_access_record(session, user_id, category_id):
    access = (
        await session.execute(
            select(FrameworkAccess).where(
                FrameworkAccess.expertId == str(user_id),
                FrameworkAccess.frameworkCategoryId == str(category_id),
                FrameworkAccess.status == "approved",
            )
        )
    ).scalar_one_or_none()
    return access is not None


async def is_framework_category_active(session, category_id: str | None) -> bool:
    category = await session.get(FrameworkCategory, str(category_id)) if category_id else None
    return bool(category and category.isActive)


def is_framework_approved(framework) -> bool:
    approval = framework.approval or {}
    if isinstance(approval, dict):
        status = approval.get("status")
    else:
        status = getattr(approval, "status", None)
    return status == "approved"


async def validate_assigned_framework_state(
    session,
    assignment_id: str | None,
    tenant_id: str | None,
    options: AssignedFrameworkValidationOptions | None = None,
):
    """Return an error code for revoked, foreign, or unfinalized assignments."""
    options = options or AssignedFrameworkValidationOptions()
    assignment = await _load_assignment(session, assignment_id, tenant_id)
    if assignment is None:
        return "assignment_not_found"
    status_error = _assignment_status_error(assignment)
    subscription_error = (
        assignment_subscription_error(assignment, options.now)
        if status_error is None and options.for_write
        else None
    )
    return (
        status_error
        or subscription_error
        or _assignment_finalization_error(assignment, options.require_finalized)
    )


def assignment_subscription_status(assignment, now: datetime | None = None) -> str:
    """Compute effective subscription status in UTC; end timestamps are exclusive."""
    if assignment.status == "revoked" or getattr(assignment, "subscriptionStatus", "active") == "revoked":
        return "revoked"
    starts_at = getattr(assignment, "subscriptionStartsAt", None)
    ends_at = getattr(assignment, "subscriptionEndsAt", None)
    if starts_at is None and ends_at is None:
        return "active"  # Legacy assignment; no term is inferred.
    if starts_at is None or ends_at is None:
        return "incomplete"
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(tzinfo=UTC)
    if ends_at.tzinfo is None:
        ends_at = ends_at.replace(tzinfo=UTC)
    current, starts_at, ends_at = current.astimezone(UTC), starts_at.astimezone(UTC), ends_at.astimezone(UTC)
    if current < starts_at:
        return "scheduled"
    if current >= ends_at:
        return "expired"
    return "active"


def assignment_subscription_filter(assignment_model, status: str, now: datetime | None = None):
    """Build the SQL predicate matching :func:`assignment_subscription_status`."""
    starts_at = assignment_model.subscriptionStartsAt
    ends_at = assignment_model.subscriptionEndsAt
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    current = current.astimezone(UTC)
    not_revoked = and_(
        assignment_model.status != "revoked",
        assignment_model.subscriptionStatus != "revoked",
    )

    if status == "revoked":
        return or_(
            assignment_model.status == "revoked",
            assignment_model.subscriptionStatus == "revoked",
        )
    if status == "scheduled":
        return and_(not_revoked, starts_at.is_not(None), starts_at > current)
    if status == "incomplete":
        missing_one_date = or_(
            and_(starts_at.is_(None), ends_at.is_not(None)),
            and_(starts_at.is_not(None), ends_at.is_(None)),
        )
        return and_(not_revoked, missing_one_date)
    if status == "expired":
        return and_(not_revoked, starts_at.is_not(None), starts_at <= current, ends_at <= current)
    if status == "active":
        legacy_term = and_(starts_at.is_(None), ends_at.is_(None))
        current_term = and_(starts_at.is_not(None), starts_at <= current, ends_at > current)
        return and_(not_revoked, or_(legacy_term, current_term))
    raise ValueError(f"Unsupported subscription status: {status}")


def assignment_subscription_error(assignment, now: datetime | None = None):
    status = assignment_subscription_status(assignment, now)
    if status == "active":
        return None
    return f"assignment_subscription_{status}"


async def _load_assignment(session, assignment_id, tenant_id):
    if not assignment_id:
        return None
    assignment = await session.get(FrameworkAssignment, str(assignment_id))
    if not assignment or str(assignment.tenantId) != str(tenant_id):
        return None
    return assignment


def _assignment_status_error(assignment):
    if assignment.status == "revoked":
        return "assignment_revoked"
    if assignment.status != "assigned":
        return "assignment_inactive"
    return None


def _assignment_finalization_error(assignment, required):
    if not required or _is_finalized(assignment.finalization):
        return None
    return "assignment_not_finalized"


def _is_finalized(finalization):
    finalization = finalization or {}
    if isinstance(finalization, dict):
        return bool(finalization.get("isFinalized", False))
    return bool(getattr(finalization, "isFinalized", False))
