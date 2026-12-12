"""Database and response helpers for framework listing endpoints."""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from vora_shared import data_format
from vora_shared.database import session_scope
from vora_shared.models import FrameworkAccess, FrameworkCategory, User
from vora_shared.models.framework import Framework
from vora_shared.models.framework_merge import FrameworkMerge, find_merge_by_hashes
from vora_shared.query_builder import clamp_limit, clamp_page
from vora_shared.roles import ROLE_GLOBAL_EXPERT

from app.helpers import framework_documents, framework_helper
from app.helpers import framework_query_helper as queries


@dataclass(frozen=True)
class FrameworkDetailParts:
    uploader: User | None
    approver: User | None
    documents: list[dict[str, Any]]
    merge: FrameworkMerge | None
    sections: list[dict[str, Any]]


async def list_available_categories(session, user_id: str, options: dict[str, Any]):
    page, limit = _pagination(options.get("page"), options.get("limit"))
    requests = await _category_requests(session, user_id)
    statement = _category_statement(requests, options)
    total = await _count_rows(session, statement)
    categories = await _fetch_categories(session, statement, page, limit)
    creators = await _category_creators(session, categories)
    data = _format_categories(categories, creators, requests)
    return data, page, limit, total


def _pagination(page: int | None, limit: int | None) -> tuple[int, int]:
    return clamp_page(page or 1), clamp_limit(limit or 10)


async def _category_requests(session, user_id: str):
    return (
        (await session.execute(select(FrameworkAccess).where(FrameworkAccess.expertId == user_id)))
        .scalars()
        .all()
    )


def _category_statement(requests, options: dict[str, Any]):
    statement = select(FrameworkCategory)
    active = options.get("is_active")
    if active is not None:
        statement = statement.where(FrameworkCategory.isActive.is_(active.lower() == "true"))
    statement = queries.apply_category_access_filter(statement, options.get("access_status"), requests)
    statement = queries.apply_category_search(statement, options.get("search"))
    return queries.apply_category_sort(statement, options.get("sort_by"), options.get("sort_order"))


async def _count_rows(session, statement) -> int:
    return (
        await session.execute(select(func.count()).select_from(statement.order_by(None).subquery()))
    ).scalar_one()


async def _fetch_categories(session, statement, page: int, limit: int):
    return (await session.execute(statement.offset((page - 1) * limit).limit(limit))).scalars().all()


async def _category_creators(session, categories) -> dict[str, User]:
    creator_ids = {category.createdBy for category in categories if category.createdBy}
    if not creator_ids:
        return {}
    creators = (await session.execute(select(User).where(User.id.in_(list(creator_ids))))).scalars().all()
    return {creator.id: creator for creator in creators}


def _request_info(category_id: str, requests) -> dict[str, Any]:
    request = next((item for item in requests if str(item.frameworkCategoryId) == category_id), None)
    return {"hasRequested": bool(request), "status": request.status if request else None}


def _format_categories(categories, creators, requests) -> list[dict[str, Any]]:
    return [_format_category(category, creators, requests) for category in categories]


def _format_category(category, creators, requests) -> dict[str, Any]:
    request_info = _request_info(str(category.id), requests)
    return {
        "id": str(category.id),
        "code": category.code,
        "frameworkCategoryName": category.frameworkCategoryName,
        "description": category.description,
        "isActive": category.isActive,
        "createdBy": data_format.format_user_ref(creators.get(category.createdBy), category.createdBy),
        "createdAt": category.createdAt,
        "updatedAt": category.updatedAt,
        "hasRequested": request_info["hasRequested"],
        "requestStatus": request_info["status"],
    }


def category_empty_message(search: str | None) -> str:
    if search:
        return "No framework categories match your search criteria. Try adjusting your search terms."
    return "No framework categories are currently available. Please contact your administrator."


async def list_frameworks(session, user, options: dict[str, Any]):
    page, limit = _pagination(options.get("page"), options.get("limit"))
    statement = await _framework_statement(session, user, options)
    total = await _count_rows(session, statement)
    frameworks = await _fetch_frameworks(session, statement, page, limit)
    uploaders = await queries.load_users_by_id(session, {item.uploadedBy for item in frameworks})
    data = [await _format_framework(session, item, uploaders.get(item.uploadedBy)) for item in frameworks]
    return data, page, limit, total


async def _framework_statement(session, user, options: dict[str, Any]):
    statement = select(Framework)
    if user.role == ROLE_GLOBAL_EXPERT:
        category_ids = await _approved_category_ids(session, user.id)
        statement = queries.restrict_framework_categories(statement, category_ids)
    statement = queries.apply_approval_filter(statement, options.get("approval_status"))
    statement = queries.apply_framework_type_filter(statement, options.get("framework_type"))
    statement = queries.apply_ai_status_filter(statement, options.get("ai_status"))
    statement = await queries.apply_framework_search(statement, options.get("search"), session)
    return queries.apply_framework_sort(statement, options.get("sort_by"), options.get("sort_order"))


async def _approved_category_ids(session, user_id: str) -> list[str]:
    requests = (
        (
            await session.execute(
                select(FrameworkAccess).where(
                    FrameworkAccess.expertId == user_id,
                    FrameworkAccess.status == "approved",
                )
            )
        )
        .scalars()
        .all()
    )
    return [request.frameworkCategoryId for request in requests]


async def _fetch_frameworks(session, statement, page: int, limit: int):
    return (await session.execute(statement.offset((page - 1) * limit).limit(limit))).scalars().all()


async def _format_framework(session, framework, uploader) -> dict[str, Any]:
    documents = framework_documents.document_list(framework)
    for document in documents:
        document["extractionStatus"] = await framework_documents.extraction_status(session, document)
    return {
        "id": str(framework.id),
        "frameworkName": framework.frameworkName,
        "frameworkVersion": framework.frameworkVersion,
        "frameworkCode": framework.frameworkCode,
        "frameworkType": framework.frameworkType,
        "frameworkCategoryId": framework.frameworkCategoryId,
        "documents": documents,
        "mergeId": framework.mergeId,
        "approval": {"status": framework_helper.approval_status(framework)},
        "uploadedBy": data_format.format_uploaded_by(uploader, framework.uploadedBy),
        "createdAt": framework.createdAt,
        "updatedAt": framework.updatedAt,
    }


async def framework_detail(session, framework_id: str) -> dict[str, Any] | None:
    framework = await session.get(Framework, str(framework_id))
    if not framework:
        return None
    uploader, approver, documents, merge = await _framework_detail_parts(session, framework)
    _, sections = await framework_documents.merged_controls(session, framework)
    return _format_framework_detail(
        framework,
        FrameworkDetailParts(uploader, approver, documents, merge, sections or []),
    )


async def _sync_framework_merge(session, framework, current_doc_hashes: list[str]) -> FrameworkMerge | None:
    merge = await session.get(FrameworkMerge, framework.mergeId) if framework.mergeId else None
    if merge:
        merge_hashes_set = set(merge.mergeHashes or [])
        if merge_hashes_set == set(current_doc_hashes):
            return merge
        matched = await find_merge_by_hashes(session, current_doc_hashes)
        framework.mergeId = matched.id if matched else None
        session.add(framework)
        return matched
    if current_doc_hashes:
        matched = await find_merge_by_hashes(session, current_doc_hashes)
        if matched:
            framework.mergeId = matched.id
            session.add(framework)
            return matched
    return None


async def _enrich_framework_documents(session, framework, documents: list[dict[str, Any]]) -> None:
    doc_uploader_ids = {str(d.get("uploadedBy")) for d in documents if d.get("uploadedBy")}
    if framework.uploadedBy:
        doc_uploader_ids.add(str(framework.uploadedBy))
    user_map = await queries.load_users_by_id(session, doc_uploader_ids)

    for document in documents:
        document["extractionStatus"] = await framework_documents.extraction_status(session, document)
        doc_user_id = str(document.get("uploadedBy") or framework.uploadedBy or "")
        document["uploadedBy"] = (
            data_format.format_uploaded_by(user_map.get(doc_user_id), doc_user_id) if doc_user_id else None
        )


async def _framework_detail_parts(session, framework):
    uploader = await session.get(User, str(framework.uploadedBy)) if framework.uploadedBy else None
    approver_id = framework_helper.approval_by(framework)
    approver = await session.get(User, str(approver_id)) if approver_id else None
    documents = framework_documents.document_list(framework)
    await _enrich_framework_documents(session, framework, documents)
    current_doc_hashes = [d.get("fileHash") for d in documents if d.get("fileHash")]
    merge = await _sync_framework_merge(session, framework, current_doc_hashes)
    return uploader, approver, documents, merge


def _format_framework_detail(framework, parts: FrameworkDetailParts):
    approver_id = framework_helper.approval_by(framework)
    return {
        "id": str(framework.id),
        "frameworkName": framework.frameworkName,
        "frameworkVersion": framework.frameworkVersion,
        "frameworkCode": framework.frameworkCode,
        "frameworkType": framework.frameworkType,
        "frameworkCategoryId": str(framework.frameworkCategoryId) if framework.frameworkCategoryId else None,
        "documents": parts.documents,
        "mergeId": framework.mergeId,
        "mergeStatus": (parts.merge.controls or {}).get("status") if parts.merge else "not_merged",
        "mergeSummary": parts.merge.summary if parts.merge else None,
        "sections": parts.sections,
        "uploadedBy": data_format.format_uploaded_by(parts.uploader, framework.uploadedBy),
        "approval": {
            "status": framework_helper.approval_status(framework),
            "by": data_format.format_user_ref(parts.approver, approver_id) if approver_id else None,
            "date": framework_helper.approval_date(framework),
            "remark": framework_helper.approval_remark(framework),
        },
        "createdAt": framework.createdAt,
        "updatedAt": framework.updatedAt,
    }


class FrameworkDetailPoller:
    def __init__(self, framework_id: str, context, endpoint=None):
        self.framework_id = framework_id
        self.context = context
        self.endpoint = endpoint

    async def __call__(self):
        async with session_scope() as session:
            data = await framework_detail(session, self.framework_id)
            return {"success": True, "data": data} if data is not None else None
