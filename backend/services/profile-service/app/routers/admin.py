import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Depends, File, Path, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.avatar_uploads import delete_avatar_file
from vora_shared.data_format import utcnow
from vora_shared.database import session_scope
from vora_shared.email import send_email
from vora_shared.ids import is_valid_id
from vora_shared.models.organization import Organization
from vora_shared.models.user import User
from vora_shared.notifications import NotificationContent, notify_org_admins
from vora_shared.query_builder import SortOptions, apply_sort, paginate_stmt
from vora_shared.responses import error, paginated, success
from vora_shared.roles import CREATOR_TYPE_SELF, ROLE_SUPERADMIN

from app.admin_helpers import (
    OrganizationUserPage,
    UserUpdateContext,
    apply_organization_update,
    build_admin_user_detail,
    build_admin_users,
    build_organization_list,
    build_user_search_conditions,
    check_user_dependencies,
    create_organization_record,
    create_user_record,
    delete_user_record,
    execute_user_update,
    existing_organization_error,
    format_organization_conflict_reasons,
    format_user_conflict_reasons,
    load_organization_detail,
    load_user_page,
    organization_deletion_response,
    organization_list_query,
    organization_response,
    organization_sort_fields,
    render_temp_password_email,
    role_uniqueness_violation_response,
    toggle_tenant_user,
    unique_tenant_id,
    user_by_tenant_stmt,
    user_creator_ids,
    user_id_error,
    user_list_message,
    user_list_statement,
    user_status_response,
    user_status_role_error,
    user_status_self_error,
    validate_organization_update,
    validate_user_creation_permissions,
    validate_user_update_request,
)
from app.helpers import check_organization_dependencies, delete_organization_record
from app.profile_helpers import save_avatar_or_error
from app.role_helpers.org_framework_specialist import (
    validate_org_framework_specialist_deletion,
    validate_org_framework_specialist_status_change,
)
from app.schemas.admin import CreateUserRequest, UpdateUserRequest
from app.schemas.organization import CreateOrganizationRequest, UpdateOrganizationRequest
from app.utils.formatting import (
    created_by_user_id,
    organization_dict,
)

router = APIRouter()
logger = logging.getLogger(__name__)


class OrganizationListQuery(BaseModel):
    page: int = 1
    limit: int = 10
    search: str | None = None
    is_active: str | None = Field(default=None, alias="isActive")
    sort_by: str | None = Field(default=None, alias="sortBy")
    sort_order: str | None = Field(default=None, alias="sortOrder")


class UserListQuery(BaseModel):
    page: int = 1
    limit: int = 10
    search: str | None = None
    is_active: str | None = Field(default=None, alias="isActive")
    role: str | None = None
    sort_by: str | None = Field(default=None, alias="sortBy")
    sort_order: str | None = Field(default=None, alias="sortOrder")


# ------------------------------------------------------------------------
# Organization management
# ------------------------------------------------------------------------


@router.post("/organizations", tags=["admin/organizations"])
async def create_organization(
    body: Annotated[CreateOrganizationRequest, Body()],
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info(
        "[CREATE-ORGANIZATION] Request started | user_id=%s | email=%s | name=%s",
        ctx.user.id,
        body.email,
        body.name,
    )
    async with session_scope() as session:
        duplicate = await existing_organization_error(session, body.email, body.phone, body.secondaryPhone)
        if duplicate:
            logger.warning("[CREATE-ORGANIZATION] Duplicate contact | email=%s", body.email)
            return duplicate

        tenant_id = await unique_tenant_id(session)
        now = utcnow()
        new_organization = create_organization_record(
            body,
            tenant_id,
            str(ctx.user.id),
            ROLE_SUPERADMIN if ctx.user.role == ROLE_SUPERADMIN else CREATOR_TYPE_SELF,
            now,
        )
        session.add(new_organization)
        await session.flush()
        result = organization_dict(new_organization, ctx.user)

    logger.info(
        "[CREATE-ORGANIZATION] Created | organization_id=%s | tenant=%s | email=%s",
        new_organization.id,
        tenant_id,
        body.email,
    )
    return success(result, msg.ORGANIZATION_MESSAGES["ORGANIZATION_CREATED"])


@router.get("/organizations", tags=["admin/organizations"])
async def get_all_organizations(
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    query: Annotated[OrganizationListQuery, Query()],
):
    logger.info(
        "[GET-ORGANIZATIONS] Request started | user_id=%s | page=%s | limit=%s | search=%s | is_active=%s",
        ctx.user.id,
        query.page,
        query.limit,
        query.search,
        query.is_active,
    )
    allowed_sort_fields = organization_sort_fields()
    async with session_scope() as session:
        stmt = organization_list_query(query.is_active, query.search)
        stmt = apply_sort(
            Organization,
            stmt,
            SortOptions(
                field=query.sort_by,
                order=query.sort_order,
                allowed_fields=allowed_sort_fields,
            ),
        )
        data, pagination = await paginate_stmt(session, stmt, page=query.page, limit=query.limit)
        result = await build_organization_list(session, data)

    logger.info(
        "[GET-ORGANIZATIONS] Retrieved | count=%s | total=%s | user_id=%s",
        len(result),
        pagination["totalItems"],
        ctx.user.id,
    )
    return paginated(result, pagination, msg.ORGANIZATION_MESSAGES["ORGANIZATIONS_RETRIEVED"])


@router.get("/organizations/{id}", tags=["admin/organizations"])
async def get_organization_by_id(
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    item_id: Annotated[str, Path(alias="id")],
    query: Annotated[OrganizationListQuery, Query()],
):
    logger.info(
        "[GET-ORGANIZATION] Request started | user_id=%s | organization_id=%s | page=%s",
        ctx.user.id,
        item_id,
        query.page,
    )
    if not is_valid_id(item_id):
        logger.warning("[GET-ORGANIZATION] Invalid ID | organization_id=%s", item_id)
        return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404)

    async with session_scope() as session:
        organization_details, users_count = await load_organization_detail(
            session,
            item_id,
            OrganizationUserPage(
                page=query.page,
                limit=query.limit,
                search=query.search,
                is_active=query.is_active,
                sort_by=query.sort_by,
                sort_order=query.sort_order,
            ),
        )
        if not organization_details:
            logger.warning(
                "[GET-ORGANIZATION] Not found | organization_id=%s | user_id=%s", item_id, ctx.user.id
            )
            return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404)

    logger.info(
        "[GET-ORGANIZATION] Retrieved | organization_id=%s | users_count=%s | user_id=%s",
        item_id,
        users_count,
        ctx.user.id,
    )
    return success(organization_details, msg.ORGANIZATION_MESSAGES["ORGANIZATION_RETRIEVED"])


@router.patch("/organizations/{id}", tags=["admin/organizations"])
async def update_organization(
    item_id: Annotated[str, Path(alias="id")],
    body: Annotated[UpdateOrganizationRequest, Body()],
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info(
        "[PATCH-ORGANIZATION] Update request | user_id=%s | organization_id=%s | email=%s | name=%s",
        ctx.user.id,
        item_id,
        body.email,
        body.name,
    )
    if not is_valid_id(item_id):
        logger.warning("[PATCH-ORGANIZATION] Invalid ID | organization_id=%s", item_id)
        return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404)

    async with session_scope() as session:
        organization = await session.get(Organization, item_id)
        if not organization:
            logger.warning(
                "[PATCH-ORGANIZATION] Not found | organization_id=%s | user_id=%s", item_id, ctx.user.id
            )
            return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404)

        validation_error, duplicate_contact = await validate_organization_update(
            session, organization, body, item_id
        )
        if validation_error:
            if duplicate_contact:
                logger.warning("[PATCH-ORGANIZATION] Duplicate contact | organization_id=%s", item_id)
            return validation_error

        apply_organization_update(organization, body)
        result = await organization_response(session, organization)

    logger.info("[PATCH-ORGANIZATION] Updated | organization_id=%s | user_id=%s", item_id, ctx.user.id)
    return success(result, msg.ORGANIZATION_MESSAGES["ORGANIZATION_UPDATED"])


@router.patch("/organizations/{id}/toggle-status", tags=["admin/organizations"])
async def toggle_organization_status(
    item_id: Annotated[str, Path(alias="id")], ctx: Annotated[AuthenticatedUser, Depends(authenticate)]
):
    logger.info(
        "[PATCH-ORGANIZATION-STATUS] Toggle request | user_id=%s | organization_id=%s", ctx.user.id, item_id
    )
    if not is_valid_id(item_id):
        logger.warning("[PATCH-ORGANIZATION-STATUS] Invalid ID | organization_id=%s", item_id)
        return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404)

    async with session_scope() as session:
        organization = await session.get(Organization, item_id)
        if not organization:
            logger.warning("[PATCH-ORGANIZATION-STATUS] Not found | organization_id=%s", item_id)
            return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404)

        organization.isActive = not organization.isActive
        organization.updatedAt = utcnow()

        creator = None
        creator_id = created_by_user_id(organization.createdBy)
        if creator_id:
            creator = await session.get(User, creator_id)
        result = organization_dict(organization, creator)
        action = "activated" if organization.isActive else "deactivated"

    logger.info(
        "[PATCH-ORGANIZATION-STATUS] %s | organization_id=%s | status=%s",
        action.upper(),
        item_id,
        organization.isActive,
    )
    return success(
        result, msg.format_message(msg.ORGANIZATION_MESSAGES["ORGANIZATION_STATUS_CHANGED"], action=action)
    )


@router.delete("/organizations/{id}", tags=["admin/organizations"])
async def delete_organization(
    item_id: Annotated[str, Path(alias="id")], ctx: Annotated[AuthenticatedUser, Depends(authenticate)]
):
    logger.info(
        "[DELETE-ORGANIZATION] Request started | user_id=%s | organization_id=%s", ctx.user.id, item_id
    )
    if not is_valid_id(item_id):
        logger.warning("[DELETE-ORGANIZATION] Invalid ID | organization_id=%s", item_id)
        return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404)

    async with session_scope() as session:
        organization = await session.get(Organization, item_id)
        if not organization:
            logger.warning("[DELETE-ORGANIZATION] Not found | organization_id=%s", item_id)
            return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404)

        organization_id = str(organization.id)
        tenant_id = organization.tenantId

        dependencies = await check_organization_dependencies(session, organization_id, tenant_id)

        conflict_reasons = format_organization_conflict_reasons(dependencies)

        if conflict_reasons:
            reasons_text = ", ".join(conflict_reasons)
            user_friendly_msg = msg.format_message(
                msg.ORGANIZATION_MESSAGES["CANNOT_DELETE_ORGANIZATION_HAS_DEPENDENCIES"],
                reasons=reasons_text,
            )
            logger.warning(
                "[DELETE-ORGANIZATION] Blocked due to dependencies | organization_id=%s | reasons=%s",
                item_id,
                reasons_text,
            )
            return error(user_friendly_msg, 400)

        await delete_organization_record(session, organization)

    logger.info(
        "[DELETE-ORGANIZATION] Success | organization_id=%s | tenant_id=%s | deleted_by=%s",
        organization_id,
        tenant_id,
        ctx.user.id,
    )
    return organization_deletion_response(organization_id, tenant_id)


@router.post("/organizations/{id}/avatar", tags=["admin/organizations"])
async def update_organization_avatar_by_admin(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    avatar: Annotated[UploadFile | None, File()] = None,
):
    """Admin uploads a organization avatar by organization id (from updated Mongo API)."""
    logger.info(
        "[POST-ORGANIZATION-AVATAR-ADMIN] Request started | user_id=%s | organization_id=%s | filename=%s",
        ctx.user.id,
        item_id,
        avatar.filename if avatar else "None",
    )
    if not is_valid_id(item_id):
        logger.warning("[POST-ORGANIZATION-AVATAR-ADMIN] Invalid ID | organization_id=%s", item_id)
        return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404)

    async with session_scope() as session:
        organization = await session.get(Organization, item_id)
        if not organization:
            logger.warning("[POST-ORGANIZATION-AVATAR-ADMIN] Not found | organization_id=%s", item_id)
            return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404)

        avatar_url, upload_err = await save_avatar_or_error(
            avatar, f"organization-{organization.tenantId}", "[POST-ORGANIZATION-AVATAR-ADMIN]"
        )
        if upload_err or avatar_url is None:
            return upload_err

        old_avatar = organization.avatar
        organization.avatar = avatar_url
        organization.updatedAt = utcnow()

        creator = None
        creator_id = created_by_user_id(organization.createdBy)
        if creator_id:
            creator = await session.get(User, creator_id)
        result = organization_dict(organization, creator)

    delete_avatar_file(old_avatar)
    logger.info(
        "[POST-ORGANIZATION-AVATAR-ADMIN] Updated | organization_id=%s | user_id=%s", item_id, ctx.user.id
    )
    return success(result, msg.PROFILE_MESSAGES["AVATAR_UPDATED"])


# ------------------------------------------------------------------------
# Admin user management
# ------------------------------------------------------------------------


@router.post("/users", tags=["admin/users"])
async def create_user(
    body: Annotated[CreateUserRequest, Body()],
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    logger.info(
        "[CREATE-USER] Request started | user_id=%s | role=%s | new_email=%s | new_role=%s",
        ctx.user.id,
        ctx.user.role,
        body.email,
        body.role,
    )
    current_role = ctx.user.role
    creator_tenant_id = ctx.tenant_id

    # Validate permissions
    new_tenant_id, error_response = validate_user_creation_permissions(current_role, body, creator_tenant_id)
    if error_response:
        logger.warning(
            "[CREATE-USER] Permission denied | current_role=%s | new_role=%s", current_role, body.role
        )
        return error_response

    try:
        async with session_scope() as session:
            creation_error, user_data, temp_password = await create_user_record(
                session, body, ctx, new_tenant_id
            )
            if creation_error:
                logger.warning("[CREATE-USER] User creation rejected | new_role=%s", body.role)
                return creation_error
    except IntegrityError as exc:
        conflict_response = role_uniqueness_violation_response(exc)
        if conflict_response:
            return conflict_response
        raise

    email_sent = await send_email(
        user_data["email"],
        msg.format_message(msg.EMAIL_MESSAGES["EMAIL_SUBJECT_ACCOUNT_CREATED"], name=user_data["name"]),
        render_temp_password_email(user_data["name"], user_data["email"], temp_password),
    )

    if not email_sent:
        logger.error(
            "[CREATE-USER] Email failed | user_id=%s | email=%s", user_data["id"], user_data["email"]
        )
        return success(
            {"id": user_data["id"], "tenantId": user_data["tenantId"]},
            msg.USER_MESSAGES["USER_CREATED_EMAIL_FAILED"],
        )

    if user_data.get("tenantId"):
        async with session_scope() as session:
            await notify_org_admins(
                session,
                background_tasks,
                request,
                user_data["tenantId"],
                NotificationContent(
                    event_type="org_user.created",
                    title="User Created",
                    message=f"{ctx.user.name} created user {user_data['name']} ({body.role}).",
                    target_path=f"/profiles/{user_data['id']}",
                    entity_id=user_data["id"],
                ),
                exclude_user_id=str(ctx.user.id),
            )

    logger.info(
        "[CREATE-USER] Created | user_id=%s | email=%s | role=%s",
        user_data["id"],
        user_data["email"],
        body.role,
    )
    return success(
        {"id": user_data["id"], "tenantId": user_data["tenantId"]}, msg.USER_MESSAGES["USER_CREATED"]
    )


@router.patch("/users/{id}", tags=["admin/users"])
async def update_user(
    item_id: Annotated[str, Path(alias="id")],
    body: Annotated[UpdateUserRequest, Body()],
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    logger.info(
        "[PATCH-USER] Request started | user_id=%s | target_user=%s | new_role=%s",
        ctx.user.id,
        item_id,
        body.role,
    )
    tenant_id = ctx.tenant_id

    if not is_valid_id(item_id):
        logger.warning("[PATCH-USER] Invalid ID | target_user=%s", item_id)
        return error(msg.USER_MESSAGES["USER_NOT_FOUND"], 404, field="user")

    try:
        async with session_scope() as session:
            user = (
                await session.execute(user_by_tenant_stmt(tenant_id, User.id == item_id))
            ).scalar_one_or_none()
            if not user:
                logger.warning("[PATCH-USER] Not found | target_user=%s | tenant=%s", item_id, tenant_id)
                return error(msg.USER_MESSAGES["USER_NOT_FOUND"], 404, field="user")

            validation_failure = await validate_user_update_request(session, ctx, user, body)
            if validation_failure:
                return validation_failure

            result = await execute_user_update(
                session,
                user,
                body,
                UserUpdateContext(
                    actor=ctx,
                    request=request,
                    background_tasks=background_tasks,
                    tenant_id=tenant_id,
                ),
            )
    except IntegrityError as exc:
        conflict_response = role_uniqueness_violation_response(exc)
        if conflict_response:
            return conflict_response
        raise

    logger.info("[PATCH-USER] Updated | user_id=%s | role=%s | by=%s", item_id, body.role, ctx.user.id)
    return success(result, msg.USER_MESSAGES["USER_UPDATED"])


@router.get("/users", tags=["admin/users"])
async def get_all_users(
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    query: Annotated[UserListQuery, Query()],
):
    logger.info(
        "[GET-USERS] Request started | user_id=%s | page=%s | limit=%s | role=%s | is_active=%s",
        ctx.user.id,
        query.page,
        query.limit,
        query.role,
        query.is_active,
    )
    allowed_sort_fields = [
        "name",
        "email",
        "role",
        "createdAt",
        "updatedAt",
        "isEmailVerified",
        "isActive",
    ]

    async with session_scope() as session:
        stmt = user_list_statement(ctx, query.role, query.is_active)
        creator_ids = await user_creator_ids(session, query.search, ctx)
        if query.search:
            search_conditions = build_user_search_conditions(query.search, creator_ids)
            stmt = stmt.where(or_(*search_conditions))

        stmt = apply_sort(
            User,
            stmt,
            SortOptions(
                field=query.sort_by,
                order=query.sort_order,
                allowed_fields=allowed_sort_fields,
            ),
        )
        data, pagination = await load_user_page(session, stmt, query.page, query.limit)
        users_list = await build_admin_users(session, data)

    message = user_list_message(users_list, query.search, query.is_active, query.role)

    logger.info(
        "[GET-USERS] Retrieved | count=%s | total=%s | user_id=%s",
        len(users_list),
        pagination["totalItems"],
        ctx.user.id,
    )
    return paginated(users_list, pagination, message)


@router.get("/users/{id}", tags=["admin/users"])
async def get_user_by_id(
    item_id: Annotated[str, Path(alias="id")], ctx: Annotated[AuthenticatedUser, Depends(authenticate)]
):
    logger.info("[GET-USER] Request started | user_id=%s | target_user=%s", ctx.user.id, item_id)
    tenant_id = ctx.tenant_id

    if not is_valid_id(item_id):
        logger.warning("[GET-USER] Invalid ID | target_user=%s", item_id)
        return error(msg.USER_MESSAGES["USER_NOT_FOUND"], 404, field="user")

    async with session_scope() as session:
        user = (
            await session.execute(user_by_tenant_stmt(tenant_id, User.id == item_id))
        ).scalar_one_or_none()
        if not user:
            logger.warning("[GET-USER] Not found | target_user=%s | tenant=%s", item_id, tenant_id)
            return error(msg.USER_MESSAGES["USER_NOT_FOUND"], 404, field="user")

        response_data = await build_admin_user_detail(session, user)

    logger.info("[GET-USER] Retrieved | target_user=%s | role=%s | by=%s", item_id, user.role, ctx.user.id)
    return success(response_data, msg.USER_MESSAGES["USER_DETAIL_RETRIEVED"])


@router.patch("/users/{id}/toggle-status", tags=["admin/users"])
async def toggle_user_status(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    logger.info("[PATCH-USER-STATUS] Toggle request | user_id=%s | target_user=%s", ctx.user.id, item_id)
    tenant_id = ctx.tenant_id
    validation_error = _validate_user_status_toggle(ctx, item_id)
    if validation_error:
        return validation_error

    async with session_scope() as session:
        target_user = (
            await session.execute(user_by_tenant_stmt(tenant_id, User.id == item_id))
        ).scalar_one_or_none()
        if target_user and target_user.isActive:
            specialist_error = await validate_org_framework_specialist_status_change(session, target_user)
            if specialist_error:
                return specialist_error
        status_change = await toggle_tenant_user(session, item_id, tenant_id)
        if not status_change:
            logger.warning("[PATCH-USER-STATUS] Not found | target_user=%s", item_id)
            return error(msg.USER_MESSAGES["USER_NOT_FOUND"], 404, field="user")
        result, new_status = status_change

        if tenant_id:
            action_word = "activated" if new_status else "deactivated"
            await notify_org_admins(
                session,
                background_tasks,
                request,
                tenant_id,
                NotificationContent(
                    event_type="org_user.status_toggled",
                    title="User Status Changed",
                    message=f"{ctx.user.name} {action_word} a user profile.",
                    target_path=f"/profiles/{item_id}",
                    entity_id=item_id,
                ),
                exclude_user_id=str(ctx.user.id),
            )

    return user_status_response(result, new_status, item_id, str(ctx.user.id))


def _validate_user_status_toggle(ctx: AuthenticatedUser, item_id: str):
    current_role = ctx.user.role
    role_error = user_status_role_error(ctx)
    if role_error:
        logger.warning(
            "[PATCH-USER-STATUS] Permission denied | user_id=%s | role=%s", ctx.user.id, current_role
        )
        return role_error

    self_error = user_status_self_error(ctx, item_id)
    if self_error:
        logger.warning("[PATCH-USER-STATUS] Cannot change own status | user_id=%s", ctx.user.id)
        return self_error

    invalid_id_error = user_id_error(item_id)
    if invalid_id_error:
        logger.warning("[PATCH-USER-STATUS] Invalid ID | target_user=%s", item_id)
    return invalid_id_error


@router.delete("/users/{id}", tags=["admin/users"])
async def delete_user(
    item_id: Annotated[str, Path(alias="id")],
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    request: Request,
    background_tasks: BackgroundTasks,
):
    logger.info("[DELETE-USER] Request started | user_id=%s | target_user=%s", ctx.user.id, item_id)
    current_role = ctx.user.role
    tenant_id = ctx.tenant_id

    if str(ctx.user.id) == item_id:
        logger.warning("[DELETE-USER] Cannot delete own account | user_id=%s", ctx.user.id)
        return error(msg.cannot_delete_own_account(current_role), 400)

    if not is_valid_id(item_id):
        logger.warning("[DELETE-USER] Invalid ID | target_user=%s", item_id)
        return error(msg.USER_MESSAGES["USER_NOT_FOUND"], 404, field="user")

    async with session_scope() as session:
        user = (
            await session.execute(user_by_tenant_stmt(tenant_id, User.id == item_id))
        ).scalar_one_or_none()
        if not user:
            logger.warning("[DELETE-USER] Not found | target_user=%s", item_id)
            return error(msg.USER_MESSAGES["USER_NOT_FOUND"], 404, field="user")

        dependencies = await check_user_dependencies(session, user)

        specialist_error = await validate_org_framework_specialist_deletion(session, user)
        if specialist_error:
            return specialist_error

        conflict_reasons = format_user_conflict_reasons(dependencies)

        if conflict_reasons:
            reasons_text = ", ".join(conflict_reasons)
            user_friendly_msg = msg.format_message(
                msg.USER_MESSAGES["CANNOT_DELETE_USER_HAS_DEPENDENCIES"],
                reasons=reasons_text,
            )
            logger.warning(
                "[DELETE-USER] Blocked due to dependencies | target_user=%s | reasons=%s",
                item_id,
                reasons_text,
            )
            return error(user_friendly_msg, 400)

        deleted_user_name = user.name
        result = await delete_user_record(session, user)

        if tenant_id:
            await notify_org_admins(
                session,
                background_tasks,
                request,
                tenant_id,
                NotificationContent(
                    event_type="org_user.deleted",
                    title="User Deleted",
                    message=f"{ctx.user.name} deleted user {deleted_user_name}.",
                    target_path=f"/profiles/{item_id}",
                    entity_id=item_id,
                ),
                exclude_user_id=str(ctx.user.id),
            )

    logger.info("[DELETE-USER] Deleted | target_user=%s | by=%s", item_id, ctx.user.id)
    return success(result, msg.USER_MESSAGES["USER_DELETED"])
