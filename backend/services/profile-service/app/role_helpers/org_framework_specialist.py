from sqlalchemy import select
from vora_shared import messages as msg
from vora_shared.models.framework_assignment_membership import FrameworkAssignmentMembership
from vora_shared.models.user import User
from vora_shared.responses import error
from vora_shared.roles import ROLE_ORG_FRAMEWORK_SPECIALIST


async def active_org_framework_specialist_assignment_ids(session, user: User) -> list[str]:
    """List active primary framework assignments blocking role change or deletion."""
    if user.role != ROLE_ORG_FRAMEWORK_SPECIALIST:
        return []
    result = await session.execute(
        select(FrameworkAssignmentMembership.assignmentId).where(
            FrameworkAssignmentMembership.tenantId == str(user.tenantId),
            FrameworkAssignmentMembership.userId == str(user.id),
            FrameworkAssignmentMembership.membershipType == "primary_specialist",
            FrameworkAssignmentMembership.status == "active",
        )
    )
    return [str(assignment_id) for assignment_id in result.scalars().all()]


async def validate_org_framework_specialist_role_change(session, user: User, new_role: str):
    if user.role != ROLE_ORG_FRAMEWORK_SPECIALIST or new_role == ROLE_ORG_FRAMEWORK_SPECIALIST:
        return None
    assignment_ids = await active_org_framework_specialist_assignment_ids(session, user)
    if not assignment_ids:
        return None
    return error(
        msg.format_message(
            msg.USER_MESSAGES["ORG_FRAMEWORK_SPECIALIST_ASSIGNMENTS_BLOCK_ROLE_CHANGE"],
            assignments=", ".join(assignment_ids),
        ),
        400,
        field="role",
    )


async def validate_org_framework_specialist_status_change(session, user: User):
    assignment_ids = await active_org_framework_specialist_assignment_ids(session, user)
    if not assignment_ids:
        return None
    return error(
        msg.format_message(
            msg.USER_MESSAGES["ORG_FRAMEWORK_SPECIALIST_ASSIGNMENTS_BLOCK_DEACTIVATION"],
            assignments=", ".join(assignment_ids),
        ),
        400,
        field="isActive",
    )


async def validate_org_framework_specialist_deletion(session, user: User):
    assignment_ids = await active_org_framework_specialist_assignment_ids(session, user)
    if not assignment_ids:
        return None
    return error(
        msg.format_message(
            msg.USER_MESSAGES["ORG_FRAMEWORK_SPECIALIST_ASSIGNMENTS_BLOCK_DELETION"],
            assignments=", ".join(assignment_ids),
        ),
        400,
        field="assignments",
    )
