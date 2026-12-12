"""Framework document listing and file response helpers."""

from fastapi import Response
from vora_shared import file_storage
from vora_shared import messages as msg
from vora_shared.models.framework import Framework
from vora_shared.responses import error, success

from app.helpers import framework_access_helper as access_helper
from app.helpers import framework_documents


async def list_framework_files(session, framework_id: str, user):
    framework, failure = await _owned_framework(session, framework_id, user, "list")
    if failure:
        return failure
    files = [
        _format_file(document, index)
        for index, document in enumerate(framework_documents.document_models(framework), 1)
    ]
    return success(
        {"frameworkId": str(framework.id), "frameworkName": framework.frameworkName, "files": files},
        msg.FRAMEWORK_MESSAGES["FRAMEWORK_FILES_RETRIEVED_SUCCESSFULLY"],
    )


async def get_framework_file(session, framework_id: str, file_id: str, user):
    framework, failure = await _owned_framework(session, framework_id, user, "detail")
    if failure:
        return failure
    document, failure = _find_document(framework, file_id)
    if failure:
        return failure
    return success(
        {
            "frameworkId": str(framework.id),
            "frameworkName": framework.frameworkName,
            "file": _format_file_detail(document),
        },
        msg.FRAMEWORK_MESSAGES["FRAMEWORK_FILE_RETRIEVED_SUCCESSFULLY"],
    )


async def download_framework_file(session, framework_id: str, file_id: str):
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"], 404)
    document, failure = _find_document(framework, file_id)
    if failure:
        return failure
    file_bytes = file_storage.read_file(document.fileUrl)
    if file_bytes is None:
        return error(msg.FRAMEWORK_MESSAGES["FILE_NOT_FOUND_ON_DISK"], 404)
    return _attachment_response(file_bytes, document.originalFileName, document.fileType)


async def preview_framework_file(session, framework_id: str, file_id: str, user):
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"], 404)
    document, failure = _find_document(framework, file_id)
    if failure:
        return failure
    actual_path = file_storage.resolve_actual_file_path(document.fileUrl, str(user.id))
    if not actual_path or not file_storage.file_exists(actual_path):
        return error(msg.FRAMEWORK_MESSAGES["FILE_ON_DISK_NOT_FOUND"], 404)
    file_bytes = file_storage.read_file(actual_path)
    return Response(
        content=file_bytes,
        media_type=file_storage.PREVIEW_MIME_TYPES.get(
            (document.fileType or "").lower(), "application/octet-stream"
        ),
        headers={"Content-Disposition": f'inline; filename="{document.originalFileName}"'},
    )


async def _owned_framework(session, framework_id: str, user, permission: str):
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return None, error(msg.FRAMEWORK_MESSAGES["FRAMEWORK_NOT_FOUND"], 404)
    failure = await access_helper.validate_category_access(session, framework.frameworkCategoryId, user)
    if failure:
        key = (
            "YOU_DON_T_HAVE_PERMISSION_TO_ACCESS_THES"
            if permission == "list"
            else "YOU_DON_T_HAVE_PERMISSION_TO_ACCESS_THIS"
        )
        return None, error(msg.FRAMEWORK_MESSAGES[key], 403)
    return framework, None


def _find_document(framework, file_id: str):
    document = next(
        (item for item in framework_documents.document_models(framework) if str(item.fileId) == str(file_id)),
        None,
    )
    if not document:
        return None, error(msg.FRAMEWORK_MESSAGES["FILE_NOT_FOUND"], 404)
    return document, None


def _format_file(document, index: int):
    return {
        "id": index,
        "fileId": str(document.fileId) if document.fileId else None,
        "fileName": document.originalFileName,
        "fileSize": document.fileSize,
        "fileType": document.fileType,
        "uploadedAt": document.uploadedAt,
        "fileUrl": document.fileUrl,
    }


def _format_file_detail(document):
    return {key: value for key, value in _format_file(document, 1).items() if key != "id"}


def _attachment_response(file_bytes: bytes, filename: str, file_type: str):
    return Response(
        content=file_bytes,
        media_type=file_storage.CONTENT_TYPES.get(file_type, "application/octet-stream"),
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(file_bytes)),
        },
    )
