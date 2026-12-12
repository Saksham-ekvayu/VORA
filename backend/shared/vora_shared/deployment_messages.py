"""Deployment-framework messages, grouped by workflow."""

from vora_shared.message_groups import merge_message_groups

DEPLOYMENT_LOOKUP_MESSAGES = {
    "DEPLOYMENT_FRAMEWORKS_RETRIEVED": "Deployment frameworks loaded successfully.",
    "USER_FRAMEWORKS_RETRIEVED": "Your frameworks loaded successfully.",
    "NO_FRAMEWORKS_MATCH_CRITERIA": "No frameworks match your search. Try changing or clearing your filters.",
    "NO_FRAMEWORKS_FOR_REVIEW": "No frameworks are assigned to you for review right now.",
    "NO_USER_FRAMEWORKS": "You haven't uploaded any frameworks yet. Upload your first framework to get started.",
    "DEPLOYMENT_FRAMEWORK_NOT_FOUND": "Deployment framework not found, or you don't have permission to access it.",
    "INVALID_DF_ID_PKG_VER_FILE_ID": "Invalid df_id, pkg_ver, or file_id",
    "INVALID_DF_ID_OR_PKG_VER": "Invalid df_id or pkg_ver",
    "DEPLOYMENT_FRAMEWORK_NOT_FOUND_ID": "Deployment Framework not found: {id}",
    "FRAMEWORK_NOT_FOUND": "We couldn't find this deployment framework. It may have been removed.",
    "DOCUMENT_NOT_FOUND": "We couldn't find this document.",
    "FILE_ON_DISK_NOT_FOUND": "This file is missing from storage. Please re-upload it or contact support.",
    "DOCUMENT_EXTRACTION_ID_NOT_FOUND": "We couldn't find an extraction ID for this document.",
    "DOCUMENT_EXTRACTION_DATA_NOT_FOUND": "We couldn't find extraction data for this document.",
    "INVALID_PATCH_TYPE": "Invalid patch type. Choose either 'minor' or 'major'.",
    "DOCUMENT_CONTROL_ADDED_SUCCESS": "Control added to the document successfully.",
    "DOCUMENT_CONTROL_UPDATED_SUCCESS": "Control updated in the document successfully.",
    "DOCUMENT_CONTROL_DELETED_SUCCESS": "Control deleted from the document successfully.",
    "DOCUMENT_CONTROL_NOT_FOUND": "We couldn't find this control in the document.",
    "SECTION_NAME_REQUIRED": "Section name is required.",
    "CANNOT_EDIT_SECTIONS_APPROVED_LIVE": "Cannot edit sections in an approved or live package.",
    "NO_DOCUMENTS_IN_PACKAGE": "No documents found in package {packageVersion}.",
    "SECTION_NOT_FOUND_IN_PACKAGE": "Section with ID {sectionId} not found in any document in package {packageVersion}.",
    "FRAMEWORK_VERSION_ALREADY_EXISTS": "A deployment framework for this framework version ({version}) already exists.",
    "CANNOT_DELETE_ONLY_PACKAGE": "Cannot delete the only package. Delete the entire framework instead.",
    "PACKAGE_DELETED_SUCCESS": "Package deleted successfully.",
    "PACKAGE_MUST_BE_APPROVED": "Package must be approved by an expert before deployment.",
    "PACKAGE_ALREADY_LIVE": "Package is already live.",
    "PACKAGE_LOCKED_FOR_REVIEW": "This package is locked once expert review is requested. Create a new patch to make changes.",
    "MISSING_UPLOADED_FILE_DATA": "Missing uploaded file data for add/replace document(s): {names}. Add operations require file upload in the same multipart request.",
    "NO_PATCH_CHANGES": "Add, replace, or remove a document before creating a patch.",
    "EMPTY_MINOR_PATCH": "A minor patch must contain at least one document.",
    "FAILED_TO_SAVE_FILE": "Failed to save file: {filename}.",
    "PACKAGE_VALIDATION_FAILED": "Package validation failed: {errors}.",
    "FRAMEWORK_PATCH_CREATED_SUCCESS": "Framework {patchType} patch created successfully.",
    "FRAMEWORK_DELETED_SUCCESS": "Framework deleted successfully.",
    "CLIENT_CONTROLS_RETRIEVED_SUCCESS": "Client controls retrieved successfully.",
    "CONTROL_POINT_PATH_REQUIRED": "packageVersion, controlId, pointId and path are required fields in the request body.",
    "CONTROL_POINT_PATH_SOURCE_REQUIRED": "packageVersion, path and source are required fields.",
    "MERGE_PENDING": "Merge pending",
    "MERGE_COMPLETED_SUCCESS": "Merge completed successfully",
    "COMPARISON_PENDING": "Comparison pending",
    "GAP_ANALYSIS_PENDING": "Gap analysis pending",
    "DEPLOYMENT_POINT_PATH_UPDATED_SUCCESS": "Deployment point path updated successfully",
    "BULK_UPDATED_DEPLOYMENT_POINTS_SUCCESS": "Bulk updated {count} deployment points successfully",
    "YOU_DON_T_HAVE_PERMISSION_TO_MODIFY_THIS": "You don't have permission to modify this",
    "CANNOT_DELETE_FRAMEWORK": "You don't have permission to delete this framework",
    "INITIAL_PACKAGE_DRAFT": "Initial package draft",
    "FILE_UPLOADED_SUCCESS": "File uploaded successfully",
    "ONLY_INTERNAL_AUDITORS_REQUEST_REVIEW": "Only internal auditors can request expert reviews",
    "EXPERT_NOT_IN_ORGANIZATION": "Expert not exist in your organization",
    "ONLY_INTERNAL_EXPERTS_REVIEW_PACKAGES": "Only internal experts can review deployment packages",
    "ONLY_INTERNAL_AUDITORS_DEPLOY_PACKAGES": "Only organization administrators can deploy deployment packages",
    "PACKAGE_DEPLOYED_SUCCESS": "Package deployed successfully",
    "ONLY_INTERNAL_EXPERTS_ADD_REMARKS": "Only internal experts can add review remarks",
    "REVIEW_REMARK_ADDED_SUCCESS": "Review remark added successfully",
    "GAP_REMARK_ADDED_SUCCESS": "Gap review remark added successfully",
    "FRAMEWORK_ACCESS_DENIED": "You don't have permission to access this framework. Please contact your administrator.",
    "FRAMEWORK_RETRIEVED_SUCCESS": "Framework loaded successfully.",
    "UPLOADED_FILES_PROCESSING_FAILED": "Uploaded files could not be processed.",
    "REVIEW_NOT_OPEN_OR_ALREADY_SUBMITTED": "Review has already been submitted or is not open; this package is read-only.",
    "INVALID_REVIEW_ACTION": "Invalid review action. Allowed actions are 'approve' and 'return'.",
    "COMMENTS_REQUIRED_ON_RETURN": "Comments are required when returning a package for revision.",
}

DEPLOYMENT_COMPARISON_MESSAGES = {
    "COMPARISON_REQUIRED_FIELDS": "Both deploymentControlsJobId and officialControlsJobId are required to start a comparison.",
    "COMPARISON_IN_PROGRESS": "A comparison is already running for this framework. Please wait for it to finish.",
    "COMPARISON_COMPLETED_RECENTLY": "A comparison was completed recently for this framework. Please check the existing results.",
    "COMPARISON_STARTED": "Framework comparison has started. Results will be available once it completes.",
    "COMPARISON_START_FAILED": "We couldn't start the framework comparison. Please try again.",
    "COMPARISON_INITIATE_FAILED": "We couldn't initiate the framework comparison. Please try again.",
    "COMPARISON_SERVICE_UNAVAILABLE": "The AI comparison service is currently unavailable. Please try again later.",
    "COMPARISON_SERVICE_ERROR": "The AI comparison service ran into an error. Please try again or contact support.",
    "COMPARISON_NOT_COMPLETED": "The comparison isn't complete yet. Please download the report after it finishes.",
}

DEPLOYMENT_GAP_MESSAGES = {
    "DEPLOYMENT_GAP_IN_PROGRESS": "A gap analysis is already running for this framework. Please wait for it to finish.",
    "DEPLOYMENT_GAP_COMPLETED_RECENTLY": "A gap analysis was completed recently for this framework. Please check the existing results.",
    "DEPLOYMENT_GAP_STARTED": "Gap analysis has started. Results will be available once it completes.",
    "DEPLOYMENT_GAP_START_FAILED": "We couldn't start the gap analysis. Please try again.",
    "DEPLOYMENT_GAP_INITIATE_FAILED": "We couldn't initiate the gap analysis. Please try again.",
    "DEPLOYMENT_GAP_SERVICE_UNAVAILABLE": "The gap analysis service is currently unavailable. Please try again later.",
    "DEPLOYMENT_GAP_SERVICE_ERROR": "The gap analysis service ran into an error. Please try again or contact support.",
    "GAP_ANALYSIS_NOT_COMPLETED": "The gap analysis isn't complete yet. Please download the report after it finishes.",
}

DEPLOYMENT_PACKAGE_MESSAGES = {
    "PACKAGE_NOT_FOUND": "We couldn't find this package.",
    "PACKAGE_VERSION_REQUIRED": "Please provide a package version.",
    "PACKAGE_MERGE_DOCUMENT_NOT_FOUND": "We couldn't find the merged document for this package.",
    "CONTROL_OR_DEPLOYMENT_POINT_NOT_FOUND": "We couldn't find this control or deployment point.",
    "PACKAGE_NOT_FOUND_IN_DF": "Package not found in deployment framework: {packageVersion}",
    "FILE_NOT_FOUND_IN_PACKAGE": "File not found in package: {fileId}",
    "AT_LEAST_ONE_FILE_REQUIRED": "Please upload at least one file.",
    "EXPERT_ID_REQUIRED": "Please select an expert.",
    "ASSIGNED_USER_MUST_BE_INTERNAL_EXPERT": "The assigned user must be an internal expert.",
}

DEPLOYMENT_PACKAGE_COMPARISON_MESSAGES = {
    "COMPARISON_NOT_COMPLETED_FOR_PACKAGE": "The comparison for this package version isn't complete or couldn't be found.",
    "PACKAGE_COMPARISON_DATA_NOT_FOUND": "We couldn't find comparison data for this package.",
    "CONTROL_ALIGNMENT_NOT_FOUND_COMPARISON": "We couldn't find this control's alignment in the comparison results.",
}

DEPLOYMENT_PACKAGE_GAP_MESSAGES = {
    "GAP_ANALYSIS_NOT_COMPLETED_FOR_PACKAGE": "The gap analysis for this package version isn't complete or couldn't be found.",
    "PACKAGE_GAP_ANALYSIS_DATA_NOT_FOUND": "We couldn't find gap analysis data for this package.",
    "POINT_ALIGNMENT_NOT_FOUND_GAP_ANALYSIS": "We couldn't find this point's alignment in the gap analysis results.",
}

DEPLOYMENT_ASSIGNMENT_GUARD_MESSAGES = {
    "ASSIGNED_FRAMEWORK_NOT_FOUND": "Assigned framework was not found for this organization.",
    "ASSIGNED_FRAMEWORK_REVOKED": "This framework assignment was revoked and is unavailable.",
    "ASSIGNED_FRAMEWORK_INACTIVE": "This framework assignment is not active.",
    "ASSIGNED_FRAMEWORK_NOT_FINALIZED": "Finalize the assigned framework before using it.",
    "ASSIGNED_FRAMEWORK_NOT_STARTED": "This framework subscription has not started yet.",
    "ASSIGNED_FRAMEWORK_EXPIRED": "This framework subscription has expired. Access is read-only.",
    "ASSIGNED_FRAMEWORK_SUBSCRIPTION_INCOMPLETE": "This framework subscription has an incomplete date range.",
}

DEPLOYMENT_FRAMEWORK_MESSAGES = merge_message_groups(
    DEPLOYMENT_LOOKUP_MESSAGES,
    DEPLOYMENT_COMPARISON_MESSAGES,
    DEPLOYMENT_GAP_MESSAGES,
    DEPLOYMENT_PACKAGE_MESSAGES,
    DEPLOYMENT_PACKAGE_COMPARISON_MESSAGES,
    DEPLOYMENT_PACKAGE_GAP_MESSAGES,
    DEPLOYMENT_ASSIGNMENT_GUARD_MESSAGES,
)
