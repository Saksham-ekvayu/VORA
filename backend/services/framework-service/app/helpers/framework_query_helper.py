"""Query construction and enrichment helpers for framework routes."""

from sqlalchemy import String, cast, or_, select, text
from vora_shared.models import FrameworkCategory, User
from vora_shared.models.framework import Framework


def apply_ai_status_filter(statement, ai_status: str | None):
    if not ai_status:
        return statement
    return statement.where(text("""EXISTS (
        SELECT 1 FROM jsonb_array_elements(frameworks.documents) AS elem
        LEFT JOIN document_extractions de ON de.id = elem->>'aiExtractionId'
        WHERE de."aiExtraction"->>'status' = :ai_status
    )""").bindparams(ai_status=ai_status))


def apply_category_access_filter(statement, access_status: str | None, requests):
    if not access_status:
        return statement
    if access_status == "not_requested":
        ids = [request.frameworkCategoryId for request in requests]
        return statement.where(FrameworkCategory.id.notin_(ids)) if ids else statement
    ids = [request.frameworkCategoryId for request in requests if request.status == access_status]
    return statement.where(FrameworkCategory.id.in_(ids)) if ids else statement.where(text("false"))


def apply_category_search(statement, search: str | None):
    if not search:
        return statement
    pattern = f"%{search}%"
    return statement.where(
        or_(
            FrameworkCategory.frameworkCategoryName.ilike(pattern),
            FrameworkCategory.code.ilike(pattern),
            FrameworkCategory.description.ilike(pattern),
        )
    )


def restrict_framework_categories(statement, category_ids: list[str]):
    return (
        statement.where(Framework.frameworkCategoryId.in_(category_ids))
        if category_ids
        else statement.where(text("false"))
    )


def apply_category_sort(statement, sort_by: str | None, sort_order: str | None):
    field = sort_by if sort_by in {"createdAt", "frameworkCategoryName", "code"} else "createdAt"
    return _sort_by(statement, getattr(FrameworkCategory, field), sort_order)


def apply_approval_filter(statement, approval_status: str | None):
    if approval_status in {"pending", "approved", "rejected"}:
        return statement.where(Framework.approval["status"].astext == approval_status)
    return statement


def apply_framework_type_filter(statement, framework_type: str | None):
    if framework_type in {"custom", "industry"}:
        return statement.where(Framework.frameworkType == framework_type)
    return statement


async def apply_framework_search(statement, search: str | None, session):
    if not search:
        return statement
    pattern = f"%{search}%"
    conditions = [
        Framework.frameworkName.ilike(pattern),
        Framework.frameworkCode.ilike(pattern),
        Framework.frameworkVersion.ilike(pattern),
        cast(Framework.documents, String).ilike(pattern),
    ]
    user_ids = (
        (
            await session.execute(
                select(User.id).where(or_(User.name.ilike(pattern), User.email.ilike(pattern)))
            )
        )
        .scalars()
        .all()
    )
    if user_ids:
        conditions.append(Framework.uploadedBy.in_(user_ids))
    return statement.where(or_(*conditions))


def apply_framework_sort(statement, sort_by: str | None, sort_order: str | None):
    fields = {"createdAt", "updatedAt", "frameworkName", "frameworkCode"}
    field = sort_by if sort_by in fields else "createdAt"
    return _sort_by(statement, getattr(Framework, field), sort_order)


def _sort_by(statement, column, sort_order: str | None):
    return statement.order_by(column.asc() if (sort_order or "desc").lower() == "asc" else column.desc())


async def load_users_by_id(session, user_ids):
    if not user_ids:
        return {}
    users = (await session.execute(select(User).where(User.id.in_(list(user_ids))))).scalars().all()
    return {user.id: user for user in users}
