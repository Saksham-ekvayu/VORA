"""Centralized messages file for all services.

How this file is organised
--------------------------
Messages are split into small, topic-based groups (e.g. AUTH_OTP_MESSAGES,
FRAMEWORK_CONTROL_MESSAGES) so related messages sit together and are easy to
find and edit.

Backward compatibility: the original dictionaries (AUTH_MESSAGES,
USER_MESSAGES, FRAMEWORK_MESSAGES, ...) still exist with exactly the same keys,
so existing code such as ``FRAMEWORK_MESSAGES["CONTROL_ADDED_SUCCESS"]`` keeps
working. Each of them is simply built by merging its topic groups.

Placeholders like {count}, {status}, {version} are filled using
``format_message`` - do not rename them.
"""

from typing import Any

import vora_shared.deployment_messages as _deployment_messages
from vora_shared.message_groups import merge_message_groups

DEPLOYMENT_ASSIGNMENT_GUARD_MESSAGES = _deployment_messages.DEPLOYMENT_ASSIGNMENT_GUARD_MESSAGES
DEPLOYMENT_COMPARISON_MESSAGES = _deployment_messages.DEPLOYMENT_COMPARISON_MESSAGES
DEPLOYMENT_FRAMEWORK_MESSAGES = _deployment_messages.DEPLOYMENT_FRAMEWORK_MESSAGES
DEPLOYMENT_GAP_MESSAGES = _deployment_messages.DEPLOYMENT_GAP_MESSAGES
DEPLOYMENT_LOOKUP_MESSAGES = _deployment_messages.DEPLOYMENT_LOOKUP_MESSAGES
DEPLOYMENT_PACKAGE_COMPARISON_MESSAGES = _deployment_messages.DEPLOYMENT_PACKAGE_COMPARISON_MESSAGES
DEPLOYMENT_PACKAGE_GAP_MESSAGES = _deployment_messages.DEPLOYMENT_PACKAGE_GAP_MESSAGES
DEPLOYMENT_PACKAGE_MESSAGES = _deployment_messages.DEPLOYMENT_PACKAGE_MESSAGES

# =============================================================================
# HELPERS
# =============================================================================


def format_message(template: str, **replacements: Any) -> str:
    message = template
    for key, value in replacements.items():
        message = message.replace(f"{{{key}}}", str(value))
    return message


# =============================================================================
# ROLE & PERMISSION HELPERS
# =============================================================================


def role_restriction(current_role: str, allowed_roles: str) -> str:
    return f"As {current_role}, you can only create users with these roles: {allowed_roles}."


def role_assignment_restriction(current_role: str, allowed_roles: str) -> str:
    return f"As {current_role}, you can only assign these roles: {allowed_roles}."


def cannot_change_own_role(role: str) -> str:
    return (
        f"As {role}, you cannot change your own role. Please ask another administrator to make this change."
    )


def cannot_change_own_status(role: str) -> str:
    return f"As {role}, you cannot change your own account status. Please ask another administrator to make this change."


def cannot_delete_own_account(role: str) -> str:
    return f"As {role}, you cannot delete your own account. Please ask another administrator to do this."


VALID_STATUSES = ["pending", "approved", "rejected", "revoked"]


# =============================================================================
# AUTHENTICATION
# =============================================================================

# Login, logout and session
AUTH_LOGIN_MESSAGES = {
    "INVALID_CREDENTIALS": "Incorrect email or password. Please check your details and try again.",
    "LOGIN_SUCCESS": "You have logged in successfully.",
    "LOGOUT_SUCCESS": "You have logged out successfully.",
    "LOGOUT_ALL_DEVICES_SUCCESS": "You have been logged out from all devices.",
    "SESSION_EXPIRED": "Your session has expired. For your security, please log in again to continue.",
}

# Account and organization status (can the user sign in?)
AUTH_ACCOUNT_STATUS_MESSAGES = {
    "USER_ALREADY_EXISTS": "An account with this email already exists. Please log in or use a different email.",
    "USER_NOT_FOUND_EMAIL": "We couldn't find an account with this email address. Please check the email and try again.",
    "ACCOUNT_DEACTIVATED": "Your account has been deactivated. Please contact your administrator to restore access.",
    "ACCOUNT_NOT_VERIFIED": "Your email is not verified yet. Please verify your email to continue.",
    "SUPERADMIN_ALREADY_EXISTS": "Superadmin already exists",
    "ORGANIZATION_NOT_ACTIVE": "Your organization is not active right now. Please contact your organization administrator to reactivate it.",
    "ORGANIZATION_SUSPENDED": "Your organization's account is suspended. Please contact your organization administrator for help.",
}

# Verification codes (OTP) and email verification
AUTH_OTP_MESSAGES = {
    "OTP_NOT_FOUND": "We couldn't find a verification code for you. Please request a new one.",
    "OTP_EXPIRED": "This verification code has expired. Please request a new one.",
    "OTP_INVALID": "The verification code is incorrect. Please check it and try again.",
    "OTP_WRONG_PURPOSE": "This verification code can't be used for this action. Please request a new code for this step.",
    "OTP_SENT_SUCCESS": "A new verification code has been sent to your email.",
    "VERIFICATION_OTP_SENT": "A verification code has been sent to your email.",
    "EMAIL_VERIFIED_SUCCESS": "Your email has been verified. You can now log in.",
    "EMAIL_ALREADY_VERIFIED": "Your email is already verified. You can log in.",
    "REGISTRATION_SUCCESS": "Registration created successfully. Please verify your email.",
}

# Password reset and password change
AUTH_PASSWORD_MESSAGES = {
    "PASSWORD_MISMATCH": "Your current password is incorrect. Please re-enter it and try again.",
    "PASSWORD_SAME_AS_OLD": "Your new password must be different from your current password.",
    "PASSWORD_RESET_OTP_SENT": "We've sent a password reset code to your email. Enter it to set a new password.",
    "PASSWORD_RESET_SUCCESS": "Your password has been reset. Please log in with your new password.",
    "PASSWORD_CHANGED_SUCCESS": "Your password has been changed.",
}

# Things a user is not allowed to change about their own account
AUTH_RESTRICTION_MESSAGES = {
    "EMAIL_CANNOT_BE_CHANGED": "Your email address can't be changed. Please contact your administrator if it needs to be updated.",
    "ROLE_CANNOT_BE_CHANGED_BY_USER": "You can't change your own role. Please contact your administrator.",
    "UNAUTHORIZED_ACTION": "You do not have permission to perform this action.",
    "ROLE_REQUIRED": "Access denied. Required role(s): {role}",
}

AUTH_MFA_MESSAGES = {
    "MFA_CHALLENGE_REQUIRED": "Two-factor authentication is required to complete sign-in.",
    "MFA_ALREADY_ENABLED": "Two-factor authentication is already enabled on your account.",
    "MFA_NOT_ENABLED": "Two-factor authentication is not enabled on your account.",
    "MFA_SETUP_REQUIRED": "Please initiate MFA setup before verifying.",
    "MFA_SETUP_EXPIRED": "Your MFA setup session has expired. Please restart setup to generate a new QR code.",
    "MFA_SETUP_INITIATED": "Scan the QR code with your authenticator app and verify a code to enable MFA.",
    "MFA_ENABLED_SUCCESS": "Two-factor authentication has been enabled.",
    "MFA_DISABLED_SUCCESS": "Two-factor authentication has been disabled.",
    "MFA_STATUS_RETRIEVED": "MFA status retrieved successfully.",
    "MFA_CODE_INVALID": "Invalid or expired verification code. Please try again.",
    "MFA_CODE_OR_RECOVERY_REQUIRED": "Please enter an authenticator code or a recovery code.",
    "MFA_RECOVERY_CODE_INVALID": "Invalid or already used recovery code.",
    "MFA_RECOVERY_REGENERATED": "New recovery codes generated. Previous codes are now invalid.",
    "MFA_CHALLENGE_INVALID": "Your two-factor verification session has expired or is invalid. Please sign in again.",
    "MFA_TOO_MANY_ATTEMPTS": "Too many failed verification attempts. Please try again in a few minutes.",
    "MFA_RATE_LIMITED": "Too many requests from this IP address. Please wait and try again.",
    "MFA_PASSWORD_REQUIRED": "Your current password is required to disable MFA.",
}

AUTH_MESSAGES = merge_message_groups(
    AUTH_LOGIN_MESSAGES,
    AUTH_ACCOUNT_STATUS_MESSAGES,
    AUTH_OTP_MESSAGES,
    AUTH_PASSWORD_MESSAGES,
    AUTH_RESTRICTION_MESSAGES,
    AUTH_MFA_MESSAGES,
)


# =============================================================================
# EMAIL
# =============================================================================

EMAIL_SEND_MESSAGES = {
    "EMAIL_SEND_FAILED": "We couldn't send the email right now. Please try again in a few minutes.",
}

EMAIL_SUBJECT_MESSAGES = {
    "EMAIL_SUBJECT_REGISTRATION": "Welcome! Please Verify Your Email Address",
    "EMAIL_SUBJECT_RESEND_OTP": "Your New Email Verification Code",
    "EMAIL_SUBJECT_PASSWORD_RESET": "Your Password Reset Code",
    "EMAIL_SUBJECT_EMAIL_VERIFICATION": "Confirm Your Email Address",
    "EMAIL_SUBJECT_ACCOUNT_CREATED": "Account Created - Welcome {name}",
}

EMAIL_MESSAGES = merge_message_groups(EMAIL_SEND_MESSAGES, EMAIL_SUBJECT_MESSAGES)


# =============================================================================
# PROFILE
# =============================================================================

PROFILE_VIEW_MESSAGES = {
    "USER_PROFILE_NOT_FOUND": "We couldn't find your profile. Please log in again or contact support.",
    "PROFILE_RETRIEVED": "Profile loaded successfully.",
    "CREATOR_UNKNOWN_NAME": "Unknown {type}",
    "VALUE_NOT_AVAILABLE": "N/A",
    "UNKNOWN_CREATOR_TYPE": "unknown",
}

PROFILE_UPDATE_MESSAGES = {
    "PROFILE_UPDATED": "Your profile has been updated.",
    "PROFILE_UPDATE_FAILED": "We couldn't update your profile. Please try again.",
    "NAME_CANNOT_BE_EMPTY": "Please enter your name. It can't be left blank.",
    "NO_CHANGES_DETECTED": "No changes found. Update at least one field with a new value and try again.",
    "PHONE_NUMBERS_MUST_DIFFER": "Primary and secondary phone numbers must be different.",
}

PROFILE_AVATAR_MESSAGES = {
    "AVATAR_UPDATED": "Your profile picture has been updated.",
    "AVATAR_REQUIRED": "Please choose an image file to upload as your profile picture.",
    "AVATAR_INVALID_TYPE": "Invalid file type. Allowed types: jpeg, png, gif, webp.",
    "AVATAR_FILE_TOO_LARGE": "File too large. Maximum size is 5MB.",
}

PROFILE_MESSAGES = merge_message_groups(
    PROFILE_VIEW_MESSAGES,
    PROFILE_UPDATE_MESSAGES,
    PROFILE_AVATAR_MESSAGES,
)


# =============================================================================
# USERS
# =============================================================================

# Defaults / constants (not shown as errors)
USER_DEFAULT_MESSAGES = {
    "DEFAULT_USER_NAME": "User",
}

# Looking up users and organizations
USER_LOOKUP_MESSAGES = {
    "USER_NOT_FOUND": "We couldn't find this user. They may have been removed.",
    "PHONE_ALREADY_EXISTS": "This phone number is already registered. Please use a different number.",
    "EMAIL_ALREADY_EXISTS": "This email address is already registered. Please use a different email.",
}

# What a user is allowed to do with other users
USER_PERMISSION_MESSAGES = {
    "CANNOT_CHANGE_ADMIN_ROLE": "You can't change the role of another admin.",
    "ONLY_UPDATE_CREATED_USERS": "You can only update users that you created.",
    "ONLY_VIEW_CREATED_USERS": "You can only view users that you created.",
    "SUPERADMIN_ALREADY_EXISTS": "A superadmin user already exists. Only one superadmin is allowed.",
    "SUPERADMIN_DUPLICATES_MIGRATION_BLOCKED": "Multiple superadmin users already exist. Resolve the duplicates before applying this migration.",
    "ORG_ADMIN_ALREADY_EXISTS": "An Org Admin already exists for this organization. Only one Org Admin is allowed per organization.",
    "ORG_ADMIN_DUPLICATES_MIGRATION_BLOCKED": "Multiple Org Admin users already exist for one or more organizations. Resolve the duplicates before applying this migration.",
    "ORG_FRAMEWORK_SPECIALIST_ASSIGNMENTS_BLOCK_ROLE_CHANGE": "Reassign or remove this Org Framework Specialist from active assignments before changing their role. Assignments: {assignments}",
    "ORG_FRAMEWORK_SPECIALIST_ASSIGNMENTS_BLOCK_DEACTIVATION": "Reassign or remove this Org Framework Specialist from active assignments before deactivation. Assignments: {assignments}",
    "ORG_FRAMEWORK_SPECIALIST_ASSIGNMENTS_BLOCK_DELETION": "Reassign or remove this Org Framework Specialist from active assignments before deletion. Assignments: {assignments}",
}

# Creating, updating and deleting users
USER_MANAGEMENT_MESSAGES = {
    "USER_CREATED": "User created successfully. A temporary password has been sent to their email.",
    "USER_CREATED_EMAIL_FAILED": "User created successfully, but we couldn't email the temporary password. Ask the user to use 'Forgot password' to set their own password.",
    "USER_DELETED": "User deleted successfully.",
    "USER_UPDATED": "User updated successfully",
    "USER_DETAIL_RETRIEVED": "User detail retrieved successfully",
    "FAILED_TO_UPDATE_USER": "We couldn't update the user. Please try again.",
    "CANNOT_DELETE_USER_HAS_DEPENDENCIES": "Cannot delete this user because related data ({reasons}) is linked to them. You cannot directly delete a user while active assignments, frameworks, or permissions exist. Please remove or reassign the linked data first.",
}

# Activating / deactivating users
USER_STATUS_MESSAGES = {
    "USER_ACTIVATED": "User activated successfully.",
    "USER_DEACTIVATED": "User deactivated successfully.",
    "USER_ACCOUNT_DEACTIVATED": "This user's account is deactivated. Please activate it to continue.",
    "FAILED_TO_UPDATE_USER_STATUS": "We couldn't update the user's status. Please try again.",
}

# User list screen
USER_LIST_MESSAGES = {
    "USER_LIST_RETRIEVED": "Users loaded successfully.",
    "NO_USERS_MATCH_CRITERIA": "No users match your search. Try changing or clearing your filters.",
    "NO_USERS_AVAILABLE": "There are no users yet. Create your first user to get started.",
}

USER_MESSAGES = merge_message_groups(
    USER_DEFAULT_MESSAGES,
    USER_LOOKUP_MESSAGES,
    USER_PERMISSION_MESSAGES,
    USER_MANAGEMENT_MESSAGES,
    USER_STATUS_MESSAGES,
    USER_LIST_MESSAGES,
)


# =============================================================================
# ORGANIZATION
# =============================================================================

ORGANIZATION_MESSAGES = {
    "ORGANIZATION_NOT_FOUND": "We couldn't find this organization. Please check and try again.",
    "ORGANIZATION_CREATED": "Organization created successfully.",
    "ORGANIZATION_RETRIEVED": "Organization retrieved successfully.",
    "ORGANIZATIONS_RETRIEVED": "Organizations retrieved successfully",
    "ORGANIZATION_UPDATED": "Organization updated successfully.",
    "ORGANIZATION_DELETED": "Organization deleted successfully.",
    "FAILED_DELETE_ORGANIZATION": "Failed to delete organization. Please try again.",
    "ORGANIZATION_STATUS_CHANGED": "Organization {action} successfully.",
    "CANNOT_DELETE_ORGANIZATION_HAS_DEPENDENCIES": "Cannot delete this organization because related data ({reasons}) is linked to it. You cannot directly delete an organization while active users, framework assignments, or deployment frameworks exist. Please remove or reassign the linked data first.",
}


# =============================================================================
# TENANT
# =============================================================================

TENANT_MESSAGES = {
    "TENANT_ID_REQUIRED": "Tenant ID is missing. Please send it in the X-TENANT-ID header.",
    "TENANT_ID_INVALID_FORMAT": "Tenant ID format is invalid. Please check the value and try again.",
    "TENANT_ID_INVALID_CHARS": "Tenant ID contains characters that aren't allowed.",
    "TENANT_ID_LENGTH": "Tenant ID must be 3 to 50 characters long.",
    "TENANT_ID_MISMATCH": "The Tenant ID in the header doesn't match your login session. Please log in again or use the correct Tenant ID.",
    "TENANT_ID_REQUIRED_ROLE": "Tenant ID is required for {role} role.",
}


# =============================================================================
# DASHBOARD
# =============================================================================

DASHBOARD_MESSAGES = {
    "DASHBOARD_ANALYTICS_SUCCESS": "Dashboard data loaded successfully.",
    "DASHBOARD_ANALYTICS_FAILED": "We couldn't load the dashboard data. Please refresh and try again.",
    "INTERNAL_AUDITOR_ANALYTICS_SUCCESS": "Internal Auditor dashboard analytics retrieved successfully.",
    "INTERNAL_AUDITOR_ANALYTICS_FAILED": "Failed to fetch internal auditor dashboard analytics",
    "COMPLIANCE_REPORT_PDF_FAILED": "Failed to generate compliance report PDF",
    "COMPLIANCE_REPORT_ALL_SUCCESS": "All internal auditor dashboard compliance report retrieved successfully",
    "COMPLIANCE_REPORT_ALL_FAILED": "Failed to fetch all internal auditor dashboard compliance report",
    "OVERALL_PROTECTION_SUCCESS": "Overall protection retrieved successfully",
    "OVERALL_PROTECTION_FAILED": "Failed to fetch overall protection",
    "CRITICAL_GAPS_SUCCESS": "Critical gaps retrieved successfully",
    "CRITICAL_GAPS_FAILED": "Failed to fetch critical gaps",
    "EXTRA_CONTROLS_SUCCESS": "Extra controls retrieved successfully",
    "EXTRA_CONTROLS_FAILED": "Failed to fetch extra controls",
    "NO_FRAMEWORKS_FOUND": "No frameworks found",
    "DEPLOYMENT_COMPLIANCE_CHARTS_SUCCESS": "Fetched deployment compliance charts data successfully",
    "DEPLOYMENT_COMPLIANCE_CHARTS_FAILED": "Failed to fetch deployment compliance charts data",
    "ORGANIZATION_ANALYTICS_SUCCESS": "Organization dashboard analytics retrieved successfully",
    "ORGANIZATION_ANALYTICS_FAILED": "Failed to retrieve organization dashboard analytics",
    "COMPLIANCE_ANALYSIS_NOT_FOUND": "Compliance analysis not found",
    "DEPLOYMENT_POINT_NOT_FOUND": "Deployment point not found in analysis",
    "REVIEWER_FEEDBACK_SUBMITTED_SUCCESS": "Feedback submitted successfully",
    "REVIEWER_FEEDBACK_SUBMIT_FAILED": "Failed to submit feedback",
}


# =============================================================================
# FRAMEWORK CATEGORIES & EXPERT ACCESS
# =============================================================================

# Framework category: view, create, update, delete
FRAMEWORK_CATEGORY_CRUD_MESSAGES = {
    "FRAMEWORK_CATEGORY_NOT_FOUND": "We couldn't find this framework category. It may have been removed.",
    "FRAMEWORK_CATEGORIES_NOT_FOUND_PREFIX": "These framework categories could not be found",
    "FRAMEWORK_CATEGORY_CODE_EXISTS": "A framework category with this code already exists. Please use a different code.",
    "FRAMEWORK_CATEGORY_INACTIVE": "This framework category is inactive. Please activate it to continue.",
    "FRAMEWORK_CATEGORIES_SUCCESS": "Framework categories loaded successfully.",
    "FRAMEWORK_CATEGORY_SUCCESS": "Framework category loaded successfully.",
    "FRAMEWORK_CATEGORY_CREATED": "Framework category created successfully.",
    "FRAMEWORK_CATEGORY_UPDATED": "Framework category updated successfully.",
    "FRAMEWORK_CATEGORY_STATUS_CHANGED": "Framework category {action} successfully.",
    "FRAMEWORK_CATEGORY_DELETED": "Framework category deleted successfully.",
    "FRAMEWORK_CATEGORY_DELETED_WITH_ACCESS": "Framework category deleted successfully. {count} related access record(s) were also removed.",
    "CANNOT_DELETE_CATEGORY_HAS_DEPENDENCIES": "Cannot delete this framework category because related data ({reasons}) is linked to it. You cannot directly delete a category while active frameworks or expert access exist. Please remove or reassign the linked data first.",
    "CANNOT_DEACTIVATE_CATEGORY_HAS_DEPENDENCIES": "Cannot deactivate this framework category because related data ({reasons}) is linked to it. You cannot deactivate a category while active frameworks or expert access exist. Please remove or reassign the linked data first.",
}

# Framework category: empty states
FRAMEWORK_CATEGORY_EMPTY_MESSAGES = {
    "NO_CATEGORIES_SEARCH": "No framework categories match your search. Try changing or clearing your filters.",
    "NO_CATEGORIES_FIRST": "No framework categories yet. Create your first category to get started.",
}

# Expert lookup / state
FRAMEWORK_EXPERT_MESSAGES = {
    "EXPERT_NOT_FOUND": "We couldn't find this expert.",
    "EXPERT_NOT_ACTIVE": "This expert is not active. Please activate the expert to continue.",
}

# Framework access: view, assign, approve, reject, revoke
FRAMEWORK_ACCESS_ACTION_MESSAGES = {
    "FRAMEWORK_ACCESS_SUCCESS": "Framework access records loaded successfully.",
    "FRAMEWORK_ACCESS_RECORD_SUCCESS": "Framework access record loaded successfully.",
    "FRAMEWORK_ACCESS_ASSIGNED": "Framework access assigned successfully.",
    "FRAMEWORK_ACCESS_APPROVED": "Framework access approved successfully.",
    "FRAMEWORK_ACCESS_REJECTED": "Framework access rejected successfully.",
    "FRAMEWORK_ACCESS_REVOKED": "Framework access revoked successfully.",
    "FRAMEWORK_ACCESS_DELETED": "Framework access record deleted successfully.",
}

# Framework access: lookup problems and rule violations
FRAMEWORK_ACCESS_ERROR_MESSAGES = {
    "FRAMEWORK_ACCESS_NOT_FOUND": "We couldn't find this framework access record.",
    "FRAMEWORK_ACCESS_REQUEST_NOT_FOUND": "We couldn't find this framework access request.",
    "ACCESS_RECORD_NOT_FOUND": "This expert doesn't have an access record for this framework category.",
    "ACCESS_ALREADY_PROCESSED": "This access request has already been processed and can't be changed.",
    "ONLY_APPROVED_CAN_REVOKE": "Only approved access can be revoked.",
    "ALREADY_HAS_ACCESS": "This expert already has access to this framework.",
    "CANNOT_DELETE_ACTIVE_ACCESS": "Cannot delete active or approved framework access. You must revoke it first.",
    "CANNOT_DELETE_ACCESS_HAS_DEPENDENCIES": "Cannot delete this framework access record because related data ({reasons}) is linked to it. Please remove or reassign the linked data first.",
}

# Framework access: empty states
FRAMEWORK_ACCESS_EMPTY_MESSAGES = {
    "NO_ACCESS_SEARCH": "No framework access records match your search. Try changing your filters.",
    "NO_ACCESS_STATUS": "No {status} framework access records found.",
    "NO_ACCESS_EXPERT": "This expert doesn't have any framework access records yet.",
    "NO_ACCESS_RECORDS": "No framework access records found yet.",
    "NO_ACCESS_FRAMEWORK_CODE": "No access records found for this framework code.",
}

# Request input problems for category / access APIs
FRAMEWORK_CATEGORY_REQUEST_MESSAGES = {
    "EXPERT_ID_REQUIRED": "Please select an expert.",
    "FRAMEWORK_CATEGORY_IDS_REQUIRED": "Please select at least one framework category.",
    "FRAMEWORK_CATEGORY_IDS_ARRAY": "Framework categories must be sent as a list.",
    "INVALID_STATUS": "Invalid status. Choose one of: {statuses}, or all.",
    "INVALID_OBJECT_ID": "Invalid {field}: {value}. Please check the value and try again.",
}

FRAMEWORK_CATEGORY_MESSAGES = merge_message_groups(
    FRAMEWORK_CATEGORY_CRUD_MESSAGES,
    FRAMEWORK_CATEGORY_EMPTY_MESSAGES,
    FRAMEWORK_EXPERT_MESSAGES,
    FRAMEWORK_ACCESS_ACTION_MESSAGES,
    FRAMEWORK_ACCESS_ERROR_MESSAGES,
    FRAMEWORK_ACCESS_EMPTY_MESSAGES,
    FRAMEWORK_CATEGORY_REQUEST_MESSAGES,
)


# =============================================================================
# INPUT VALIDATION
# =============================================================================

# Field-level validation messages used in schemas/validators
FIELD_VALIDATION_MESSAGES = {
    "NAME_REQUIRED": "Name is required.",
    "NAME_LENGTH": "Name must be between {min_len} and {max_len} characters.",
    "NAME_INVALID_CHARS": "Name can only contain letters, spaces, hyphens, and apostrophes.",
    "ORGANIZATION_NAME_REQUIRED": "Organization name is required.",
    "ORGANIZATION_NAME_INVALID_CHARS": "Organization name can only contain letters, spaces, periods, hyphens, and apostrophes.",
    "ORGANIZATION_NAME_LENGTH": "Organization name must be between 2 and 100 characters.",
    "EMAIL_REQUIRED": "Email is required.",
    "EMAIL_INVALID_FORMAT": "Please enter a valid email, Ex: john@gmail.com",
    "FIELD_REQUIRED": "{field_label} is required.",
    "PASSWORD_MIN_LENGTH": "{field_label} must be at least 8 characters long.",  # NOSONAR
    "PASSWORD_UPPERCASE": "{field_label} must contain at least one uppercase letter.",  # NOSONAR
    "PASSWORD_LOWERCASE": "{field_label} must contain at least one lowercase letter.",  # NOSONAR
    "PASSWORD_NUMBER": "{field_label} must contain at least one number.",  # NOSONAR
    "PASSWORD_SPECIAL_CHAR": "{field_label} must contain at least one special character.",  # NOSONAR
    "PHONE_REQUIRED": "Phone number is required.",
    "PHONE_DIGITS_ONLY": "Phone number must contain only digits.",
    "PHONE_LENGTH_USER": "Phone number must be between 10 and 15 digits.",
    "PHONE_LENGTH_ORGANIZATION": "Phone number must be between 7 and 15 digits.",
    "PHONE_NO_REPEATED": "Phone number cannot contain repeated digits.",
    "OTP_REQUIRED": "OTP is required.",
    "OTP_LENGTH": "OTP must be exactly 6 digits.",
    "ROLE_REQUIRED": "Role is required.",
    "ROLE_LENGTH": "Role must be between 1 and 50 characters.",
}

# Framework code rules
FRAMEWORK_CODE_VALIDATION_MESSAGES = {
    "FRAMEWORK_CODE_REQUIRED": "Please enter a framework code.",
    "FRAMEWORK_CODE_LENGTH": "Framework code must be 2 to 100 characters long.",
    "FRAMEWORK_CODE_INVALID_CHARS": "Framework code can only contain lowercase letters, numbers, and underscores (for example: iso_27001).",
    "FRAMEWORK_CODE_UNDERSCORE": "Framework code can't start or end with an underscore.",
}

# Framework category name / description / status rules
FRAMEWORK_NAME_VALIDATION_MESSAGES = {
    "FRAMEWORK_NAME_REQUIRED": "Please enter a framework category name.",
    "FRAMEWORK_NAME_LENGTH": "Framework category name must be 2 to 200 characters long.",
    "FRAMEWORK_NAME_SPACES_ONLY": "Framework category name can't be only spaces. Please enter a valid name.",
    "DESCRIPTION_TOO_LONG": "Description is too long. Please keep it within 1000 characters.",
    "IS_ACTIVE_BOOLEAN": "isActive must be true or false.",
}

# Control input rules
CONTROL_VALIDATION_MESSAGES = {
    "SECTIONID_OR_NEWSECTION_AND_NAME_ARE_REQ": "Please select an existing section (sectionId) or provide a new section (newSection), and enter the control name.",
    "VALID_WEIGHTAGE_MUST_BE_PROVIDED": "Please provide a valid weightage.",
    "CONTROL_UPDATE_REQUIRED": "Please provide at least one of these to update: name, description, or deployment points.",
}

# ID and file input rules
REQUEST_VALIDATION_MESSAGES = {
    "INVALID_FRAMEWORK_CATEGORY_ID_FORMAT": "The framework category ID is not in a valid format.",
    "ONE_OR_MORE_PROVIDED_FRAMEWORK_IDS_ARE_I": "One or more framework IDs are invalid. Please check them and try again.",
    "AT_LEAST_ONE_FILE_REQUIRED": "Please upload at least one file.",
}

VALIDATION_MESSAGES = merge_message_groups(
    FIELD_VALIDATION_MESSAGES,
    FRAMEWORK_CODE_VALIDATION_MESSAGES,
    FRAMEWORK_NAME_VALIDATION_MESSAGES,
    CONTROL_VALIDATION_MESSAGES,
    REQUEST_VALIDATION_MESSAGES,
)


# =============================================================================
# FRAMEWORKS
# =============================================================================

# Framework: view, list, create, update, delete
FRAMEWORK_GENERAL_MESSAGES = {
    "FRAMEWORK_RETRIEVED_SUCCESS": "Framework loaded successfully.",
    "USER_FRAMEWORKS_RETRIEVED": "Your frameworks loaded successfully.",
    "NO_FRAMEWORKS_MATCH_CRITERIA": "No frameworks match your search. Try changing or clearing your filters.",
    "NO_USER_FRAMEWORKS": "You haven't uploaded any frameworks yet. Upload your first framework to get started.",
    "FRAMEWORK_CREATED_SUCCESSFULLY": "Framework created successfully.",
    "FRAMEWORK_UPDATED_SUCCESSFULLY": "Framework updated successfully.",
    "FRAMEWORK_DELETED_SUCCESSFULLY": "Framework deleted successfully.",
    "FRAMEWORK_NOT_FOUND": "We couldn't find this framework. It may have been removed.",
    "FRAMEWORKS_NOT_FOUND": "We couldn't find the requested frameworks.",
    "FRAMEWORK_VERSION_NOT_FOUND": "No framework version found for the provided job ID. Please check the job ID and try again.",
    "USER_ID_REQUIRED": "User ID (_id) is required to sync.",
    "INVALID_PATCH_TYPE": "Invalid patch type. Choose either 'minor' or 'major'.",
    "FRAMEWORK_VERSION_NOT_FOUND_IN_FRAMEWORK": "Version {version} not found in this framework.",
    "FRAMEWORK_VERSION_NO_CONTROLS": "Version {version} does not have any controls.",
    "FRAMEWORK_VERSION_NO_SECTIONS": "Version {version} does not have any sections.",
    "INVALID_METADATA_JSON_FORMAT": "Invalid metadata JSON format: {error}",
    "FRAMEWORK_VERSION_ALREADY_EXISTS": "A framework with this version ({version}) already exists.",
    "FRAMEWORK_FILE_ALREADY_UPLOADED": "This file has already been uploaded as version {version}. Please upload a different file.",
}

# Framework: what the user is (not) allowed to do
FRAMEWORK_PERMISSION_MESSAGES = {
    "FRAMEWORK_ACCESS_DENIED": "You don't have permission to access this framework. Please contact your administrator.",
    "YOU_DON_T_HAVE_PERMISSION_TO_UPDATE_THIS": "You don't have permission to update this framework.",
    "YOU_DON_T_HAVE_PERMISSION_TO_MODIFY_THIS": "You don't have permission to modify this framework.",
    "CANNOT_DELETE_APPROVED_FRAMEWORK": "Approved frameworks can't be deleted.",
    "CANNOT_DELETE_FRAMEWORK_HAS_DEPENDENCIES": "Cannot delete this framework because related data ({reasons}) is linked to it. Please remove or revoke the linked assignments first.",
    "CANNOT_EDIT_CONTROLS_IN_APPROVED_FRAMEWO": "Controls can't be edited in an approved framework.",
    "CANNOT_DELETE_CONTROLS_FROM_APPROVED_FRA": "Controls can't be deleted from an approved framework.",
}

# Framework files: upload, view, delete and file-level permissions
FRAMEWORK_FILE_MESSAGES = {
    "FRAMEWORK_FILES_RETRIEVED_SUCCESSFULLY": "Framework files loaded successfully.",
    "FRAMEWORK_FILE_RETRIEVED_SUCCESSFULLY": "Framework file loaded successfully.",
    "FAILED_TO_SAVE_FILE": "We couldn't save the file. Please try again.",
    "FILE_NOT_FOUND": "We couldn't find this file.",
    "FILE_NOT_FOUND_ON_DISK": "This file is missing from storage. Please re-upload it or contact support.",
    "FILE_ON_DISK_NOT_FOUND": "This file is missing from storage. Please re-upload it or contact support.",
    "INVALID_FRAMEWORK_ID_OR_FILE_ID": "Invalid framework_id or file_id",
    "INVALID_FRAMEWORK_ID_OR_MERGE_EXTRACTION_ID": "Invalid framework_id or merge_extraction_id",
    "FRAMEWORK_NOT_FOUND_ID": "Framework not found: {id}",
    "FILE_NOT_FOUND_IN_FRAMEWORK": "File not found in framework: {fileId}",
    "MERGE_NOT_FOUND": "Merge not found: {id}",
    "MERGE_HAS_NO_HASHES": "Merge '{id}' has no hashes",
    "YOU_DON_T_HAVE_PERMISSION_TO_ACCESS_THIS": "You don't have permission to access this file.",
    "YOU_DON_T_HAVE_PERMISSION_TO_ACCESS_THES": "You don't have permission to access these files.",
    "YOU_DON_T_HAVE_PERMISSION_TO_DELETE_THIS": "You don't have permission to delete this file.",
    "CANNOT_DELETE_FILES_FROM_APPROVED_FRAMEW": "Files can't be deleted from an approved framework.",
}

# Framework documents (AI extraction data) and their controls
FRAMEWORK_DOCUMENT_MESSAGES = {
    "DOCUMENT_NOT_FOUND": "We couldn't find this document.",
    "DOCUMENT_EXTRACTION_ID_NOT_FOUND": "We couldn't find an extraction ID for this document.",
    "DOCUMENT_EXTRACTION_DATA_NOT_FOUND": "We couldn't find extraction data for this document.",
    "AI_EXTRACTION_NOT_FOUND": "We couldn't find AI extraction data for this version. Please make sure processing has finished.",
    "MERGE_DOCUMENT_NOT_COMPLETED": "The merge extraction isn't complete yet. Please download the report after it finishes.",
    "DOCUMENT_CONTROL_NOT_FOUND": "We couldn't find this control in the document.",
    "DOCUMENT_CONTROL_ADDED_SUCCESS": "Control added to the document successfully.",
    "DOCUMENT_CONTROL_UPDATED_SUCCESS": "Control updated in the document successfully.",
    "DOCUMENT_CONTROL_DELETED_SUCCESS": "Control deleted from the document successfully.",
}

# Controls inside a framework version: add, edit, delete, weightage
FRAMEWORK_CONTROL_MESSAGES = {
    "CONTROL_ID_ALREADY_EXISTS": "Control ID {controlId} already exists. Please use a different control ID.",
    "CONTROL_ID_ALREADY_EXISTS_IN_VERSION": "A control with ID {controlId} already exists in this version.",
    "CONTROL_ADDED_SUCCESS": "Control added to section {sectionId} in version {version}.",
    "CONTROL_NOT_FOUND": "Control {controlId} was not found in version {version}.",
    "CONTROL_UPDATED_SUCCESS": "Control {controlId} updated in version {version}.",
    "CONTROL_DELETED_SUCCESS": "Control {controlId} deleted from version {version}.",
    "CONTROL_CUSTOM_ONLY": "Only custom controls can be edited. Standard framework controls can't be changed.",
    "CONTROL_DELETE_CUSTOM_ONLY": "Only custom controls can be deleted. Standard framework controls can't be removed.",
    "VERSION_NO_CONTROLS": "No controls found in version {version}.",
    "NO_CONTROLS_FOUND": "No matching controls were found in this version.",
    "CONTROL_WEIGHTAGE_INVALID": "Please provide a valid weightage.",
    "CONTROL_NOT_APPLICABLE_WEIGHTAGE_ERROR": "Weightage can't be changed for a control marked as not applicable. Please mark it applicable first.",
    "CONTROL_WEIGHTAGE_UPDATED_SUCCESS": "Weightage for control {controlId} updated successfully.",
}

# Marking controls applicable / not applicable
FRAMEWORK_APPLICABILITY_MESSAGES = {
    "CONTROL_APPLICABILITY_UPDATED_SUCCESS": "Control {controlId} marked as {status}.",
    "CONTROL_IDS_REQUIRED": "Please select at least one control.",
    "APPLICABILITY_REQUIRED": "is_applicable must be true or false.",
}

# Sections inside a framework version
FRAMEWORK_SECTION_MESSAGES = {
    "SECTION_ID_NAME_REQUIRED": "Section ID and control name are required.",
    "SECTION_NOT_FOUND": "Section {sectionId} was not found in version {version}.",
    "NEW_SECTION_EMPTY": "Please enter a name for the new section.",
    "SECTION_ALREADY_EXISTS": 'A section named "{sectionName}" already exists. Please choose a different name.',
    "SECTION_ID_EXISTS": 'A section with the generated ID "{sectionId}" already exists. Please use a different section name.',
}

# Expert review request and outcome (return / reject)
FRAMEWORK_REVIEW_MESSAGES = {
    "ONLY_OWN_FRAMEWORKS": "You can request a review only for frameworks that you uploaded.",
    "REVIEW_ALREADY_REQUESTED": "A review has already been requested for this framework.",
    "EXPERT_NOT_FOUND": "We couldn't find this expert, or the expert is not active.",
    "REVIEW_REQUESTED": "Expert review requested successfully.",
    "REVIEW_NOT_REQUESTED": "A review hasn't been requested for this framework, or it has already been reviewed.",
    "FRAMEWORK_RETURNED": "Framework returned to the uploader for revision.",
    "COMMENTS_REQUIRED_REJECTION": "Please add comments explaining why you are rejecting this framework.",
    "FRAMEWORK_REJECTED": "Framework rejected successfully.",
    "FRAMEWORK_IS_ALREADY_REJECTED": "This framework is already rejected.",
}

# Framework approval and AI-processing checks before approval
FRAMEWORK_APPROVAL_MESSAGES = {
    "FRAMEWORK_APPROVED": "Framework approved and deployed successfully.",
    "FRAMEWORK_IS_ALREADY_APPROVED": "This framework is already approved.",
    "ONLY_THE_USER_WHO_UPLOADED_THE_FRAMEWORK": "Only the user who uploaded this framework can approve it.",
    "FRAMEWORK_MUST_BE_UPLOADED_TO_AI_BEFORE": "Please upload this framework to AI for processing before approving it.",
    "FRAMEWORK_AI_PROCESSING_IS_IN_PROGRESS_P": "AI is still processing this framework. Please wait until it finishes and try again.",
    "FRAMEWORK_AI_PROCESSING_FAILED": "AI processing failed for this framework. Please try again or re-upload the files.",
    "CONTROL_INVALID_WEIGHTAGE_FOR_APPROVAL": "Control '{label}' must have a valid weightage between 1 and 10 before approval.",
}

# Internal field-name constants (not user-facing messages - do not reword)
FRAMEWORK_FIELD_NAME_CONSTANTS = {
    "APPROVAL": "approval",
    "TENANTID": "tenantId",
    "SECTIONID": "sectionId",
    "ID": "id",
}

FRAMEWORK_WORKFLOW_MESSAGES = {
    "CATEGORY_NOT_FOUND": "Framework category was not found.",
    "CATEGORY_INACTIVE": "Framework category is inactive.",
    "GLOBAL_EXPERT_UPLOAD_ONLY": "Only a global expert can upload frameworks.",
    "CATEGORY_ACCESS_DENIED": "You do not have approved access to this framework category.",
    "GLOBAL_EXPERT_MANAGE_ONLY": "Only a global expert can manage framework documents.",
    "FRAMEWORK_ADMIN_ONLY": "Only framework administrators can manage this framework.",
    "FRAMEWORK_OWNER_ONLY": "You do not have permission to manage this framework.",
    "APPROVED_FRAMEWORK_IMMUTABLE": "Approved frameworks cannot be changed.",
    "APPROVED_FRAMEWORK_UPDATE_DENIED": "Approved frameworks cannot be updated.",
    "APPROVED_FRAMEWORK_CONTROLS_DENIED": "Approved framework controls cannot be edited.",
    "MERGE_BEFORE_CONTROL_EDIT": "Merge the completed document extractions before editing controls.",
    "FRAMEWORK_CODE_REQUIRED": "frameworkCode is required.",
    "FRAMEWORK_TYPE_INVALID": "frameworkType must be either 'custom' or 'industry'.",
    "FRAMEWORK_DOCUMENT_REQUIRED": "At least one document file is required.",
    "DELETE_FILE_IDS_INVALID": "deleteFileIds must be a list of document IDs.",
    "MERGE_BEFORE_APPROVAL": "Framework controls must be merged before approval.",
    "FRAMEWORK_DOCUMENT_BEFORE_APPROVAL": "Framework must contain at least one document before approval.",
    "EXTRACTIONS_BEFORE_APPROVAL": "All document extractions must complete before framework approval.",
    "APPROVED_CATEGORY_UNAVAILABLE": "Framework category is unavailable or inactive.",
    "SECTION_CONTROL_INPUT_REQUIRED": "sectionId or newSection and name are required.",
    "SECTION_NOT_FOUND_SIMPLE": "Section not found.",
    "SECTION_NAME_REQUIRED_SIMPLE": "Enter a section name.",
    "SECTION_ALREADY_EXISTS_SIMPLE": "Section already exists.",
    "CONTROL_NAME_EMPTY": "Control name cannot be empty.",
    "CONTROL_WEIGHTAGE_NON_NEGATIVE": "A non-negative weightage is required.",
    "CONTROL_ADDED": "Control added successfully.",
    "CONTROL_UPDATED": "Control updated successfully.",
    "CONTROL_DELETED": "Control deleted successfully.",
    "CONTROL_WEIGHTAGE_UPDATED": "Control weightage updated successfully.",
    "SECTION_UPDATED": "Section updated successfully.",
    "INVALID_UPDATE_METADATA": "Invalid metadata JSON: {error}",
    "UNKNOWN_DOCUMENT_IDS": "Unknown document IDs: {ids}",
    "INVALID_CONTROL_WEIGHTAGE": "Control '{control}' has invalid weightage.",
}

FRAMEWORK_MESSAGES = merge_message_groups(
    FRAMEWORK_GENERAL_MESSAGES,
    FRAMEWORK_PERMISSION_MESSAGES,
    FRAMEWORK_FILE_MESSAGES,
    FRAMEWORK_DOCUMENT_MESSAGES,
    FRAMEWORK_CONTROL_MESSAGES,
    FRAMEWORK_APPLICABILITY_MESSAGES,
    FRAMEWORK_SECTION_MESSAGES,
    FRAMEWORK_REVIEW_MESSAGES,
    FRAMEWORK_APPROVAL_MESSAGES,
    FRAMEWORK_FIELD_NAME_CONSTANTS,
    FRAMEWORK_WORKFLOW_MESSAGES,
)


# =============================================================================
# FRAMEWORK ASSIGNMENT
# =============================================================================

# Assignment lists and empty states
ASSIGNMENT_LIST_MESSAGES = {
    "NO_FRAMEWORKS_FOR_REVIEW": "No frameworks are assigned to you for review right now.",
    "ASSIGNED_FRAMEWORKS_RETRIEVED": "{status} frameworks loaded successfully.",
    "NO_ASSIGNED_FRAMEWORKS": "No {status} frameworks found for your organization yet.",
    "NO_ASSIGNED_FRAMEWORKS_SEARCH": "No assigned frameworks match your search. Try changing or clearing your filters.",
    "NO_FINALIZED_ASSIGNMENTS_ASSIGNED_TO_AUDITOR": "No finalized framework assignments are assigned to you. Please contact your organization administrator to assign you as an auditor.",
    "NO_FINALIZED_ASSIGNMENTS_IN_ORGANIZATION": "No finalized framework assignments are available in your organization yet.",
    "NO_ACTIVE_FINALIZED_ASSIGNMENTS": "No active finalized framework assignments are available for upload.",
    "FINALIZED_ASSIGNMENTS_RETRIEVED": "Finalized assignments retrieved.",
}

# Assignment lookup, revoke and finalize
ASSIGNMENT_STATUS_MESSAGES = {
    "ASSIGNMENT_NOT_FOUND": "We couldn't find this framework assignment.",
    "ASSIGNMENT_ALREADY_REVOKED": "This framework assignment is already revoked.",
    "ASSIGNMENT_REVOKED_SUCCESS": "Framework assignment revoked successfully.",
    "FRAMEWORK_ASSIGNMENT_ALREADY_FINALIZED": "This framework assignment is already finalized.",
    "CANNOT_MODIFY_FINALIZED": "This framework version is finalized and can't be modified.",
    "INVALID_ASSIGNMENT_STATUS_FILTER": "Invalid assignment status. Choose either 'assigned' or 'revoked'.",
    "INVALID_FINALIZATION_STATUS_FILTER": "Invalid finalization status. Choose either 'finalized' or 'pending'.",
    "INVALID_SUBSCRIPTION_STATUS_FILTER": "Invalid subscription status. Choose active, expired, scheduled, revoked, or incomplete.",
}

# Who can approve, reject or finalize assigned frameworks
ASSIGNMENT_PERMISSION_MESSAGES = {
    "FRAMEWORK_ASSIGNMENT_FINALIZE_DENIED": "Access denied. You don't have permission to finalize framework versions.",
    "ONLY_ASSIGNED_FRAMEWORKS": "You can only approve frameworks that are assigned to you.",
    "ONLY_REJECT_ASSIGNED": "You can only reject frameworks that are assigned to you.",
    "ASSIGNED_USER_MUST_BE_INTERNAL_EXPERT": "The assigned user must be an internal expert.",
}

# Assigning frameworks to a organization: required input and organization checks
ASSIGNMENT_REQUEST_MESSAGES = {
    "ORGANIZATIONID_TENANTID_AND_FRAMEWORKIDS_NON": "organizationId, tenantId, and frameworkIds (at least one) are required.",
    "ORGANIZATION_ORGANIZATION_NOT_FOUND": "We couldn't find this organization organization.",
    "ORGANIZATION_ORGANIZATION_IS_NOT_ACTIVE": "This organization organization is not active. Please activate it and try again.",
    "CANNOT_ASSIGN_UNAPPROVED_FRAMEWORKS": "Cannot assign unapproved frameworks: {names}",
    "FRAMEWORK_VERSIONS_ALREADY_ASSIGNED": "The following framework versions are already assigned: {names}",
}

# Assignment control operations
ASSIGNMENT_CONTROL_MESSAGES = {
    "SECTION_ID_NAME_REQUIRED": "Please select an existing section (sectionId) or provide a new section (newSection), and enter the control name.",
    "CONTROL_ID_ALREADY_EXISTS": "Control ID {controlId} already exists. Please use a different control ID.",
    "CONTROL_ADDED_SUCCESS": "Control added to section {sectionId} in version {version}.",
    "CONTROL_NOT_FOUND": "Control {controlId} was not found in version {version}.",
    "CONTROL_UPDATED_SUCCESS": "Control {controlId} updated in version {version}.",
    "CONTROL_DELETED_SUCCESS": "Control {controlId} deleted from version {version}.",
    "CONTROL_CUSTOM_ONLY": "Only custom controls can be edited. Standard framework controls can't be changed.",
    "CONTROL_DELETE_CUSTOM_ONLY": "Only custom controls can be deleted. Standard framework controls can't be removed.",
    "CONTROL_UPDATE_REQUIRED": "Please provide at least one of these to update: name, description, or deployment points.",
    "CONTROL_WEIGHTAGE_INVALID": "Please provide a valid weightage.",
    "CONTROL_WEIGHTAGE_UPDATED_SUCCESS": "Weightage for control {controlId} updated successfully.",
    "AI_EXTRACTION_NOT_FOUND": "We couldn't find AI extraction data for this version. Please make sure processing has finished.",
}

# Assignment section operations
ASSIGNMENT_SECTION_MESSAGES = {
    "NEW_SECTION_EMPTY": "Please enter a name for the new section.",
    "SECTION_ALREADY_EXISTS": 'A section named "{sectionName}" already exists. Please choose a different name.',
    "SECTION_ID_EXISTS": 'A section with the generated ID "{sectionId}" already exists. Please use a different section name.',
    "SECTION_NOT_FOUND": "Section {sectionId} was not found in version {version}.",
    "VERSION_NO_CONTROLS": "No controls found in version {version}.",
}

ASSIGNMENT_WORKFLOW_GUARD_MESSAGES = {
    "ORG_AUDITOR_ONLY": "Only organization auditors can manage assigned frameworks.",
    "ORG_SPECIALIST_OR_APPROVER_ONLY": "Only the assigned Org Framework Specialist, Org Expert, or Org Auditor can manage controls.",
    "TENANT_CONTEXT_REQUIRED": "A tenant context is required.",
    "ORG_ADMIN_ONLY": "Only organization administrators can assign or revoke frameworks.",
    "ORG_ACCESS_DENIED": "You do not have access to this organization.",
    "ASSIGNMENT_SCOPE_DENIED": "You do not have access to this assigned framework.",
    "REVOKED_ASSIGNMENT_UNAVAILABLE": "Revoked framework assignments are unavailable.",
    "REVOKED_ASSIGNMENT_IMMUTABLE": "Revoked framework assignments cannot be modified.",
    "ACTIVE_ASSIGNMENT_REQUIRED": "Only active framework assignments can be modified.",
    "ASSIGNMENT_FINALIZED_IMMUTABLE": "Finalized framework assignments cannot be modified.",
    "ASSIGNMENT_REVOKED_CANNOT_FINALIZE": "Revoked framework assignments cannot be finalized.",
    "ACTIVE_ASSIGNMENT_FINALIZE_REQUIRED": "Only active framework assignments can be finalized.",
    "APPLICABLE_CONTROL_REQUIRED": "At least one control must remain applicable.",
    "APPLICABLE_CONTROL_FINALIZE_REQUIRED": "At least one control must remain applicable before finalization.",
    "CONTROL_SECTION_NAME_REQUIRED": "A valid sectionId and control name are required.",
    "CONTROL_WEIGHTAGE_REQUIRED": "A weightage object is required.",
    "CONTROL_IDS_APPLICABILITY_REQUIRED": "controlIds and is_applicable are required.",
    "CONTROLS_NOT_FOUND": "No controls found.",
    "ASSIGNED_CONTROL_NOT_FOUND": "Control not found.",
    "FRAMEWORK_ASSIGNMENT_FINALIZED_SUCCESS": "Framework assignment finalized successfully.",
    "FRAMEWORK_ASSIGNMENT_DELETED_SUCCESS": "Framework assignment deleted successfully.",
    "FRAMEWORK_MERGE_REQUIRED_FOR_ASSIGNMENT": "Framework '{name}' must be merged before assignment.",
    "CANNOT_DELETE_ACTIVE_ASSIGNMENT": "Cannot delete active framework assignment. You must revoke the assignment first.",
    "CANNOT_DELETE_ASSIGNMENT_HAS_DEPENDENCIES": "Cannot delete this framework assignment because related deployment framework ({reasons}) is linked to it. Please remove or delete the linked deployment framework first.",
}

FRAMEWORK_ASSIGNMENT_MESSAGES = merge_message_groups(
    ASSIGNMENT_LIST_MESSAGES,
    ASSIGNMENT_STATUS_MESSAGES,
    ASSIGNMENT_PERMISSION_MESSAGES,
    ASSIGNMENT_REQUEST_MESSAGES,
    ASSIGNMENT_CONTROL_MESSAGES,
    ASSIGNMENT_SECTION_MESSAGES,
    ASSIGNMENT_WORKFLOW_GUARD_MESSAGES,
)


# =============================================================================
# DEPLOYMENT DOCUMENTS
# =============================================================================

DEPLOYMENT_DOCUMENT_MESSAGES = {
    "INVALID_DEPLOYMENT_DOCUMENT_ID": "Invalid deployment document ID",
    "DEPLOYMENT_DOCUMENT_NOT_FOUND_ID": "Deployment Document not found: {id}",
    "NO_FILE_IN_DEPLOYMENT_DOCUMENT": "No file found in deployment document: {id}",
    "DEPLOYMENT_DOCUMENT_RETRIEVED_SUCCESSFULLY": "Deployment document retrieved successfully",
    "EXTRACTION_RESET_REQUEUED": "Deployment Document extraction reset and re-queued",
}

# =============================================================================
# DOCUMENT EXTRACTIONS
# =============================================================================

DOCUMENT_EXTRACTION_MESSAGES = {
    "INVALID_FILE_HASH": "Invalid file_hash",
    "NO_EXTRACTION_FOR_HASH": "No extraction found for file hash: {hash}",
    "EXTRACTION_ALREADY_IN_PROGRESS": "Extraction already in progress",
    "FRAMEWORK_EXTRACTION_STARTED": "Framework extraction started",
    "DEPLOYMENT_FRAMEWORK_EXTRACTION_STARTED": "Deployment Framework extraction started",
    "DEPLOYMENT_PACKAGE_MERGE_STARTED": "Deployment package merge started",
    "DEPLOYMENT_DOCUMENT_EXTRACTION_STARTED": "Deployment Document extraction started",
    "EXTRACTION_DATA_RETRIEVED": "Document extraction data retrieved successfully",
    "RETRIEVED_N_EXTRACTIONS": "Retrieved {count} document extractions",
    "EXTRACTION_RESET_READY_FOR_RETRY": "Extraction reset to pending and ready for retry",
    "INVALID_EXTRACTION_ID": "Invalid extraction_id",
    "EXTRACTION_NOT_FOUND_ID": "Extraction not found: {id}",
    "AI_EXTRACTION_IN_PROGRESS": "AI extraction in progress",
    "DF_AI_EXTRACTION_IN_PROGRESS": "Deployment framework AI extraction in progress",
    "DD_AI_EXTRACTION_IN_PROGRESS": "Deployment document AI extraction in progress",
    "EXTRACTION_RESET_QUEUED_RETRY": "Extraction reset and queued for retry",
    "EXTRACTION_RESET_FOR_RETRY": "Extraction reset for retry",
    "DD_EXTRACTION_RESET_FOR_RETRY": "Deployment document extraction reset for retry",
    "DOCUMENT_UPLOADED": "Document uploaded",
    "EXTRACTION_IN_PROGRESS": "Extraction in progress",
    "EXTRACTION_FAILED": "Extraction failed",
    "FRAMEWORK_AI_EXTRACTION_IN_PROGRESS": "Framework ai extraction in progress",
    "FRAMEWORK_AI_EXTRACTION_COMPLETED": "Framework ai extraction completed",
    "DEPLOYMENT_FRAMEWORK_AI_EXTRACTION_IN_PROGRESS": "Deployment framework ai extraction in progress",
    "FAILED_TO_EXTRACT_TEXT": "Failed to extract text from document",
    "NO_EXTRACTED_SECTIONS": "No extracted sections found",
    "DEPLOYMENT_DOCUMENT_AI_EXTRACTION_IN_PROGRESS": "Deployment document ai extraction in progress",
    "NO_TEXT_EXTRACTED": "No text extracted from document",
    "DEPLOYMENT_DOCUMENT_AI_EXTRACTION_COMPLETED": "Deployment document AI extraction completed",
    "PROCESSING": "Processing...",
    "MERGE_COMPLETED": "Merge completed",
    "MERGE_COMPLETED_SUCCESSFULLY": "Merge completed successfully",
    "OPENAI_API_KEY_NOT_SET": "OPENAI_API_KEY environment variable not set",
    "FRAMEWORK_HAS_NO_DOCUMENTS": "Framework has no active documents to merge.",
    "DOCUMENT_EXTRACTION_FAILED_BEFORE_MERGE": "Cannot merge controls: one or more documents failed extraction. Retry extraction before merging.",
    "DOCUMENT_EXTRACTION_PENDING_BEFORE_MERGE": "Cannot merge controls: one or more documents are still processing extraction. Please wait until all extractions are completed.",
}

# =============================================================================
# AI ANALYSIS & COMPARISON / GAP
# =============================================================================

AI_ANALYSIS_MESSAGES = {
    "INVALID_FRAMEWORK_OR_PACKAGE": "Invalid deployment_framework_id or package_version",
    "PACKAGE_VERSION_CANNOT_BE_EMPTY": "Package version cannot be empty",
    "INVALID_COMPARISON_ID": "Invalid comparison_id",
    "INVALID_GAP_ID": "Invalid gap_id",
    "COMPARISON_STARTED_SUCCESS": "Comparison started successfully",
    "COMPARISON_RETRIEVED_SUCCESS": "Comparison retrieved successfully",
    "COMPARISON_DELETED_SUCCESS": "Comparison deleted successfully",
    "RETRIEVED_N_COMPARISONS": "Retrieved {count} comparisons",
    "GAP_ANALYSIS_STARTED_SUCCESS": "Gap analysis started successfully",
    "GAP_ANALYSIS_RETRIEVED_SUCCESS": "Gap analysis retrieved successfully",
    "GAP_ANALYSIS_DELETED_SUCCESS": "Gap analysis deleted successfully",
    "RETRIEVED_N_GAP_ANALYSES": "Retrieved {count} gap analyses",
    "THRESHOLDS_DEFAULT": "Thresholds (using defaults)",
    "THRESHOLDS_RETRIEVED_SUCCESS": "Thresholds retrieved successfully",
    "THRESHOLDS_CREATED_SUCCESS": "Thresholds created successfully",
    "THRESHOLDS_UPDATED_SUCCESS": "Thresholds updated successfully",
    "THRESHOLDS_NOT_FOUND": "Thresholds configuration not found.",
    "THRESHOLDS_DELETED_SUCCESS": "Thresholds configuration deleted successfully",
}

# =============================================================================
# COMPLIANCE AGENT
# =============================================================================

COMPLIANCE_AGENT_MESSAGES = {
    "RETURNED_N_AGENTS": "Returned {count} agents",
    "RETURNED_N_UPLOADS": "Returned {count} uploads",
    "RETURNED_N_COMPLIANCE_ANALYSES": "Returned {count} deployment compliance analyses",
    "RETURNED_N_DOCUMENTS_WITH_ANALYSES": "Returned {count} documents with their compliance analyses",
    "NO_COMPLIANCE_ANALYSIS_FOR_CONTROL": "No compliance analysis found for control '{control_id}'",
    "FOUND_COMPLIANCE_ANALYSIS_FOR_CONTROL": "Found compliance analysis for control '{control_id}'",
    "SERVICE_STATUS": "Service status",
    "EVALUATION_STARTED_BACKGROUND": "Compliance evaluation started in background",
    "INVALID_JSON_BODY": "Invalid JSON body",
    "NO_DEPLOYMENT_DOCUMENT_FOUND": "No DeploymentDocument found in database to evaluate compliance.",
    "NO_DEPLOYMENT_DOCUMENTS_FOUND": "No DeploymentDocuments found in database to evaluate compliance.",
    "BULK_EVALUATION_STARTED_BACKGROUND": "Compliance evaluation started in background for {count} documents",
    "FAILED_TO_START_BULK_EVALUATION": "Failed to start bulk evaluation: {error}",
}

# =============================================================================
# EVIDENCE COLLECTOR
# =============================================================================

EVIDENCE_COLLECTOR_MESSAGES = {
    "DEVICE_NOT_FOUND": "Device not found",
    "SEND_STATUS_INVALID": "send_status must be 'sent' or 'failed'",
    "INVITATIONS_RETRIEVED_SUCCESS": "Endpoint invitations retrieved successfully",
    "REMOTE_AGENT_SCRIPT_NOT_FOUND": "remote agent script not found on server",
    "ENFORCEMENT_SCRIPT_NOT_FOUND": "enforcement script not found on server",
    "UNLOCK_SCRIPT_NOT_FOUND": "unlock script not found on server",
    "NO_TENANT_ASSOCIATED_WITH_USER": "No tenant is associated with the authenticated user.",
    "FAILED_TO_SEND_EMAIL": "Failed to send email. Check SMTP configuration and server logs.",
    "UPLOADED_FILE_EMPTY": "The uploaded file is empty.",
    "EXCEL_NO_WORKSHEETS": "The Excel file contains no worksheets.",
    "UNSUPPORTED_FILE_FORMAT": "Unsupported file format. Upload a .csv, .xlsx or .xls file.",
    "UNABLE_TO_READ_FILE": "Unable to read the uploaded file. Check that it is a valid CSV or Excel file.",
    "UPLOADED_FILE_CORRUPTED": "The uploaded file is invalid or corrupted.",
    "UPLOADED_FILE_NO_HEADER": "The uploaded file has no header row.",
    "FILE_NO_RECIPIENT_ROWS": "The file contains no recipient rows.",
    "MERGE_ID_NOT_LIVE_FRAMEWORK": "merge_id is not a LIVE framework of your organisation",
    "INSTALLER_NOT_FOUND": "installer not found on server",
    "LINUX_AGENT_SCRIPT_NOT_FOUND": "linux agent script not found on server",
    "REMOTE_AGENT_SCRIPT_NOT_FOUND_RESPONSE": "Remote agent script was not found.",
    "ENFORCEMENT_SCRIPT_NOT_FOUND_RESPONSE": "Enforcement script was not found.",
    "UNLOCK_SCRIPT_NOT_FOUND_RESPONSE": "Unlock script was not found.",
    "EMAIL_SEND_FAILED_RESPONSE": "The setup email could not be sent.",
    "EMAIL_TENANT_MISSING_RESPONSE": "The authenticated user has no tenant.",
    "BULK_UPLOAD_INVALID_RESPONSE": "The upload is invalid or contains no usable recipient rows.",
    "BULK_RECIPIENT_INVALID_RESPONSE": "One or more recipient rows have invalid data.",
    "PENDING_REGISTRATION_NOT_FOUND_RESPONSE": "No pending assignment or matching deployment point was found.",
    "MERGE_OUT_OF_TENANT_SCOPE_RESPONSE": "The merge document is outside the caller's tenant scope.",
    "SECTION_OR_CONTROL_NOT_FOUND_RESPONSE": "The requested section or control was not found.",
    "INSTALLER_NOT_FOUND_RESPONSE": "The installer executable was not found.",
    "LINUX_AGENT_SCRIPT_NOT_FOUND_RESPONSE": "The Linux remote agent script was not found.",
    "SETUP_EMAIL_SENT_TO": "Setup email sent to {email}",
    "BULK_ROW_EMAIL_MISSING": "Row {row_number}: email is missing.",
    "BULK_ROW_EMAIL_INVALID": "Row {row_number}: invalid email address.",
    "BULK_EMAIL_COLUMN_MISSING": "Missing email column. Expected reciever_email, receiver_email, email or to.",
    "BULK_RECIPIENTS_INVALID": "Some rows have invalid recipient data. No emails were sent.",
    "EMAIL_SENT_SUCCESS": "Email sent successfully",
    "EMAIL_SEND_FAILED": "Failed to send email",
    "EMAIL_PROCESSING_FAILED": "Failed to process or send invitation",
    "PENDING_REGISTRATION_NOT_FOUND": "No pending registration found for '{email}' - was it set at send-agent-email time?",
    "DEPLOYMENT_POINT_SLOT_NOT_FOUND": "section '{section_id}' / control '{control_id}' has no empty slot left, or was not found in merge document '{merge_id}'",
    "DEPLOYMENT_POINT_NOT_FOUND": "section '{section_id}' / control '{control_id}' not found in merge document '{merge_id}'",
    "PENDING_MACHINE_REGISTERED": "Machine registered from pending assignment",
    "MACHINE_REGISTERED": "Machine registered as a deployment point",
    "NO_LOGS_FOUND": "No logs found",
    "REPORT_GENERATED": "Report generated successfully",
    "REPORT_NOT_FOUND": "Report not found",
    "NO_FILES_FOUND": "No files found",
    "FILE_NOT_FOUND": "File not found",
    "CONFIGURATION_SAVED": "Configuration saved successfully",
    "AWS_EXPECTED_BUCKET_OWNER_REQUIRED": "AWS_EXPECTED_BUCKET_OWNER must be configured with the 12-digit account ID that owns the S3 bucket.",
    "NO_ACCESS_TO_RESOURCE": "You do not have access to this resource",
    "TENANT_NOT_YOUR_ORGANIZATION": "tenant_id is not your organisation",
    "TENANT_DOES_NOT_MATCH_MERGE_ID": "tenant_id does not match the framework of merge_id",
}

# =============================================================================
# NOTIFICATIONS
# =============================================================================

NOTIFICATION_MESSAGES = {
    "UNSUPPORTED_NOTIFICATION_EVENT": "Unsupported notification event.",
    "SENDER_NOT_AUTHORIZED_FOR_EVENT": "Sender is not authorized for this notification event.",
    "RECIPIENT_NOT_FOUND_OR_INACTIVE": "Notification recipient was not found or is inactive.",
    "NOTIFICATION_NOT_FOUND": "Notification not found.",
    "NOTIFICATION_MARKED_AS_READ": "Notification marked as read.",
    "ALL_NOTIFICATIONS_MARKED_AS_READ": "All notifications marked as read.",
    "NOTIFICATION_DELETED_SUCCESS": "Notification deleted successfully.",
}

# =============================================================================
# INBOX & FRAMEWORK TRACKING
# =============================================================================

INBOX_MESSAGES = {
    "ASSIGN_FRAMEWORK_ROLES_TITLE": "Assign Framework Roles — {framework_name}",
    "ASSIGN_FRAMEWORK_ROLES_TITLE_FALLBACK": "Assign Framework Roles",
    "ASSIGN_FRAMEWORK_ROLES_DESCRIPTION": (
        "Assign the users responsible for assessment, evidence collection, and compliance "
        "reporting for this framework."
    ),
    "SUMMARY_RETRIEVED": "Inbox summary retrieved.",
    "ITEMS_RETRIEVED": "Inbox items retrieved.",
    "TASKS_RETRIEVED": "Inbox tasks retrieved.",
    "REQUESTS_RETRIEVED": "Inbox requests retrieved.",
    "ACTIVITY_RETRIEVED": "Inbox activity retrieved.",
    "TASK_RETRIEVED": "Inbox task retrieved.",
    "TASK_NOT_FOUND": "Inbox task not found.",
    "TASK_FORBIDDEN": "You are not authorized to access this inbox task.",
    "TASK_STARTED": "Task acknowledged and marked in progress.",
    "TASK_DISMISSED": "Task dismissed.",
    "TASK_INVALID_TRANSITION": "This task cannot transition from its current state.",
    "TASK_NOT_DISMISSIBLE": "Only informational tasks can be dismissed.",
    "ASSIGNMENT_REVOKED_READ_ONLY": "Assignment revoked. Operational actions remain read-only.",
    "SUBSCRIPTION_EXPIRED_READ_ONLY": "Subscription expired. Operational writes remain locked until renewed.",
}

FRAMEWORK_TRACKING_MESSAGES = {
    "LIST_RETRIEVED": "Tracked frameworks retrieved.",
    "DETAIL_RETRIEVED": "Framework lifecycle retrieved.",
    "NOT_FOUND": "Tracked framework not found.",
    "FORBIDDEN": "You are not authorized to view this tracked framework.",
}
