"""Ports of Node's src/helpers/*.helper.js for framework-category-service."""

import re

from sqlalchemy import select
from vora_shared.database import session_scope
from vora_shared.models import FrameworkCategory, User


def to_title_case(value: str) -> str:
    """Mirrors Node's toTitleCase: lowercase everything, then capitalize each word."""
    return re.sub(r"\b\w", lambda m: m.group().upper(), value.lower())


async def code_exists(code: str, exclude_id: str | None = None) -> bool:
    """Mirrors helpers/framework-category-query.helper.js#codeExists."""
    async with session_scope() as session:
        stmt = select(FrameworkCategory).where(FrameworkCategory.code == code.lower())
        if exclude_id:
            stmt = stmt.where(FrameworkCategory.id != str(exclude_id))
        existing = (await session.execute(stmt)).scalar_one_or_none()
        return existing is not None


async def category_code_exists_in_session(session, code: str, exclude_id: str) -> bool:
    stmt = select(FrameworkCategory).where(
        FrameworkCategory.code == code,
        FrameworkCategory.id != str(exclude_id),
    )
    return (await session.execute(stmt)).scalar_one_or_none() is not None


async def fetch_users_by_ids(ids: set) -> dict[str, User]:
    id_list = [str(i) for i in ids if i]
    if not id_list:
        return {}
    async with session_scope() as session:
        users = (await session.execute(select(User).where(User.id.in_(id_list)))).scalars().all()
        return {str(u.id): u for u in users}


def collect_category_user_ids(categories) -> set[str]:
    return {
        str(user_id)
        for category in categories
        for user_id in (category.createdBy, category.updatedBy)
        if user_id
    }


def apply_category_updates(category: FrameworkCategory, fields: dict, user_id: str) -> str:
    category.updatedBy = user_id
    for field in ("code", "frameworkCategoryName", "description"):
        if field in fields:
            setattr(category, field, fields[field])
    return str(category.id)
