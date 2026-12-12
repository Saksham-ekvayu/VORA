import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from fastapi import UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import file_storage
from vora_shared import messages as msg
from vora_shared.database import session_scope
from vora_shared.ids import is_valid_id
from vora_shared.messages import FRAMEWORK_MESSAGES, format_message
from vora_shared.models import (
    DeploymentFramework,
    DeploymentPackageMerge,
    DocumentExtraction,
    FrameworkAssignment,
    User,
)
from vora_shared.responses import error, forbidden
from vora_shared.roles import (
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_ORG_IT_ADMIN,
)
from vora_shared.security import RequestContext
from vora_shared.validators import validate_text_input

from app.helpers import deployment_framework_helpers as helpers
from app.helpers.assignment_access import (
    AssignmentAccessOptions,
    assigned_framework_error,
    check_auditor_ownership,
    new_deployment_assignment_error,
    resolve_assigned_expert,
)
from app.helpers.deployment_framework_control_helpers import (
    get_document_and_extraction,
    package_edit_error,
)
from app.helpers.deployment_framework_helpers import coerce_packages
from app.services import package_builder

__all__ = [
    "assigned_framework_error",
    "check_auditor_ownership",
    "new_deployment_assignment_error",
    "resolve_assigned_expert",
]

"""Route-focused helpers for deployment framework endpoints."""


logger = logging.getLogger("deployment_framework_router")
_RESOURCE_DEPLOYMENT_FRAMEWORK = "Deployment framework"
_RESOURCE_PACKAGE_VERSION = "Package version"
_EVIDENCE_OPERATOR_ROLES = {
    "primary_it_admin": ROLE_ORG_IT_ADMIN,
    "primary_specialist": ROLE_ORG_FRAMEWORK_SPECIALIST,
}


@dataclass(frozen=True)
class DocumentControlRequest:
    framework_id: str
    package_version: str
    file_id: str
    tenant_id: str
    user: Any


@dataclass(frozen=True)
class PatchValidationHooks:
    process_uploaded_files: Any
    check_missing_files: Any


@dataclass(frozen=True)
class ValidatedPatchRequest:
    framework: Any
    files: list[UploadFile]
    document_updates: list[dict[str, Any]]
    patch_type: str
    user_id: str
    framework_id: str
    validation_hooks: PatchValidationHooks


@dataclass(frozen=True)
class PackageReviewAction:
    action: str
    package: Any
    comments: str | None
    actor_id: str | None = None
    actor_role: str | None = None
    actor_name: str | None = None


def not_found(resource: str = "Resource"):
    return error(f"{resource} not found", 404)


async def _load_writable_framework(session: Any, framework_id: str, tenant_id: str, user: Any):
    framework = (
        await session.execute(
            select(DeploymentFramework).where(
                DeploymentFramework.id == str(framework_id),
                DeploymentFramework.tenantId == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not framework:
        return None, not_found(_RESOURCE_DEPLOYMENT_FRAMEWORK)
    failure = await assigned_framework_error(
        session,
        framework,
        tenant_id,
        AssignmentAccessOptions(for_write=True, user=user),
    )
    if failure:
        return None, failure
    return framework, None


async def load_writable_package_merge(
    session: Any, framework_id: str, tenant_id: str, package_version: str, user: Any
):
    """Load an editable framework package and its merge record for route handlers."""
    framework, failure = await _load_writable_framework(session, framework_id, tenant_id, user)
    if failure:
        return None, None, failure

    package = next(
        (item for item in coerce_packages(framework.packages) if item.packageVersion == package_version),
        None,
    )
    if not package:
        return framework, None, not_found(_RESOURCE_PACKAGE_VERSION)
    if not package.mergeDocument:
        return (
            framework,
            None,
            not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_MERGE_DOCUMENT_NOT_FOUND"]),
        )

    merge = await session.get(DeploymentPackageMerge, str(package.mergeDocument))
    if not merge:
        return (
            framework,
            None,
            not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_MERGE_DOCUMENT_NOT_FOUND"]),
        )
    return framework, merge, None


async def load_document_control_context(session: Any, request: DocumentControlRequest):
    """Load and validate the editable extraction containing a document's controls."""
    framework, failure = await _load_writable_framework(
        session, request.framework_id, request.tenant_id, request.user
    )
    if failure:
        return None, None, failure

    package = next(
        (
            item
            for item in coerce_packages(framework.packages)
            if item.packageVersion == request.package_version
        ),
        None,
    )
    if not package:
        return None, None, not_found(_RESOURCE_PACKAGE_VERSION)
    failure = package_edit_error(package)
    if failure:
        return None, None, failure

    result = await get_document_and_extraction(session, request.file_id, package)
    if result is None:
        return None, None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["DOCUMENT_NOT_FOUND"], 404)
    extraction, ai_data = result
    if extraction is None or ai_data is None:
        key = (
            "DOCUMENT_EXTRACTION_ID_NOT_FOUND" if extraction is None else "DOCUMENT_EXTRACTION_DATA_NOT_FOUND"
        )
        return None, None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES[key], 404)
    return extraction, ai_data, None


def utcnow() -> datetime:
    return datetime.now(UTC)


def _expert_assigned(pkg: Any, user_id: str) -> bool:
    review = getattr(pkg, "expertReview", None)
    return bool(review and str(getattr(review, "assignedExpert", "")) == user_id)


class FrameworkView:
    """Narrow framework packages without mutating the ORM object."""

    def __init__(self, framework: Any, packages: list[Any]) -> None:
        self._framework = framework
        self.packages = helpers.dump_packages(packages)
        latest = helpers.get_latest_package(packages)
        self.__dict__["currentPackageVersion"] = (
            latest.packageVersion if latest else getattr(framework, "currentPackageVersion", None)
        )

    def __getattr__(self, item: str) -> Any:
        return getattr(self._framework, item)


def filter_for_internal_expert(all_docs: list[Any], user_id: str) -> list[Any]:
    """Return views of frameworks narrowed to packages assigned to the expert.

    Returns `FrameworkView` instances instead of mutating the ORM objects —
    mutating `framework.packages` inside the caller's session_scope() block
    would be committed at session exit and silently drop other packages.
    """
    filtered: list[Any] = []
    for doc in all_docs:
        packages = coerce_packages(doc.packages)
        assigned = [p for p in packages if _expert_assigned(p, str(user_id))]
        if assigned:
            filtered.append(FrameworkView(doc, assigned))
    return filtered


def filter_for_user(all_docs: list[Any]) -> list[Any]:
    filtered = []
    for doc in all_docs:
        packages = coerce_packages(doc.packages)
        current = next(
            (p for p in packages if p.packageVersion == doc.currentPackageVersion),
            packages[0] if packages else None,
        )
        if current and current.expertReview and current.expertReview.status == "approved":
            filtered.append(doc)
    return filtered


async def load_visible_frameworks(session: Any, ctx: RequestContext) -> list[Any]:
    user = ctx.user
    statement = select(DeploymentFramework)
    if user.role != ROLE_ORG_EXPERT:
        statement = statement.where(DeploymentFramework.tenantId == ctx.tenant_id)
    frameworks = list((await session.execute(statement)).scalars().all())

    if user.role == ROLE_ORG_EXPERT:
        frameworks = filter_for_internal_expert(frameworks, str(user.id))
    elif user.role == ROLE_ORG_AUDITOR:
        # Auditor only sees deployment frameworks corresponding to their assigned framework assignments
        auditor_frameworks = []
        for doc in frameworks:
            is_owner = await check_auditor_ownership(
                session, str(doc.assignedFrameworkId or ""), str(ctx.tenant_id), str(user.id)
            )
            if is_owner:
                auditor_frameworks.append(doc)
        frameworks = auditor_frameworks
    elif user.role == "user":
        frameworks = filter_for_user(frameworks)

    visible_frameworks = []
    for framework in frameworks:
        tenant_id = ctx.tenant_id or framework.tenantId
        failure = await assigned_framework_error(
            session,
            framework,
            tenant_id,
            AssignmentAccessOptions(allow_revoked=True, allow_unfinalized=True),
        )
        if not failure:
            visible_frameworks.append(framework)
    return visible_frameworks


def filter_frameworks_by_search(frameworks: list[Any], search: str | None) -> list[Any]:
    if not search:
        return frameworks
    term = search.lower()
    return [
        framework
        for framework in frameworks
        if term in (framework.frameworkName or "").lower()
        or term in (framework.frameworkVersion or "").lower()
    ]


async def rename_section_in_package(
    session: Any, documents: list[Any], section_id: str, section_name: str
) -> dict[str, Any] | None:
    target_section = None
    for document in documents:
        extraction_id = (
            document.get("aiExtraction")
            if isinstance(document, dict)
            else getattr(document, "aiExtraction", None)
        )
        if not extraction_id:
            continue
        extraction = await session.get(DocumentExtraction, str(extraction_id))
        if not extraction or not extraction.aiExtraction:
            continue
        updated_section = rename_section_in_extraction(extraction, section_id, section_name)
        if updated_section and target_section is None:
            target_section = updated_section
    return target_section


def rename_section_in_extraction(
    extraction: DocumentExtraction, section_id: str, section_name: str
) -> dict[str, Any] | None:
    ai_data = dict(extraction.aiExtraction)
    controls = ai_data.get("controls", {})
    control_sections = controls.get("controls_data", [])
    target_section = None
    for section in control_sections:
        if str(section.get("id")) != str(section_id):
            continue
        section["name"] = section_name
        if target_section is None:
            target_section = section
    if target_section is None:
        return None
    controls["controls_data"] = control_sections
    ai_data["controls"] = controls
    extraction.aiExtraction = ai_data
    flag_modified(extraction, "aiExtraction")
    return target_section


async def build_validated_patch(
    request: ValidatedPatchRequest,
) -> tuple[dict[str, Any] | None, JSONResponse | None]:
    file_entries = await request.validation_hooks.process_uploaded_files(request.files)
    if isinstance(file_entries, JSONResponse):
        logger.error("[UPDATE-DEPLOYMENT-FRAMEWORK] File processing failed | id=%s", request.framework_id)
        return None, file_entries

    failure = _validate_patch_has_changes(request, file_entries)
    if failure:
        return None, failure
    result = _build_patch_result(request, file_entries)
    failure = _validate_built_patch(request, result, file_entries)
    if failure:
        return None, failure
    return result, None


def _validate_patch_has_changes(
    request: ValidatedPatchRequest, file_entries: list[dict[str, Any]]
) -> JSONResponse | None:
    has_document_changes = any(
        update.get("action") in ("add", "replace", "remove") for update in request.document_updates
    )
    if request.patch_type == "minor" and not file_entries and not has_document_changes:
        logger.warning(
            "[UPDATE-DEPLOYMENT-FRAMEWORK] No changes in minor patch | id=%s", request.framework_id
        )
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["NO_PATCH_CHANGES"], 400)
    return None


def _build_patch_result(request: ValidatedPatchRequest, file_entries: list[dict[str, Any]]) -> dict[str, Any]:
    builder = (
        package_builder.build_minor_patch
        if request.patch_type == "minor"
        else package_builder.build_major_patch
    )
    return builder(request.framework, file_entries, request.document_updates, request.user_id)


def _validate_built_patch(
    request: ValidatedPatchRequest,
    result: dict[str, Any],
    file_entries: list[dict[str, Any]],
) -> JSONResponse | None:
    if request.patch_type == "minor" and not result["newPackage"]["documents"]:
        logger.warning("[UPDATE-DEPLOYMENT-FRAMEWORK] Empty minor patch | id=%s", request.framework_id)
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["EMPTY_MINOR_PATCH"], 400)

    uploaded_files = {file["filename"]: file["content"] for file in file_entries}
    save_result = helpers.save_uploaded_files_for_package(
        request.framework, uploaded_files, result, request.user_id
    )
    if save_result.get("error"):
        logger.error(
            "[UPDATE-DEPLOYMENT-FRAMEWORK] Failed to save files | id=%s | error=%s",
            request.framework_id,
            save_result["filename"],
        )
        return error(
            format_message(
                msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FAILED_TO_SAVE_FILE"],
                filename=save_result["filename"],
            ),
            500,
        )

    missing_files_error = request.validation_hooks.check_missing_files(result["newPackage"]["documents"])
    if missing_files_error:
        logger.warning(
            "[UPDATE-DEPLOYMENT-FRAMEWORK] Missing files check failed | id=%s", request.framework_id
        )
        return missing_files_error

    validation = package_builder.validate_package(result["newPackage"])
    if not validation["isValid"]:
        logger.warning(
            "[UPDATE-DEPLOYMENT-FRAMEWORK] Package validation failed | id=%s | errors=%s",
            request.framework_id,
            validation["errors"],
        )
        return error(
            format_message(
                msg.DEPLOYMENT_FRAMEWORK_MESSAGES["PACKAGE_VALIDATION_FAILED"],
                errors=", ".join(validation["errors"]),
            ),
            400,
        )
    return None


async def validate_upload_assignment(
    assignment_id: str | None, tenant_id: str | None, user: Any = None
) -> JSONResponse | None:
    if not assignment_id:
        return None
    async with session_scope() as session:
        return await new_deployment_assignment_error(
            session,
            assignment_id,
            tenant_id,
            AssignmentAccessOptions(for_write=True, user=user),
        )


async def process_initial_upload_files(
    files: list[UploadFile], user_id: str, framework_version: str | None, version: str
) -> tuple[list[dict[str, Any]] | None, JSONResponse | None]:
    result = await helpers.process_uploaded_files(files, user_id, framework_version or "", version)
    if result.get("error"):
        return None, error(result["error"]["message"], result["error"]["status"])
    documents = [
        {
            **document,
            "uploadedBy": user_id,
            "uploadedAt": document.get("uploadedAt") or utcnow(),
        }
        for document in result["documentDataArray"]
    ]
    return documents, None


def delete_unreferenced_package_files(
    packages: list[Any], package_index: int, package_to_delete: Any
) -> None:
    remaining_file_urls = {
        document.fileUrl
        for index, package in enumerate(packages)
        if index != package_index
        for document in (package.documents or [])
        if document.fileUrl
    }
    for document in package_to_delete.documents or []:
        file_url = document.fileUrl
        if not file_url or file_url in remaining_file_urls:
            continue
        try:
            absolute_path = helpers.get_upload_file_path(file_url)
            if absolute_path:
                file_storage.delete_file(absolute_path)
        except (OSError, ValueError, RuntimeError):
            logger.exception("Failed to delete package file from disk")


async def find_review_expert(
    session: Any, expert_id: str, tenant_id: str
) -> tuple[User | None, JSONResponse | None]:
    expert = (
        await session.execute(select(User).where(User.id == str(expert_id), User.isActive.is_(True)))
    ).scalar_one_or_none()
    if not expert:
        return None, not_found(FRAMEWORK_MESSAGES["EXPERT_NOT_FOUND"])
    if expert.role != ROLE_ORG_EXPERT:
        return None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["ASSIGNED_USER_MUST_BE_INTERNAL_EXPERT"], 400)
    if expert.tenantId != tenant_id:
        return None, forbidden(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["EXPERT_NOT_IN_ORGANIZATION"])
    return expert, None


async def get_open_expert_review_package(
    session: Any,
    framework_id: str,
    tenant_id: str | None,
    package_version: str,
    user_id: str,
) -> tuple[Any | None, Any | None, JSONResponse | None]:
    framework = (
        await session.execute(
            select(DeploymentFramework).where(
                DeploymentFramework.id == str(framework_id),
                DeploymentFramework.tenantId == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not framework:
        return None, None, not_found(_RESOURCE_DEPLOYMENT_FRAMEWORK)
    assignment_failure = await assigned_framework_error(
        session, framework, tenant_id, AssignmentAccessOptions(for_write=True)
    )
    if assignment_failure:
        return None, None, assignment_failure

    packages = coerce_packages(framework.packages)
    package = next((item for item in packages if item.packageVersion == package_version), None)
    if not package:
        return None, None, not_found(_RESOURCE_PACKAGE_VERSION)
    if not package.expertReview or package.expertReview.status != "requested":
        return (
            None,
            None,
            error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["REVIEW_NOT_OPEN_OR_ALREADY_SUBMITTED"], 409),
        )
    if str(package.expertReview.assignedExpert or "") != str(user_id):
        return None, None, forbidden(FRAMEWORK_MESSAGES["ONLY_ASSIGNED_FRAMEWORKS"])
    return framework, package, None


def normalized_remark(comment: Any) -> str | None:
    if comment is None:
        return None
    if isinstance(comment, str):
        return comment
    return str(comment)


def validate_remark(comment: Any) -> JSONResponse | None:
    if not isinstance(comment, str):
        return None
    try:
        validate_text_input(comment, "Remark")
    except ValueError as exc:
        return error(str(exc), 400, "comment", comment)
    return None


def apply_package_review_action(
    review: PackageReviewAction,
) -> None:
    action = review.action
    found_package = review.package
    now = utcnow()
    existing_history = []
    if found_package.expertReview and getattr(found_package.expertReview, "history", None):
        existing_history = list(found_package.expertReview.history)

    action_key = "approved" if action == "approve" else "returned"
    history_entry = {
        "action": f"expert_{action_key}",
        "actorId": review.actor_id,
        "actorRole": review.actor_role,
        "actorName": review.actor_name,
        "comments": review.comments,
        "timestamp": now.isoformat(),
        "packageVersion": found_package.packageVersion,
    }
    existing_history.append(history_entry)

    if action == "approve":
        found_package.type = "pre-release"
        found_package.expertReview.status = "approved"
        found_package.expertReview.reviewedAt = now
        found_package.expertReview.comments = review.comments
        found_package.expertReview.history = existing_history
        found_package.updatedAt = now
    else:
        found_package.type = "pre-release"
        found_package.status = "returned"
        found_package.expertReview.status = "rejected"
        found_package.expertReview.reviewedAt = now
        found_package.expertReview.comments = review.comments
        found_package.expertReview.history = existing_history
        found_package.updatedAt = now


def validate_package_review_prerequisites(
    found_package: Any,
    user_id: str,
    comments: Any,
    action: str | None = None,
) -> JSONResponse | None:
    if not found_package.expertReview or found_package.expertReview.status != "requested":
        return error(FRAMEWORK_MESSAGES["REVIEW_NOT_REQUESTED"], 400)

    assigned_expert_id = (
        str(found_package.expertReview.assignedExpert) if found_package.expertReview.assignedExpert else None
    )
    if assigned_expert_id != str(user_id):
        return forbidden(msg.FRAMEWORK_ASSIGNMENT_MESSAGES["ONLY_ASSIGNED_FRAMEWORKS"])

    if action not in ("approve", "return"):
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["INVALID_REVIEW_ACTION"], 400)

    # Mandatory remarks for return, and validation for approve/return comments
    if action == "return" and (not comments or not str(comments).strip()):
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["COMMENTS_REQUIRED_ON_RETURN"], 400)

    if isinstance(comments, str) and comments.strip():
        try:
            validate_text_input(comments.strip(), "Comments")
        except ValueError as exc:
            return error(str(exc), 400, "comments", comments)

    return None


def validate_package_access(user_role: str, user_id: str, found_package: Any) -> JSONResponse | None:
    if user_role == ROLE_ORG_EXPERT:
        assigned_expert_id = (
            str(found_package.expertReview.assignedExpert)
            if found_package.expertReview and found_package.expertReview.assignedExpert
            else None
        )
        is_not_pending = (
            found_package.expertReview.status != "pending" if found_package.expertReview else False
        )
        if assigned_expert_id != str(user_id) or not is_not_pending:
            return not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])
    elif user_role == "user" and (
        not found_package.expertReview or found_package.expertReview.status != "approved"
    ):
        return error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_ACCESS_DENIED"], 403)
    return None


async def process_uploaded_files(files: list[UploadFile]) -> list[dict[str, Any]] | JSONResponse:
    file_entries = []
    for f in files:
        content = await f.read()
        validation = file_storage.validate_uploaded_file(f.filename or "", len(content))
        if not validation.get("isValid"):
            return error(
                str(validation.get("message") or "Invalid file"),
                int(validation.get("status") or 400),
            )
        file_entries.append({"filename": f.filename or "file", "content": content})
    return file_entries


def check_missing_files(new_package_documents: list[Any]) -> JSONResponse | None:
    missing_file_docs = [
        d
        for d in new_package_documents
        if not d.get("replicated") and (not d.get("fileUrl") or not d.get("fileHash"))
    ]
    if missing_file_docs:
        missing_names = ", ".join(
            str(d.get("originalFileName") or d.get("fileId")) for d in missing_file_docs
        )
        return error(
            format_message(
                msg.DEPLOYMENT_FRAMEWORK_MESSAGES["MISSING_UPLOADED_FILE_DATA"],
                names=missing_names,
            ),
            400,
        )
    return None


async def get_framework_for_update(session: Any, framework_id: str, tenant_id: str) -> Any | None:
    if is_valid_id(framework_id):
        return (
            await session.execute(
                select(DeploymentFramework).where(
                    DeploymentFramework.id == str(framework_id),
                    DeploymentFramework.tenantId == tenant_id,
                )
            )
        ).scalar_one_or_none()

    candidates = list(
        (await session.execute(select(DeploymentFramework).where(DeploymentFramework.tenantId == tenant_id)))
        .scalars()
        .all()
    )
    for fw in candidates:
        if helpers.find_framework_document(fw, framework_id):
            return fw
    return None


def update_framework_metadata(framework: Any, meta_dict: dict[str, Any]) -> None:
    if meta_dict.get("frameworkName"):
        framework.frameworkName = meta_dict["frameworkName"]
    if meta_dict.get("frameworkCode"):
        framework.frameworkCode = meta_dict["frameworkCode"]
    if meta_dict.get("frameworkVersion"):
        framework.frameworkVersion = meta_dict["frameworkVersion"]
    if meta_dict.get("frameworkId"):
        framework.frameworkId = meta_dict["frameworkId"]


def parse_metadata(metadata: str | None) -> dict[str, Any]:
    if not metadata:
        return {}

    try:
        return json.loads(metadata)
    except (ValueError, TypeError):
        return {}


def format_patch_response(framework: Any, new_package: Any, patch_type: str) -> dict[str, Any]:
    return {
        "id": (str(framework.id) if getattr(framework, "id", None) else None),
        "frameworkId": (str(framework.frameworkId) if getattr(framework, "frameworkId", None) else None),
        "frameworkName": framework.frameworkName,
        "frameworkCode": framework.frameworkCode,
        "frameworkVersion": framework.frameworkVersion,
        "currentPackageVersion": framework.currentPackageVersion,
        "packageVersion": new_package.packageVersion,
        "patchType": patch_type,
        "documentsCount": len(new_package.documents),
        "updatedAt": framework.updatedAt,
    }


async def validate_framework_get_access(
    session: Any, framework: DeploymentFramework, ctx: RequestContext
) -> JSONResponse | None:
    """Validate tenant, assignment status, and auditor ownership for GET /:id."""
    user = ctx.user
    if user.role != "global_expert" and framework.tenantId != ctx.tenant_id:
        logger.warning(
            "[GET-DEPLOYMENT-FRAMEWORK] Access denied for user | id=%s | user_id=%s", framework.id, user.id
        )
        return not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])

    assignment_failure = await assigned_framework_error(
        session,
        framework,
        ctx.tenant_id or framework.tenantId,
        AssignmentAccessOptions(allow_revoked=True, allow_unfinalized=True),
    )
    if assignment_failure:
        return assignment_failure

    if user.role == ROLE_ORG_AUDITOR:
        is_owner = await check_auditor_ownership(
            session,
            str(framework.assignedFrameworkId or ""),
            str(ctx.tenant_id or framework.tenantId),
            str(user.id),
        )
        if not is_owner:
            return not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])

    return None


def resolve_framework_detail_view(
    framework: DeploymentFramework, user: Any
) -> tuple[Any, JSONResponse | None]:
    """Resolve role-based view of deployment framework for GET /:id."""
    packages = coerce_packages(framework.packages)
    if user.role in ("global_expert", ROLE_ORG_EXPERT):
        assigned_packages = [p for p in packages if _expert_assigned(p, str(user.id))]
        if not assigned_packages:
            logger.warning(
                "[GET-DEPLOYMENT-FRAMEWORK] No assigned packages for expert | id=%s | user_id=%s",
                framework.id,
                user.id,
            )
            return None, not_found(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"])

        view_framework: Any = FrameworkView(framework, assigned_packages)
        return view_framework, None

    view_framework = framework
    current_package = helpers.get_current_package(framework)
    if user.role == "user" and (
        not current_package
        or not current_package.expertReview
        or current_package.expertReview.status != "approved"
    ):
        logger.warning(
            "[GET-DEPLOYMENT-FRAMEWORK] Package not approved for user | id=%s | user_id=%s",
            framework.id,
            user.id,
        )
        return None, error(msg.DEPLOYMENT_FRAMEWORK_MESSAGES["FRAMEWORK_ACCESS_DENIED"], 403)

    return view_framework, None


async def load_client_control_relations(
    session: Any, live_by_fw: list[tuple[DeploymentFramework, Any]]
) -> tuple[dict[str, DeploymentPackageMerge], dict[str, FrameworkAssignment]]:
    """Batch-load merge documents and framework assignments for live client controls."""
    merge_ids = [str(pkg.mergeDocument) for _, pkg in live_by_fw if pkg.mergeDocument]
    assignment_ids = [
        str(fw.assignedFrameworkId) for fw, _ in live_by_fw if getattr(fw, "assignedFrameworkId", None)
    ]

    merges: dict[str, DeploymentPackageMerge] = {}
    if merge_ids:
        merges_list = (
            (
                await session.execute(
                    select(DeploymentPackageMerge).where(DeploymentPackageMerge.id.in_(merge_ids))
                )
            )
            .scalars()
            .all()
        )
        merges = {str(m.id): m for m in merges_list}

    assignments: dict[str, FrameworkAssignment] = {}
    if assignment_ids:
        assignments_list = (
            (
                await session.execute(
                    select(FrameworkAssignment).where(FrameworkAssignment.id.in_(assignment_ids))
                )
            )
            .scalars()
            .all()
        )
        assignments = {str(a.id): a for a in assignments_list}

    return merges, assignments
