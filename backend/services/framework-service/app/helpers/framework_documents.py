"""Small helpers for framework document collections and merged controls."""

from __future__ import annotations

from typing import Any

from fastapi import UploadFile
from sqlalchemy import select
from vora_shared import file_storage
from vora_shared.ids import new_id
from vora_shared.models.document_extraction import DocumentExtraction
from vora_shared.models.framework import FrameworkDocumentEntry
from vora_shared.models.framework_merge import FrameworkMerge


def document_dict(document: Any) -> dict[str, Any]:
    if isinstance(document, dict):
        return dict(document)
    return FrameworkDocumentEntry.model_validate(document).model_dump(mode="json")


def document_list(framework) -> list[dict[str, Any]]:
    return [document_dict(item) for item in (framework.documents or [])]


def document_models(framework) -> list[FrameworkDocumentEntry]:
    return [FrameworkDocumentEntry.model_validate(item) for item in (framework.documents or [])]


async def extraction_status(session, document: dict[str, Any]) -> str:
    extraction_id = document.get("aiExtractionId")
    extraction = await session.get(DocumentExtraction, extraction_id) if extraction_id else None
    if extraction is None:
        extraction = (
            await session.execute(
                select(DocumentExtraction).where(DocumentExtraction.fileHash == document["fileHash"])
            )
        ).scalar_one_or_none()
    return (extraction.aiExtraction or {}).get("status", "pending") if extraction else "pending"


async def merged_controls(session, framework):
    merge = await session.get(FrameworkMerge, framework.mergeId) if framework.mergeId else None
    if not merge:
        return None, None
    payload = merge.controls or {}
    return merge, payload.get("controls_data", [])


async def save_uploads(
    uploads: list[UploadFile], uploaded_by: str, framework_version: str, existing: list[dict[str, Any]]
):
    entries: list[dict[str, Any]] = []
    paths: list[str] = []
    hashes = {item.get("fileHash") for item in existing}
    for upload in uploads:
        entry, path, file_hash, failure = await _save_upload(upload, uploaded_by, framework_version, hashes)
        if failure:
            _cleanup(paths)
            return [], [], failure
        entries.append(entry)
        paths.append(path)
        hashes.add(file_hash)
    return entries, paths, None


async def _save_upload(upload, uploaded_by, framework_version, existing_hashes):
    if not upload.filename:
        return None, None, None, "No file uploaded"
    content = await upload.read()
    failure = _validate_upload(upload.filename, content, existing_hashes)
    if failure:
        return None, None, None, failure
    file_hash = file_storage.calculate_bytes_hash(content)
    path_info = file_storage.generate_framework_file_path(upload.filename, uploaded_by, framework_version)
    if not file_storage.save_file(content, path_info.absolute_path):
        return None, None, None, "Failed to save file"
    return (
        _document_entry(upload, content, file_hash, path_info.absolute_path, uploaded_by),
        path_info.absolute_path,
        file_hash,
        None,
    )


def _validate_upload(filename, content, existing_hashes):
    validation = file_storage.validate_uploaded_file(filename, len(content))
    if not validation.get("isValid"):
        return validation.get("message")
    if file_storage.calculate_bytes_hash(content) in existing_hashes:
        return "This document has already been uploaded to the framework."
    return None


def _document_entry(upload, content, file_hash, path, uploaded_by=None):
    return FrameworkDocumentEntry(
        fileId=new_id(),
        originalFileName=upload.filename,
        fileUrl=str(path),
        fileHash=file_hash,
        fileSize=len(content),
        fileType=file_storage.normalize_file_type(upload.content_type, upload.filename),
        uploadedBy=str(uploaded_by) if uploaded_by else None,
    ).model_dump(mode="json")


def _cleanup(paths: list[Any]) -> None:
    for path in paths:
        file_storage.delete_file(path)
