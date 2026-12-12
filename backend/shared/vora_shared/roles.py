"""Shared Role Constants for VORA."""

ROLE_SUPERADMIN = "superadmin"
ROLE_GLOBAL_EXPERT = "global-expert"
ROLE_ORG_EXPERT = "org-expert"
ROLE_ORG_ADMIN = "org-admin"
ROLE_ORG_AUDITOR = "org-auditor"
ROLE_ORG_IT_ADMIN = "org-it-admin"
ROLE_ORG_FRAMEWORK_SPECIALIST = "org-framework-specialist"
CREATOR_TYPE_SELF = "self"
SUPERADMIN_UNIQUE_INDEX_NAME = "uq_users_single_superadmin"
ORG_ADMIN_UNIQUE_INDEX_NAME = "uq_users_single_org_admin_per_tenant"
ORG_ADMIN_RESTRICTED_ROLE_DESCRIPTION = (
    f"custom roles (excluding {ROLE_SUPERADMIN}, {ROLE_ORG_ADMIN}, {ROLE_GLOBAL_EXPERT})"
)
ROLE_DISPLAY_LABELS = {
    ROLE_SUPERADMIN: "Platform Super Admin",
    ROLE_GLOBAL_EXPERT: "Global Expert",
    ROLE_ORG_ADMIN: "Org Admin",
    ROLE_ORG_AUDITOR: "Org Auditor",
    ROLE_ORG_IT_ADMIN: "Org IT Admin",
    ROLE_ORG_EXPERT: "Org Expert",
    ROLE_ORG_FRAMEWORK_SPECIALIST: "Org Framework Specialist",
}
