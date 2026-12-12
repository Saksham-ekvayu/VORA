"""Port of framework-authorization.service.js — expert access authorization."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from vora_shared.database import session_scope
from vora_shared.framework_access import has_approved_category_access, is_framework_category_active
from vora_shared.models import FrameworkAccess, FrameworkCategory

logger = logging.getLogger(__name__)


class FrameworkAuthorizationError(Exception):
    pass


async def has_approved_access(expert_id, framework_category_id) -> bool:
    if not expert_id or not framework_category_id:
        return False
    async with session_scope() as session:
        return await has_approved_category_access(session, str(expert_id), str(framework_category_id))


async def is_valid_framework_category_id(framework_category_id) -> bool:
    if not framework_category_id:
        return False
    async with session_scope() as session:
        return await is_framework_category_active(session, str(framework_category_id))


async def is_valid_framework_code(framework_code: str) -> bool:
    if not framework_code:
        return False
    async with session_scope() as session:
        category = (
            await session.execute(
                select(FrameworkCategory).where(
                    FrameworkCategory.code == framework_code.lower(),
                    FrameworkCategory.isActive.is_(True),
                )
            )
        ).scalar_one_or_none()
        return category is not None


async def get_available_frameworks() -> list[dict]:
    async with session_scope() as session:
        categories = (
            (
                await session.execute(
                    select(FrameworkCategory)
                    .where(FrameworkCategory.isActive.is_(True))
                    .order_by(FrameworkCategory.frameworkCategoryName.asc())
                )
            )
            .scalars()
            .all()
        )
        return [
            {
                "id": str(category.id) if category and getattr(category, "id", None) else None,
                "code": category.code,
                "frameworkCategoryName": category.frameworkCategoryName,
                "description": category.description,
            }
            for category in categories
        ]


async def get_expert_approved_framework_codes(expert_id) -> list[str]:
    if not expert_id:
        return []
    try:
        async with session_scope() as session:
            approved = (
                (
                    await session.execute(
                        select(FrameworkAccess).where(
                            FrameworkAccess.expertId == str(expert_id),
                            FrameworkAccess.status == "approved",
                        )
                    )
                )
                .scalars()
                .all()
            )
            return [access.frameworkCode for access in approved]
    except (SQLAlchemyError, OSError, RuntimeError, ValueError):
        logger.exception("Error getting expert approved framework codes")
        return []
