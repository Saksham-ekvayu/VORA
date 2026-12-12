"""Framework creation, update, and deletion helpers."""

import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from vora_shared import data_format, file_storage
from vora_shared import messages as msg
from vora_shared.framework_access import is_framework_approved
from vora_shared.messages import format_message
from vora_shared.models.framework import Approval, Framework
from vora_shared.models.framework_assignment import FrameworkAssignment
from vora_shared.models.framework_merge import FrameworkMerge, find_merge_by_hashes
from vora_shared.models.user import User
from vora_shared.notifications import NotificationContent, schedule_notifications
from vora_shared.responses import error, success
from vora_shared.roles import ROLE_SUPERADMIN

from app.helpers import framework_access_helper as access_helper
from app.helpers import framework_documents, framework_helper

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FrameworkLifecycleNotification:
    event_type: str
    title: str
    action: str
    framework_id: str
    framework_name: str
    framework_version: str


async def create_framework(session, metadata_text: str, files, user):
    metadata, failure = _parse_create_metadata(metadata_text)
    if failure:
        return failure
    failure = _validate_create_request(metadata, files)
    if failure:
        return failure
    failure = await access_helper.validate_category_access(session, metadata.get("frameworkCategoryId"), user)
    if failure:
        return failure
    entries, saved_paths, upload_failure = await framework_documents.save_uploads(
        files, str(user.id), metadata.get("frameworkVersion") or "1.0.0", []
    )
    if upload_failure:
        return error(upload_failure, 400)
    framework = _new_framework(metadata, entries, user.id)
    doc_hashes = [entry["fileHash"] for entry in entries if entry.get("fileHash")]
    existing_merge = await find_merge_by_hashes(session, doc_hashes)
    if existing_merge:
        framework.mergeId = existing_merge.id
    return await _persist_new_framework(session, framework, entries, saved_paths, user)


def _parse_create_metadata(metadata_text: str):
    try:
        return framework_helper.parse_upload_metadata(metadata_text), None
    except (ValueError, TypeError) as exc:
        return {}, error(
            format_message(msg.FRAMEWORK_MESSAGES["INVALID_METADATA_JSON_FORMAT"], error=str(exc)),
            400,
        )


def _validate_create_request(metadata: dict[str, Any], files):
    if not metadata.get("frameworkCode"):
        return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_CODE_REQUIRED"], 400)
    if metadata.get("frameworkType") not in {"custom", "industry"}:
        return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_TYPE_INVALID"], 400)
    if not files:
        return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_DOCUMENT_REQUIRED"], 400)
    if not metadata.get("frameworkCategoryId"):
        return error(msg.FRAMEWORK_MESSAGES["INVALID_FRAMEWORK_CATEGORY_ID_FORMAT"], 400)
    return None


def _new_framework(metadata, entries, user_id: str) -> Framework:
    return Framework(
        frameworkName=metadata.get("frameworkName") or "Untitled Framework",
        frameworkVersion=metadata.get("frameworkVersion") or "1.0.0",
        frameworkCategoryId=str(metadata["frameworkCategoryId"]),
        frameworkCode=metadata["frameworkCode"],
        frameworkType=metadata["frameworkType"],
        uploadedBy=user_id,
        documents=entries,
        approval=Approval().model_dump(mode="json"),
    )


async def _persist_new_framework(session, framework, entries, saved_paths, user):
    try:
        session.add(framework)
        await session.flush()
        await session.refresh(framework)
    except IntegrityError:
        logger.exception("[CREATE-FRAMEWORK] IntegrityError during persist")
        await session.rollback()
        _delete_files(saved_paths)
        return error(
            format_message(
                msg.FRAMEWORK_MESSAGES["FRAMEWORK_VERSION_ALREADY_EXISTS"],
                version=framework.frameworkVersion,
            ),
            409,
        )
    return success(
        _created_payload(framework, entries, user),
        msg.FRAMEWORK_MESSAGES["FRAMEWORK_CREATED_SUCCESSFULLY"],
    )


def _created_payload(framework, entries, user):
    return {
        "id": str(framework.id),
        "frameworkName": framework.frameworkName,
        "frameworkVersion": framework.frameworkVersion,
        "frameworkCode": framework.frameworkCode,
        "frameworkType": framework.frameworkType,
        "documents": entries,
        "uploadedBy": data_format.format_uploaded_by(user, user.id),
        "approval": framework.approval,
        "createdAt": framework.createdAt,
    }


async def _prepare_framework_update(session, framework_id: str, metadata_text, user):
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return None, error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"], 404)
    failure = _validate_framework_update(framework, user)
    if failure:
        return None, failure
    metadata, delete_ids, failure = _parse_update_metadata(metadata_text)
    if failure:
        return None, failure
    failure = await access_helper.validate_category_access(
        session, metadata.get("frameworkCategoryId", framework.frameworkCategoryId), user
    )
    if failure:
        return None, failure
    failure = await _validate_update_metadata(session, framework, metadata)
    if failure:
        return None, failure
    return (framework, metadata, delete_ids), None


async def update_framework(session, framework_id: str, metadata_text, files, user):
    prepared, failure = await _prepare_framework_update(session, framework_id, metadata_text, user)
    if failure:
        return None, failure
    framework, metadata, delete_ids = prepared

    doc_result, failure = await _process_documents_update(
        files,
        str(user.id),
        metadata.get("frameworkVersion") or framework.frameworkVersion,
        framework,
        delete_ids,
    )
    if failure:
        return None, failure
    remaining, entries, saved_paths, removed_paths = doc_result
    await _apply_framework_update(session, framework, metadata, remaining, entries)
    return {
        "payload": _updated_payload(framework),
        "paths_to_delete": removed_paths,
        "saved_paths": saved_paths,
    }, None


async def _validate_update_metadata(session, framework, metadata):
    new_type = metadata.get("frameworkType")
    if new_type and new_type not in {"custom", "industry"}:
        return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_TYPE_INVALID"], 400)

    new_version = metadata.get("frameworkVersion")
    if new_version and new_version != framework.frameworkVersion:
        category_id = metadata.get("frameworkCategoryId", framework.frameworkCategoryId)
        existing = (
            await session.execute(
                select(Framework).where(
                    Framework.frameworkCategoryId == str(category_id),
                    Framework.frameworkVersion == new_version,
                    Framework.id != framework.id,
                )
            )
        ).scalar_one_or_none()
        if existing:
            return error(
                format_message(
                    msg.FRAMEWORK_MESSAGES["FRAMEWORK_VERSION_ALREADY_EXISTS"],
                    version=new_version,
                ),
                409,
            )
    return None


async def _process_documents_update(files, user_id: str, version: str, framework, delete_ids: set[str]):
    current_documents, failure = _documents_to_remove(framework, delete_ids)
    if failure:
        return None, failure
    remaining = [item for item in current_documents if str(item.get("fileId")) not in delete_ids]
    if not remaining and not files:
        return None, error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_DOCUMENT_REQUIRED"], 400)
    entries, saved_paths, upload_failure = await framework_documents.save_uploads(
        files, user_id, version, remaining
    )
    if upload_failure:
        status_code = 409 if "already been uploaded" in upload_failure else 400
        return None, error(upload_failure, status_code)
    removed_paths = _removed_paths(current_documents, delete_ids)
    return (remaining, entries, saved_paths, removed_paths), None


def _validate_framework_update(framework, user):
    failure = access_helper.require_framework_manager(user)
    if failure:
        return failure
    if is_framework_approved(framework):
        return error(msg.FRAMEWORK_MESSAGES["APPROVED_FRAMEWORK_UPDATE_DENIED"], 403)
    return None


def _parse_update_metadata(metadata_text):
    try:
        metadata = framework_helper.parse_upload_metadata(metadata_text) if metadata_text else {}
    except (ValueError, TypeError) as exc:
        message = format_message(msg.FRAMEWORK_MESSAGES["INVALID_UPDATE_METADATA"], error=str(exc))
        return {}, set(), error(message, 400)
    delete_ids = metadata.pop("deleteFileIds", []) or []
    if not isinstance(delete_ids, list) or not all(isinstance(value, str) for value in delete_ids):
        return {}, set(), error(msg.FRAMEWORK_MESSAGES["DELETE_FILE_IDS_INVALID"], 400)
    return metadata, set(delete_ids), None


def _documents_to_remove(framework, delete_ids: set[str]):
    documents = [dict(item) for item in (framework.documents or []) if isinstance(item, dict)]
    unknown = delete_ids - {str(item.get("fileId")) for item in documents}
    if unknown:
        message = format_message(
            msg.FRAMEWORK_MESSAGES["UNKNOWN_DOCUMENT_IDS"], ids=", ".join(sorted(unknown))
        )
        return [], error(message, 404)
    return documents, None


def _removed_paths(documents, delete_ids: set[str]) -> list[str]:
    return [item["fileUrl"] for item in documents if str(item.get("fileId")) in delete_ids]


async def _apply_framework_update(session, framework, metadata, remaining, entries):
    framework.documents = remaining + entries
    framework_helper.update_framework_metadata(metadata, framework)
    current_hashes = [doc["fileHash"] for doc in framework.documents if doc.get("fileHash")]
    existing_merge = await find_merge_by_hashes(session, current_hashes)
    framework.mergeId = existing_merge.id if existing_merge else None
    framework.updatedAt = framework_helper.now()


def _updated_payload(framework):
    return {
        "id": str(framework.id),
        "frameworkName": framework.frameworkName,
        "frameworkVersion": framework.frameworkVersion,
        "frameworkCode": framework.frameworkCode,
        "frameworkType": framework.frameworkType,
        "documents": framework.documents,
        "mergeId": framework.mergeId,
        "updatedAt": framework.updatedAt,
    }


def delete_framework_files(framework) -> list[str]:
    return [document["fileUrl"] for document in framework_documents.document_list(framework)]


def _delete_files(paths: list[str]) -> None:
    for path in paths:
        file_storage.delete_file(path)


async def delete_framework(session, framework_id: str, user):
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return None, None, error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"], 404)
    failure = _validate_framework_delete(framework, user)
    if failure:
        return None, None, failure
    failure = await _check_framework_assignment_dependencies(session, framework_id)
    if failure:
        return None, None, failure
    failure = await access_helper.validate_category_access(session, framework.frameworkCategoryId, user)
    if failure:
        return None, None, failure
    paths = delete_framework_files(framework)
    await session.delete(framework)
    return str(framework.id), paths, None


async def _check_framework_assignment_dependencies(session, framework_id: str):
    assignment_stmt = select(FrameworkAssignment).where(
        FrameworkAssignment.frameworkId == str(framework_id),
        FrameworkAssignment.isDeleted.is_(False),
    )
    assignment_res = await session.execute(assignment_stmt)
    linked_assignments = assignment_res.scalars().all()
    if linked_assignments:
        count = len(linked_assignments)
        reason_msg = f"{count} organization framework assignment{'s' if count > 1 else ''}"
        user_friendly_msg = format_message(
            msg.FRAMEWORK_MESSAGES["CANNOT_DELETE_FRAMEWORK_HAS_DEPENDENCIES"],
            reasons=reason_msg,
        )
        return error(user_friendly_msg, 400)
    return None


def _validate_framework_delete(framework, user):
    failure = access_helper.require_framework_manager(user)
    if failure:
        return failure
    if is_framework_approved(framework) and user.role != ROLE_SUPERADMIN:
        return error(msg.FRAMEWORK_MESSAGES["CANNOT_DELETE_APPROVED_FRAMEWORK"], 403)
    return None


async def approve_framework(session, framework_id: str, user):
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"], 404)
    merge, controls, failure = await _prepare_framework_approval(session, framework, user)
    if failure:
        return failure
    _approve_pending_points(controls)
    _save_approval(framework, merge, controls, user)
    return _approval_response(framework, user)


async def _prepare_framework_approval(session, framework, user):
    failure = access_helper.require_framework_manager(user)
    if failure is None:
        failure = await access_helper.validate_category_access(session, framework.frameworkCategoryId, user)
    if failure is None and is_framework_approved(framework):
        failure = error(msg.FRAMEWORK_MESSAGES["APPROVED_FRAMEWORK_IMMUTABLE"], 409)
    if failure:
        return None, None, failure

    merge, failure = await _load_approval_merge(session, framework)
    if failure is None:
        failure = await _validate_extractions_complete(session, framework)
    if failure:
        return None, None, failure

    controls = (merge.controls or {}).get("controls_data", [])
    invalid = framework_helper.invalid_control_weightage(controls)
    if invalid:
        message = format_message(
            msg.FRAMEWORK_MESSAGES["INVALID_CONTROL_WEIGHTAGE"],
            control=invalid.get("id") or invalid.get("name"),
        )
        return None, None, error(message, 400)
    return merge, controls, None


async def _load_approval_merge(session, framework):
    merge = await session.get(FrameworkMerge, framework.mergeId) if framework.mergeId else None
    if not merge:
        return None, error(msg.FRAMEWORK_MESSAGES["MERGE_BEFORE_APPROVAL"], 400)
    return merge, None


async def _validate_extractions_complete(session, framework):
    documents = framework_documents.document_list(framework)
    if not documents:
        return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_DOCUMENT_BEFORE_APPROVAL"], 400)
    for document in documents:
        status = await framework_documents.extraction_status(session, document)
        if status not in {"extracted", "completed"}:
            return error(msg.FRAMEWORK_MESSAGES["EXTRACTIONS_BEFORE_APPROVAL"], 400)
    return None


def _approve_pending_points(controls):
    for section in controls:
        for control in section.get("controls", []):
            for point in control.get("deployment_points", []):
                if point.get("status") == "pending":
                    point["status"] = "approved"


def _save_approval(framework, merge, controls, user):
    approval = Approval(status="approved", by=user.id, date=framework_helper.now(), remark=None)
    merge.controls = {**(merge.controls or {}), "controls_data": controls}
    framework.approval = approval.model_dump(mode="json")
    framework.updatedAt = framework_helper.now()


def _approval_response(framework, user):
    approval = framework.approval or {}
    payload = {
        "status": approval.get("status"),
        "by": {"id": str(user.id), "name": user.name, "email": user.email},
        "date": approval.get("date"),
    }
    return success(
        {"framework": {"id": str(framework.id), msg.FRAMEWORK_MESSAGES["APPROVAL"]: payload}},
        "Framework approved successfully",
    )


async def reject_framework(session, framework_id: str, user, reason: str | None):
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"], 404)
    failure = await _validate_framework_rejection(session, framework, user)
    if failure:
        return failure
    approval = Approval(
        status="rejected",
        by=user.id,
        date=framework_helper.now(),
        remark=reason or "No reason provided",
    )
    framework.approval = approval.model_dump(mode="json")
    framework.updatedAt = framework_helper.now()
    return success(
        {
            "framework": {
                "id": str(framework.id),
                "approval": {
                    "status": approval.status,
                    "by": {"id": str(user.id), "name": user.name, "email": user.email},
                    "date": approval.date,
                    "remark": approval.remark,
                },
            }
        },
        msg.FRAMEWORK_MESSAGES["FRAMEWORK_REJECTED"],
    )


async def _validate_framework_rejection(session, framework, user):
    failure = access_helper.require_framework_manager(user)
    if failure is None:
        failure = await access_helper.validate_category_access(session, framework.frameworkCategoryId, user)
    if failure is None and is_framework_approved(framework):
        failure = error(msg.FRAMEWORK_MESSAGES["APPROVED_FRAMEWORK_IMMUTABLE"], 409)
    if failure is None and framework_helper.approval_status(framework) == "rejected":
        failure = error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_IS_ALREADY_REJECTED"], 400)
    return failure


async def notify_superadmins(
    background_tasks,
    request,
    session,
    notification: FrameworkLifecycleNotification,
) -> None:
    """Notify all active superadmins about a framework lifecycle event."""
    recipient_ids = (
        (await session.execute(select(User.id).where(User.role == ROLE_SUPERADMIN, User.isActive.is_(True))))
        .scalars()
        .all()
    )
    schedule_notifications(
        background_tasks,
        request,
        (str(user_id) for user_id in recipient_ids),
        NotificationContent(
            event_type=notification.event_type,
            title=notification.title,
            message=f"{notification.action}: {notification.framework_name} (v{notification.framework_version}).",
        ),
    )
