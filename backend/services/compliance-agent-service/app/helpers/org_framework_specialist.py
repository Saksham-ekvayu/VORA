from sqlalchemy import select
from vora_shared.models import DeploymentFramework, FrameworkAssignmentMembership
from vora_shared.roles import ROLE_ORG_FRAMEWORK_SPECIALIST
from vora_shared.security import RequestContext


async def get_org_framework_specialist_framework_ids(session, ctx: RequestContext) -> set[str] | None:
    """Return this specialist's assigned deployment framework IDs, or None for other roles."""
    if ctx.role != ROLE_ORG_FRAMEWORK_SPECIALIST:
        return None
    assignment_ids = list(
        (
            await session.execute(
                select(FrameworkAssignmentMembership.assignmentId).where(
                    FrameworkAssignmentMembership.tenantId == ctx.tenant_id,
                    FrameworkAssignmentMembership.userId == str(ctx.user.id),
                    FrameworkAssignmentMembership.membershipType == "primary_specialist",
                    FrameworkAssignmentMembership.status == "active",
                )
            )
        )
        .scalars()
        .all()
    )
    if not assignment_ids:
        return set()
    framework_ids = await session.execute(
        select(DeploymentFramework.id).where(
            DeploymentFramework.tenantId == ctx.tenant_id,
            DeploymentFramework.assignedFrameworkId.in_(assignment_ids),
        )
    )
    return {str(framework_id) for framework_id in framework_ids.scalars().all()}
