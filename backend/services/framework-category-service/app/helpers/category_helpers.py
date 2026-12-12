from sqlalchemy import or_, select
from vora_shared import data_format
from vora_shared import messages as msg
from vora_shared.database import session_scope
from vora_shared.models import FrameworkCategory, User
from vora_shared.query_builder import SortOptions, apply_sort, paginate_stmt

from app.helpers.helpers import (
    apply_category_updates,
    category_code_exists_in_session,
    collect_category_user_ids,
    fetch_users_by_ids,
)


def format_category(category: FrameworkCategory, users_by_id: dict[str, User]) -> dict:
    created_by_id = str(category.createdBy) if category.createdBy else None
    updated_by_id = str(category.updatedBy) if category.updatedBy else None
    return {
        "id": str(category.id),
        "code": category.code,
        "frameworkCategoryName": category.frameworkCategoryName,
        "description": category.description,
        "isActive": category.isActive,
        "createdAt": category.createdAt,
        "updatedAt": category.updatedAt,
        "createdBy": data_format.format_user_ref(users_by_id.get(created_by_id), category.createdBy),  # type: ignore
        "updatedBy": data_format.format_user_ref(users_by_id.get(updated_by_id), category.updatedBy),  # type: ignore
    }


async def apply_category_search(stmt, search: str, session):
    conditions = [
        FrameworkCategory.frameworkCategoryName.ilike(f"%{search}%"),
        FrameworkCategory.code.ilike(f"%{search}%"),
        FrameworkCategory.description.ilike(f"%{search}%"),
    ]
    matching_user_ids = (
        (
            await session.execute(
                select(User.id).where(or_(User.name.ilike(f"%{search}%"), User.email.ilike(f"%{search}%")))
            )
        )
        .scalars()
        .all()
    )
    if matching_user_ids:
        conditions.extend(
            [
                FrameworkCategory.createdBy.in_(matching_user_ids),
                FrameworkCategory.updatedBy.in_(matching_user_ids),
            ]
        )
    return stmt.where(or_(*conditions))


async def get_category_page(
    session, page: int | None, limit: int | None, search: str | None, is_active: str | None
):
    stmt = select(FrameworkCategory)
    if is_active is not None:
        stmt = stmt.where(FrameworkCategory.isActive.is_(is_active == "true"))
    if search:
        stmt = await apply_category_search(stmt, search, session)
    stmt = apply_sort(
        FrameworkCategory,
        stmt,
        SortOptions(field="createdAt", order="desc", allowed_fields=["createdAt"]),
    )
    documents, pagination = await paginate_stmt(session, stmt, page=page, limit=limit or 10)
    users_by_id = await fetch_users_by_ids(collect_category_user_ids(documents))
    data = [format_category(category, users_by_id) for category in documents]
    return data, pagination


async def get_formatted_category(category_id: str) -> dict | None:
    async with session_scope() as session:
        category = await session.get(FrameworkCategory, category_id)
    if not category:
        return None
    user_ids = {str(user_id) for user_id in (category.createdBy, category.updatedBy) if user_id}
    users_by_id = await fetch_users_by_ids(user_ids)
    return format_category(category, users_by_id)


def get_paginated_category_message(data: list, search: str | None, is_active: str | None) -> str:
    if data:
        return msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_CATEGORIES_SUCCESS"]
    if search or is_active is not None:
        return msg.FRAMEWORK_CATEGORY_MESSAGES["NO_CATEGORIES_SEARCH"]
    return msg.FRAMEWORK_CATEGORY_MESSAGES["NO_CATEGORIES_FIRST"]


async def create_category_record(fields: dict, user_id: str) -> str:
    async with session_scope() as session:
        category = FrameworkCategory(
            code=fields["code"],
            frameworkCategoryName=fields["frameworkCategoryName"],
            description=fields.get("description", ""),
            isActive=True,
            createdBy=user_id,
        )
        session.add(category)
        await session.flush()
        return str(category.id)


async def update_category_record(session, category: FrameworkCategory, fields: dict, user_id: str):
    new_code = fields.get("code")
    if (
        new_code
        and new_code != category.code
        and await category_code_exists_in_session(session, new_code, str(category.id))
    ):
        return None
    return apply_category_updates(category, fields, user_id)


async def toggle_category_status_record(category: FrameworkCategory, user_id: str) -> tuple[dict, str]:
    category.isActive = not category.isActive
    category.updatedBy = user_id
    category.updatedAt = data_format.utcnow()
    user_ids = {str(uid) for uid in (category.createdBy, category.updatedBy) if uid}
    users_by_id = await fetch_users_by_ids(user_ids)
    action = "activated" if category.isActive else "deactivated"
    return format_category(category, users_by_id), action


async def delete_category_record(session, category: FrameworkCategory):
    await session.delete(category)
