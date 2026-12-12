from sqlalchemy import func, or_, select
from vora_shared import data_format
from vora_shared import messages as msg
from vora_shared.database import session_scope
from vora_shared.ids import is_valid_id
from vora_shared.messages import VALID_STATUSES, format_message
from vora_shared.models import FrameworkAccess, FrameworkCategory, User
from vora_shared.query_builder import (
    SortOptions,
    apply_sort,
    build_pagination_meta,
    clamp_limit,
    clamp_page,
    paginate_stmt,
)

from app.helpers.helpers import fetch_users_by_ids


def json_get(obj, key: str, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def format_access_record(
    record: FrameworkAccess,
    users_by_id: dict[str, User],
    categories_by_id: dict[str, FrameworkCategory],
) -> dict:
    category = categories_by_id.get(str(record.frameworkCategoryId))
    rejected_by_id = json_get(record.rejection, "rejectedBy")
    revoked_by_id = json_get(record.revocation, "revokedBy")
    approved_by_id = json_get(record.approval, "approvedBy")
    if rejected_by_id:
        rejected_by_id = str(rejected_by_id)
    if revoked_by_id:
        revoked_by_id = str(revoked_by_id)
    if approved_by_id:
        approved_by_id = str(approved_by_id)

    result = {
        "id": str(record.id),
        "accessTo": data_format.format_user_ref(users_by_id.get(str(record.expertId)), record.expertId),
        "frameworkCategory": None,
        "status": record.status,
    }
    if category:
        result["frameworkCategory"] = {
            "frameworkId": str(category.id),
            "frameworkCode": category.code,
            "frameworkCategoryName": category.frameworkCategoryName,
            "description": category.description,
            "isActive": category.isActive,
        }

    return {
        **result,
        "requestedBy": (str(record.requestedBy) if record and getattr(record, "requestedBy", None) else None),
        "rejection": (
            {
                "rejectedBy": data_format.format_user_ref(users_by_id.get(rejected_by_id), rejected_by_id),
                "rejectedAt": json_get(record.rejection, "rejectedAt"),
            }
            if rejected_by_id
            else None
        ),
        "revocation": (
            {
                "revokedBy": data_format.format_user_ref(users_by_id.get(revoked_by_id), revoked_by_id),
                "revokedAt": json_get(record.revocation, "revokedAt"),
            }
            if revoked_by_id
            else None
        ),
        "approval": (
            {
                "approvedBy": data_format.format_user_ref(users_by_id.get(approved_by_id), approved_by_id),
                "approvedAt": json_get(record.approval, "approvedAt"),
            }
            if approved_by_id
            else None
        ),
        "createdAt": record.createdAt,
        "updatedAt": record.updatedAt,
    }


async def batch_format_access_records(records: list[FrameworkAccess]) -> list[dict]:
    user_ids: set[str] = set()
    category_ids: set[str] = set()
    for record in records:
        if record.expertId:
            user_ids.add(str(record.expertId))
        for event, field in (
            (record.approval, "approvedBy"),
            (record.rejection, "rejectedBy"),
            (record.revocation, "revokedBy"),
        ):
            user_id = json_get(event, field)
            if user_id:
                user_ids.add(str(user_id))
        if record.frameworkCategoryId:
            category_ids.add(str(record.frameworkCategoryId))

    users_by_id = await fetch_users_by_ids(user_ids)
    categories_by_id: dict[str, FrameworkCategory] = {}
    if category_ids:
        async with session_scope() as session:
            categories = (
                (
                    await session.execute(
                        select(FrameworkCategory).where(FrameworkCategory.id.in_(list(category_ids)))
                    )
                )
                .scalars()
                .all()
            )
            categories_by_id = {str(category.id): category for category in categories}

    return [format_access_record(record, users_by_id, categories_by_id) for record in records]


async def get_access_page(
    session,
    status: str,
    expert_id: str | None,
    framework_code: str | None,
    search: str | None,
    sort_by: str | None,
    sort_order: str | None,
    page: int | None,
    limit: int | None,
):
    stmt = build_access_list_query(select(FrameworkAccess), status, expert_id, framework_code)
    if search:
        stmt = stmt.where(or_(*(await search_access_conditions(session, search))))
    stmt = apply_sort(
        FrameworkAccess,
        stmt,
        SortOptions(
            field=sort_by,
            order=sort_order,
            allowed_fields=["createdAt", "updatedAt", "frameworkCode", "status"],
            default_field="createdAt",
        ),
    )
    return await paginate_stmt(session, stmt, page=page or 1, limit=limit or 10)


async def get_user_access_page(
    session,
    user_id: str,
    status: str | None,
    search: str | None,
    sort_by: str | None,
    sort_order: str | None,
    page: int | None,
    limit: int | None,
):
    stmt = select(FrameworkAccess).where(FrameworkAccess.expertId == user_id)
    if status and status != "all":
        stmt = stmt.where(FrameworkAccess.status == status)
    if search:
        stmt = stmt.where(or_(*(await search_access_conditions(session, search))))
    stmt = apply_sort(
        FrameworkAccess,
        stmt,
        SortOptions(
            field=sort_by or "createdAt",
            order=sort_order or "desc",
            allowed_fields=["createdAt", "updatedAt", "frameworkCode", "status"],
        ),
    )
    return await paginate_stmt(session, stmt, page=page or 1, limit=limit or 10)


async def search_access_conditions(session, search: str) -> list:
    pattern = f"%{search}%"
    matching_users = (
        (await session.execute(select(User).where(or_(User.name.ilike(pattern), User.email.ilike(pattern)))))
        .scalars()
        .all()
    )
    matching_categories = (
        (
            await session.execute(
                select(FrameworkCategory).where(
                    or_(
                        FrameworkCategory.code.ilike(pattern),
                        FrameworkCategory.frameworkCategoryName.ilike(pattern),
                        FrameworkCategory.description.ilike(pattern),
                    )
                )
            )
        )
        .scalars()
        .all()
    )

    conditions = [FrameworkAccess.frameworkCode.ilike(pattern)]
    user_ids = [user.id for user in matching_users]
    category_ids = [category.id for category in matching_categories]
    if user_ids:
        conditions.extend(
            [
                FrameworkAccess.expertId.in_(user_ids),
                FrameworkAccess.approval["approvedBy"].astext.in_(user_ids),
                FrameworkAccess.rejection["rejectedBy"].astext.in_(user_ids),
                FrameworkAccess.revocation["revokedBy"].astext.in_(user_ids),
            ]
        )
    if category_ids:
        conditions.append(FrameworkAccess.frameworkCategoryId.in_(category_ids))
    return conditions


def validate_access_status(status: str) -> tuple[bool, str | None]:
    if status and status != "all" and status not in VALID_STATUSES:
        return False, format_message(
            msg.FRAMEWORK_CATEGORY_MESSAGES["INVALID_STATUS"], statuses=", ".join(VALID_STATUSES)
        )
    return True, None


def validate_expert_id(expert_id: str | None) -> tuple[bool, str | None]:
    if expert_id and not is_valid_id(expert_id):
        return False, format_message(
            msg.FRAMEWORK_CATEGORY_MESSAGES["INVALID_OBJECT_ID"], field="expertId", value=expert_id
        )
    return True, None


def build_access_list_query(stmt, status: str, expert_id: str | None, framework_code: str | None):
    if status and status != "all":
        stmt = stmt.where(FrameworkAccess.status == status)
    if expert_id:
        stmt = stmt.where(FrameworkAccess.expertId == expert_id)
    if framework_code:
        stmt = stmt.where(FrameworkAccess.frameworkCode == framework_code.lower())
    return stmt


def get_access_list_message(
    data: list, search: str | None, status: str, expert_id: str | None, framework_code: str | None
) -> str:
    if not data:
        if search:
            return msg.FRAMEWORK_CATEGORY_MESSAGES["NO_ACCESS_SEARCH"]
        if status and status != "all":
            return format_message(msg.FRAMEWORK_CATEGORY_MESSAGES["NO_ACCESS_STATUS"], status=status)
        if expert_id:
            return msg.FRAMEWORK_CATEGORY_MESSAGES["NO_ACCESS_EXPERT"]
        if framework_code:
            return msg.FRAMEWORK_CATEGORY_MESSAGES["NO_ACCESS_FRAMEWORK_CODE"]
        return msg.FRAMEWORK_CATEGORY_MESSAGES["NO_ACCESS_RECORDS"]
    return msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_SUCCESS"]


def build_request_access_response(access_request: FrameworkAccess) -> dict:
    request_id = getattr(access_request, "id", None)
    return {
        "id": str(request_id) if request_id else None,
        "frameworkCategoryId": (
            str(access_request.frameworkCategoryId) if access_request.frameworkCategoryId else None
        ),
        "frameworkCode": access_request.frameworkCode,
        "status": access_request.status,
        "requestedBy": str(access_request.requestedBy) if access_request.requestedBy else None,
        "createdAt": access_request.createdAt,
    }


def nested_user_id(blob: dict | None, key: str) -> str | None:
    if not blob or not isinstance(blob, dict):
        return None
    return blob.get(key)


async def get_matching_user_ids(session, pattern: str) -> list[str]:
    return list(
        (
            await session.execute(
                select(User.id).where(or_(User.name.ilike(pattern), User.email.ilike(pattern)))
            )
        )
        .scalars()
        .all()
    )


async def get_matching_category_ids(session, pattern: str) -> list[str]:
    return list(
        (
            await session.execute(
                select(FrameworkCategory.id).where(
                    or_(
                        FrameworkCategory.code.ilike(pattern),
                        FrameworkCategory.frameworkCategoryName.ilike(pattern),
                        FrameworkCategory.description.ilike(pattern),
                    )
                )
            )
        )
        .scalars()
        .all()
    )


def build_my_access_search_conditions(
    pattern: str, matching_user_ids: list[str], matching_category_ids: list[str]
) -> list:
    conditions = [FrameworkAccess.frameworkCode.ilike(pattern)]
    if matching_user_ids:
        conditions.extend(
            [
                FrameworkAccess.approval["approvedBy"].astext.in_(matching_user_ids),
                FrameworkAccess.rejection["rejectedBy"].astext.in_(matching_user_ids),
                FrameworkAccess.revocation["revokedBy"].astext.in_(matching_user_ids),
            ]
        )
    if matching_category_ids:
        conditions.append(FrameworkAccess.frameworkCategoryId.in_(matching_category_ids))
    return conditions


def apply_my_access_sorting(stmt, sort_by: str | None, sort_order: str | None):
    allowed_fields = {"createdAt", "frameworkCode", "status"}
    sort_field = sort_by if sort_by in allowed_fields else "createdAt"
    column = getattr(FrameworkAccess, sort_field)
    return stmt.order_by(column.asc() if (sort_order or "desc").lower() == "asc" else column.desc())


async def get_my_access_records(
    session,
    user_id: str,
    status: str | None,
    framework_category_id: str | None,
    search: str | None,
    sort_by: str | None,
    sort_order: str | None,
    page_num: int,
    limit_num: int,
) -> tuple[list, int]:
    active_category_ids = select(FrameworkCategory.id).where(FrameworkCategory.isActive.is_(True))
    stmt = select(FrameworkAccess).where(
        FrameworkAccess.expertId == user_id,
        FrameworkAccess.frameworkCategoryId.in_(active_category_ids),
    )
    if status:
        stmt = stmt.where(FrameworkAccess.status == status)
    if framework_category_id:
        stmt = stmt.where(FrameworkAccess.frameworkCategoryId == str(framework_category_id))
    if search:
        pattern = f"%{search}%"
        user_ids = await get_matching_user_ids(session, pattern)
        category_ids = await get_matching_category_ids(session, pattern)
        conditions = build_my_access_search_conditions(pattern, user_ids, category_ids)
        stmt = stmt.where(or_(*conditions))

    stmt = apply_my_access_sorting(stmt, sort_by, sort_order)
    total = (
        await session.execute(select(func.count()).select_from(stmt.order_by(None).subquery()))
    ).scalar_one()
    records = list(
        (await session.execute(stmt.offset((page_num - 1) * limit_num).limit(limit_num))).scalars().all()
    )
    return records, total


def collect_my_access_related_ids(records: list) -> tuple[set[str], set[str]]:
    user_ids: set[str] = set()
    category_ids: set[str] = set()
    for record in records:
        for blob, key in (
            (record.approval, "approvedBy"),
            (record.rejection, "rejectedBy"),
            (record.revocation, "revokedBy"),
        ):
            user_id = nested_user_id(blob, key)
            if user_id:
                user_ids.add(user_id)
        category_ids.add(record.frameworkCategoryId)
    return user_ids, category_ids


async def fetch_users(session, user_ids: set[str]) -> dict:
    if not user_ids:
        return {}
    users = (await session.execute(select(User).where(User.id.in_(list(user_ids))))).scalars().all()
    return {user.id: user for user in users}


async def fetch_categories(session, category_ids: set[str]) -> dict:
    if not category_ids:
        return {}
    categories = (
        (await session.execute(select(FrameworkCategory).where(FrameworkCategory.id.in_(list(category_ids)))))
        .scalars()
        .all()
    )
    return {category.id: category for category in categories}


def build_access_event_data(record, users_by_id: dict, event_name: str, actor_key: str) -> dict | None:
    event = getattr(record, event_name)
    actor_id = nested_user_id(event, actor_key)
    if not actor_id:
        return None
    timestamp_key = {
        "approval": "approvedAt",
        "rejection": "rejectedAt",
        "revocation": "revokedAt",
    }[event_name]
    return {
        actor_key: data_format.format_user_ref(users_by_id.get(actor_id), actor_id),
        timestamp_key: (event or {}).get(timestamp_key),
    }


def build_framework_category_data(category) -> dict | None:
    if not category:
        return None
    return {
        "id": str(category.id),
        "code": category.code,
        "frameworkCategoryName": category.frameworkCategoryName,
        "description": category.description,
    }


def build_my_access_response_data(records: list, categories_by_id: dict, users_by_id: dict) -> list:
    data = []
    events = (
        ("approval", "approvedBy"),
        ("rejection", "rejectedBy"),
        ("revocation", "revokedBy"),
    )
    for record in records:
        data.append(
            {
                "id": str(record.id),
                "frameworkCategory": build_framework_category_data(
                    categories_by_id.get(record.frameworkCategoryId)
                ),
                "status": record.status,
                "requestedBy": str(record.requestedBy) if record.requestedBy else None,
                **{
                    event_name: build_access_event_data(record, users_by_id, event_name, actor_key)
                    for event_name, actor_key in events
                },
                "createdAt": record.createdAt,
                "updatedAt": record.updatedAt,
            }
        )
    return data


def get_my_access_message(
    data: list, search: str | None, status: str | None, framework_category_id: str | None
) -> str:
    if data:
        return msg.FRAMEWORK_CATEGORY_MESSAGES["FRAMEWORK_ACCESS_SUCCESS"]
    if search or status or framework_category_id:
        return msg.FRAMEWORK_CATEGORY_MESSAGES["NO_ACCESS_SEARCH"]
    return msg.FRAMEWORK_CATEGORY_MESSAGES["NO_ACCESS_EXPERT"]


async def get_my_access_page(
    session,
    user_id: str,
    status: str | None,
    framework_category_id: str | None,
    search: str | None,
    sort_by: str | None,
    sort_order: str | None,
    page: int,
    limit: int,
):
    page_num = clamp_page(page)
    limit_num = clamp_limit(limit)
    records, total = await get_my_access_records(
        session,
        user_id,
        status,
        framework_category_id,
        search,
        sort_by,
        sort_order,
        page_num,
        limit_num,
    )
    user_ids, category_ids = collect_my_access_related_ids(records)
    users_by_id = await fetch_users(session, user_ids)
    categories_by_id = await fetch_categories(session, category_ids)
    data = build_my_access_response_data(records, categories_by_id, users_by_id)
    message = get_my_access_message(data, search, status, framework_category_id)
    pagination = build_pagination_meta(page_num, limit_num, total)
    return data, pagination, message
