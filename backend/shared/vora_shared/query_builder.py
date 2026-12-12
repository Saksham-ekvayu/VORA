"""SQLAlchemy pagination / search helpers (Postgres)."""

from __future__ import annotations

import inspect
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared.models.organization import Organization
from vora_shared.models.user import User


@dataclass(frozen=True)
class SearchOptions:
    term: str | None = None
    fields: Sequence[str] = ()
    user_search: dict[str, Any] | None = None


@dataclass(frozen=True)
class SortOptions:
    field: str | None = None
    order: str | None = None
    allowed_fields: Sequence[str] = ()
    default_field: str = "createdAt"


@dataclass(frozen=True)
class PaginationOptions:
    page: int | str | None = 1
    limit: int | str | None = 10
    base_filters: Sequence = ()
    search: SearchOptions = field(default_factory=SearchOptions)
    sort: SortOptions = field(default_factory=SortOptions)
    transform: Callable | None = None


async def find_by_id_or_fail[T](
    session: AsyncSession,
    model: type[T],
    doc_id: str,
    resource_name: str = "Resource",
) -> T:
    result = await session.execute(select(model).where(model.id == doc_id))  # type: ignore[attr-defined]
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{resource_name} not found")
    return document


def _ilike_filters(model: type, search_term: str, search_fields: list[str]) -> list:
    conditions = []
    for field_name in search_fields:
        col = getattr(model, field_name, None)
        if col is not None:
            conditions.append(col.ilike(f"%{search_term}%"))
    return conditions


async def _matching_user_and_org_ids(session: AsyncSession, search_term: str, tenant_id: str | None) -> list:
    user_stmt = select(User.id).where(
        or_(
            User.name.ilike(f"%{search_term}%"),
            User.email.ilike(f"%{search_term}%"),
        )
    )
    if tenant_id:
        user_stmt = user_stmt.where(User.tenantId == tenant_id)
    matching_user_ids = [row[0] for row in (await session.execute(user_stmt)).all()]

    org_stmt = select(Organization.id).where(
        or_(
            Organization.name.ilike(f"%{search_term}%"),
            Organization.email.ilike(f"%{search_term}%"),
        )
    )
    if tenant_id:
        org_stmt = org_stmt.where(Organization.tenantId == tenant_id)
    matching_org_ids = [row[0] for row in (await session.execute(org_stmt)).all()]
    return list(set(matching_user_ids + matching_org_ids))


async def build_search_filter_with_user(
    session: AsyncSession,
    model: type,
    options: SearchOptions,
    stmt: Select,
) -> Select:
    search_term = options.term
    if not search_term:
        return stmt

    conditions = _ilike_filters(model, search_term, list(options.fields))
    user_search = options.user_search or {}
    matching_ids = await _matching_user_and_org_ids(session, search_term, user_search.get("tenant_id"))
    if matching_ids:
        user_field_name = user_search.get("field_name", "uploadedBy")
        field_names = user_field_name if isinstance(user_field_name, list) else [user_field_name]
        for field_name in field_names:
            col = getattr(model, field_name, None)
            if col is not None:
                conditions.append(col.in_(matching_ids))

    if conditions:
        stmt = stmt.where(or_(*conditions))
    return stmt


def apply_search_filter(
    model: type, search_term: str | None, search_fields: list[str], stmt: Select
) -> Select:
    if not search_term or not search_fields:
        return stmt
    conditions = _ilike_filters(model, search_term, search_fields)
    if conditions:
        stmt = stmt.where(or_(*conditions))
    return stmt


def apply_sort(
    model: type,
    stmt: Select,
    options: SortOptions,
) -> Select:
    field_name = (
        options.field if options.field and options.field in options.allowed_fields else options.default_field
    )
    col = getattr(model, field_name, None)
    if col is None:
        return stmt
    if (options.order or "").lower() == "asc":
        return stmt.order_by(col.asc())
    return stmt.order_by(col.desc())


def clamp_page(page: int | str | None) -> int:
    try:
        return max(1, int(page))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 1


def clamp_limit(limit: int | str | None, default: int = 10, max_limit: int = 100) -> int:
    try:
        value = int(limit)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        value = default
    return max(1, min(max_limit, value))


def build_pagination_meta(page: int, limit: int, total: int) -> dict[str, Any]:
    total_pages = math.ceil(total / limit) if limit else 0
    return {
        "currentPage": page,
        "totalPages": total_pages,
        "totalItems": total,
        "itemsPerPage": limit,
        "hasNextPage": page < total_pages,
        "hasPrevPage": page > 1,
    }


async def paginate_stmt(
    session: AsyncSession,
    stmt: Select,
    *,
    page: int | str | None = 1,
    limit: int | str | None = 10,
) -> tuple[list, dict[str, Any]]:
    page_num = clamp_page(page)
    limit_num = clamp_limit(limit)
    skip = (page_num - 1) * limit_num

    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = (await session.execute(count_stmt)).scalar_one()

    rows = await session.execute(stmt.offset(skip).limit(limit_num))
    documents: list[Any] = list(rows.scalars().all())
    return documents, build_pagination_meta(page_num, limit_num, total)


async def paginate_with_search(
    session: AsyncSession,
    model: type,
    options: PaginationOptions,
) -> dict[str, Any]:
    stmt = await _build_search_statement(session, model, options)
    documents, pagination = await paginate_stmt(session, stmt, page=options.page, limit=options.limit)
    data = await _transform_documents(documents, options.transform)
    return {"data": data, "pagination": pagination}


async def _build_search_statement(session: AsyncSession, model: type, options: PaginationOptions) -> Select:
    stmt: Select = select(model)
    for filter_clause in options.base_filters:
        stmt = stmt.where(filter_clause)
    if options.search.user_search is not None:
        stmt = await build_search_filter_with_user(session, model, options.search, stmt)
    else:
        stmt = apply_search_filter(model, options.search.term, list(options.search.fields), stmt)
    return apply_sort(model, stmt, options.sort)


async def _transform_documents(documents: list[Any], transform: Callable | None) -> list[Any]:
    if transform is None:
        return documents
    if inspect.iscoroutinefunction(transform):
        return [await transform(document) for document in documents]
    return [transform(document) for document in documents]


# ---- Compatibility shims used by older call sites ----


def build_search_filter(
    search_term: str | None,
    search_fields: list[str],
    additional_filters: dict[str, Any],
) -> dict[str, Any]:
    return {**additional_filters, "_search": search_term, "_search_fields": search_fields}


def build_sort_object(
    sort_by: str | None,
    sort_order: str | None,
    allowed_sort_fields: list[str],
    default_sort: tuple[str, int] = ("createdAt", -1),
) -> list[tuple[str, int]]:
    if not sort_by or sort_by not in allowed_sort_fields:
        return [default_sort]
    order = 1 if (sort_order or "").lower() == "asc" else -1
    return [(sort_by, order)]


def build_filter(
    search: str | None,
    search_fields: list[str],
    *,
    base_filter: dict[str, Any] | None = None,
    additional_filters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        **(base_filter or {}),
        **(additional_filters or {}),
        "_search": search,
        "_search_fields": search_fields,
    }


def self_tenant_query(tenant_id: str | None, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"tenantId": tenant_id, **(extra or {})}


def admin_tenant_query(tenant_id: str | None, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    extra = dict(extra or {})
    if not tenant_id:
        return extra
    return {"tenantId": tenant_id, **extra}


def resolve_sort(
    sort_by: str | None,
    sort_order: str | None,
    allowed_fields: list[str],
    default: str = "-createdAt",
) -> str:
    if sort_by and sort_by in allowed_fields:
        prefix = "+" if (sort_order or "").lower() == "asc" else "-"
        return f"{prefix}{sort_by}"
    return default


# Legacy aliases
paginate = paginate_stmt
