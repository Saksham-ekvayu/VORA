from sqlalchemy import select
from vora_shared.models import DeploymentFramework, FrameworkAssignmentMembership
from vora_shared.roles import ROLE_ORG_FRAMEWORK_SPECIALIST


async def get_org_framework_specialist_deployment_frameworks(session, ctx) -> list[DeploymentFramework]:
    """Return deployment frameworks assigned to this active organization specialist."""
    if ctx.role != ROLE_ORG_FRAMEWORK_SPECIALIST:
        return []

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
        return []

    return list(
        (
            await session.execute(
                select(DeploymentFramework).where(
                    DeploymentFramework.tenantId == ctx.tenant_id,
                    DeploymentFramework.assignedFrameworkId.in_(assignment_ids),
                )
            )
        )
        .scalars()
        .all()
    )
