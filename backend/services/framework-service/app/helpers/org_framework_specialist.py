from vora_shared.roles import ROLE_DISPLAY_LABELS, ROLE_ORG_FRAMEWORK_SPECIALIST

from app.helpers import framework_assignment_membership_helper as membership_helper
from app.helpers.framework_assignment_workflow_helper import (
    OptionalPrimaryMemberUpdate,
    PrimaryMemberPresentation,
    update_optional_primary_member,
)


async def update_assignment_org_framework_specialist(
    session, assignment_id: str, org_framework_specialist_id: str | None, reason: str | None, ctx
):
    return await update_optional_primary_member(
        session,
        OptionalPrimaryMemberUpdate(
            assignment_id=assignment_id,
            member_id=org_framework_specialist_id,
            reason=reason,
            context=ctx,
            role=ROLE_ORG_FRAMEWORK_SPECIALIST,
            membership_type=membership_helper.MEMBERSHIP_ORG_FRAMEWORK_SPECIALIST,
            presentation=PrimaryMemberPresentation(
                role_label=ROLE_DISPLAY_LABELS[ROLE_ORG_FRAMEWORK_SPECIALIST],
                response_key="primaryOrgFrameworkSpecialist",
                previous_info_key="previousOrgFrameworkSpecialistId",
                new_info_key="newOrgFrameworkSpecialistId",
            ),
        ),
    )
