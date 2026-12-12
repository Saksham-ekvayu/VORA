import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import vora_shared
from fastapi import BackgroundTasks, Request
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser
from vora_shared.email import load_template
from vora_shared.ids import is_valid_id
from vora_shared.models.deployment_document import DeploymentDocument
from vora_shared.models.deployment_framework import DeploymentFramework
from vora_shared.models.framework import Framework
from vora_shared.models.framework_access import FrameworkAccess
from vora_shared.models.framework_assignment import FrameworkAssignment
from vora_shared.models.framework_category import FrameworkCategory
from vora_shared.models.organization import (
    AddressBlock,
    Organization,
    OrganizationAddress,
    OrganizationCreatedBy,
)
from vora_shared.models.user import User, UserCreatedBy
from vora_shared.notifications import NotificationContent, notify_org_admins
from vora_shared.query_builder import SortOptions, apply_search_filter, apply_sort, paginate_stmt
from vora_shared.responses import error, forbidden, success
from vora_shared.roles import (
    CREATOR_TYPE_SELF,
    ORG_ADMIN_RESTRICTED_ROLE_DESCRIPTION,
    ORG_ADMIN_UNIQUE_INDEX_NAME,
    ROLE_GLOBAL_EXPERT,
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_ORG_IT_ADMIN,
    ROLE_SUPERADMIN,
    SUPERADMIN_UNIQUE_INDEX_NAME,
)
from vora_shared.security import hash_password

from app.contact_helpers import contact_conflict
from app.helpers import count_query_rows
from app.phone_helpers import phone_pair_error
from app.role_helpers.org_framework_specialist import validate_org_framework_specialist_role_change
from app.schemas.admin import CreateUserRequest, UpdateUserRequest
from app.schemas.organization import CreateOrganizationRequest, UpdateOrganizationRequest
from app.utils.formatting import (
    created_by_user_id,
    merge_address,
    organization_dict,
    organization_summary,
    sanitize_user,
    user_admin_dict,
)
from app.utils.temp_password import generate_temp_password

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OrganizationUserPage:
    page: int
    limit: int
    search: str | None
    is_active: str | None
    sort_by: str | None
    sort_order: str | None


@dataclass(frozen=True)
class UserUpdateContext:
    actor: AuthenticatedUser
    request: Request
    background_tasks: BackgroundTasks
    tenant_id: str | None


def user_status_role_error(ctx: AuthenticatedUser):
    if ctx.user.role not in (ROLE_SUPERADMIN, ROLE_ORG_ADMIN):
        return forbidden(msg.AUTH_MESSAGES["UNAUTHORIZED_ACTION"])
    return None


def user_status_self_error(ctx: AuthenticatedUser, user_id: str):
    if str(ctx.user.id) == user_id:
        return error(msg.cannot_change_own_status(ctx.user.role), 400)
    return None


def user_id_error(user_id: str):
    if not is_valid_id(user_id):
        return error(msg.USER_MESSAGES["USER_NOT_FOUND"], 404, field="user")
    return None


def _is_unique_index_violation(exc: IntegrityError, index_name: str, sqlite_fallback: str) -> bool:
    original = getattr(exc, "orig", None)
    diagnostic = getattr(original, "diag", None)
    constraint_name = getattr(diagnostic, "constraint_name", None)
    if constraint_name == index_name:
        return True
    error_text = str(original)
    return index_name in error_text or sqlite_fallback in error_text


def is_superadmin_unique_violation(exc: IntegrityError) -> bool:
    return _is_unique_index_violation(
        exc, SUPERADMIN_UNIQUE_INDEX_NAME, "UNIQUE constraint failed: users.role"
    )


def is_org_admin_unique_violation(exc: IntegrityError) -> bool:
    return _is_unique_index_violation(
        exc, ORG_ADMIN_UNIQUE_INDEX_NAME, "UNIQUE constraint failed: users.tenantId"
    )


def role_uniqueness_violation_response(exc: IntegrityError):
    """Map database role-uniqueness IntegrityError to a consistent 409 Conflict response."""
    if is_superadmin_unique_violation(exc):
        return error(msg.USER_MESSAGES["SUPERADMIN_ALREADY_EXISTS"], 409, field="role")
    if is_org_admin_unique_violation(exc):
        return error(msg.USER_MESSAGES["ORG_ADMIN_ALREADY_EXISTS"], 409, field="role")
    return None


async def existing_user_error(session, email: str, phone: str | None, secondary_phone: str | None = None):
    return await contact_conflict(session, email, (phone, secondary_phone))


async def superadmin_role_conflict(session, role: str, exclude_user_id: str | None = None):
    if role != ROLE_SUPERADMIN:
        return None
    stmt = select(User.id).where(User.role == ROLE_SUPERADMIN).limit(1)
    if exclude_user_id:
        stmt = stmt.where(User.id != exclude_user_id)
    if (await session.execute(stmt)).scalar_one_or_none():
        return error(msg.USER_MESSAGES["SUPERADMIN_ALREADY_EXISTS"], 409, field="role")
    return None


async def org_admin_role_conflict(
    session, role: str, tenant_id: str | None, exclude_user_id: str | None = None
):
    """Return 409 Conflict when the target tenant already has a non-deleted Org Admin."""
    if role != ROLE_ORG_ADMIN or not tenant_id:
        return None
    stmt = (
        select(User.id)
        .where(
            User.role == ROLE_ORG_ADMIN,
            User.tenantId == tenant_id,
            User.isDeleted.is_(False),
        )
        .limit(1)
    )
    if exclude_user_id:
        stmt = stmt.where(User.id != exclude_user_id)
    if (await session.execute(stmt)).scalar_one_or_none():
        return error(msg.USER_MESSAGES["ORG_ADMIN_ALREADY_EXISTS"], 409, field="role")
    return None


async def create_user_record(session, body: CreateUserRequest, ctx: AuthenticatedUser, tenant_id: str | None):
    role_conflict = await superadmin_role_conflict(session, body.role) or await org_admin_role_conflict(
        session, body.role, tenant_id
    )
    if role_conflict:
        return role_conflict, None, None
    duplicate = await existing_user_error(session, body.email, body.phone, body.secondaryPhone)
    if duplicate:
        return duplicate, None, None
    password = generate_temp_password(12)
    user_data = await persist_admin_user(session, build_admin_user(body, ctx, tenant_id, password))
    return None, user_data, password


async def existing_organization_error(
    session,
    email: str | None,
    phone: str | None,
    secondary_phone: str | None = None,
    exclude_id: str | None = None,
):
    return await contact_conflict(
        session,
        email,
        (phone, secondary_phone),
        exclude_organization_id=exclude_id,
    )


async def validate_organization_update(
    session, organization: Organization, body: UpdateOrganizationRequest, organization_id: str
) -> tuple[object | None, bool]:
    contact_error = phone_pair_error(
        body.phone if body.phone is not None else organization.phone,
        body.secondaryPhone if body.secondaryPhone is not None else organization.secondaryPhone,
    )
    if contact_error:
        return contact_error, False

    email = body.email if body.email and body.email != organization.email else None
    phone = body.phone if body.phone and body.phone != organization.phone else None
    secondary_phone = (
        body.secondaryPhone
        if body.secondaryPhone and body.secondaryPhone != organization.secondaryPhone
        else None
    )
    duplicate = await existing_organization_error(
        session, email, phone, secondary_phone, exclude_id=organization_id
    )
    return duplicate, duplicate is not None


async def unique_tenant_id(session) -> str:
    while True:
        candidate = f"tenant_{secrets.token_hex(8)}"
        result = await session.execute(select(Organization).where(Organization.tenantId == candidate))
        if not result.scalar_one_or_none():
            return candidate


def _user_lookup_stmt(tenant_id: str | None, condition):
    stmt = select(User).where(condition)
    return stmt.where(User.tenantId == tenant_id) if tenant_id else stmt


def build_admin_user(
    body: CreateUserRequest, ctx: AuthenticatedUser, tenant_id: str | None, password: str
) -> User:
    return User(
        tenantId=tenant_id,
        name=body.name,
        email=body.email,
        password=hash_password(password),
        role=body.role,
        designation=body.designation,
        phone=body.phone,
        secondaryPhone=body.secondaryPhone,
        isEmailVerified=True,
        isActive=True,
        needsPasswordChange=True,
        tokenVersion=0,
        createdBy=UserCreatedBy(
            type=(
                ctx.user.role
                if ctx.user.role in (ROLE_SUPERADMIN, ROLE_ORG_ADMIN, CREATOR_TYPE_SELF)
                else ROLE_SUPERADMIN
            ),
            userId=ctx.user.id,
        ).model_dump(mode="json"),
    )


async def persist_admin_user(session, user: User) -> dict:
    session.add(user)
    await session.flush()
    return {
        "id": str(user.id),
        "tenantId": str(user.tenantId) if user.tenantId else None,
        "name": user.name,
        "email": user.email,
    }


def user_list_statement(ctx: AuthenticatedUser, role: str | None, is_active: str | None):
    stmt = select(User).where(User.id != ctx.user.id)
    if ctx.user.role != ROLE_SUPERADMIN:
        stmt = stmt.where(User.tenantId == ctx.tenant_id)
    if role and role.strip():
        stmt = stmt.where(User.role == role.strip())
    if is_active is not None and is_active.strip() != "":
        stmt = stmt.where(User.isActive.is_(is_active.lower() == "true"))
    return stmt


async def user_creator_ids(session, search: str | None, ctx: AuthenticatedUser) -> list:
    if not search:
        return []
    stmt = select(User.id).where(or_(User.name.ilike(f"%{search}%"), User.email.ilike(f"%{search}%")))
    if ctx.user.role != ROLE_SUPERADMIN:
        stmt = stmt.where(User.tenantId == ctx.tenant_id)
    return [row[0] for row in (await session.execute(stmt)).all()]


async def load_user_page(session, stmt, page: int, limit: int):
    return await paginate_stmt(session, stmt, page=page, limit=limit)


async def build_admin_users(session, users: list[User]) -> list[dict]:
    ids = {created_by_user_id(user.createdBy) for user in users}
    ids.discard(None)
    creators_result = await session.execute(select(User).where(User.id.in_(list(ids)))) if ids else None
    creators = {creator.id: creator for creator in creators_result.scalars().all()} if creators_result else {}
    return [user_admin_dict(user, creators.get(created_by_user_id(user.createdBy))) for user in users]


async def build_admin_user_detail(session, user: User) -> dict:
    creator = await _load_creator(session, user.createdBy)
    result = user_admin_dict(user, creator)
    organization = await _load_organization_by_tenant(session, user.tenantId)
    result["organization"] = organization_summary(organization)
    return result


async def _load_organization_by_tenant(session, tenant_id: str | None) -> Organization | None:
    if not tenant_id:
        return None
    result = await session.execute(select(Organization).where(Organization.tenantId == tenant_id))
    return result.scalar_one_or_none()


def user_list_message(users: list, search: str | None, is_active: str | None, role: str | None) -> str:
    if users:
        return msg.USER_MESSAGES["USER_LIST_RETRIEVED"]
    if search or is_active or role:
        return msg.USER_MESSAGES["NO_USERS_MATCH_CRITERIA"]
    return msg.USER_MESSAGES["NO_USERS_AVAILABLE"]


def user_status_response(result: dict, is_active: bool, user_id: str, actor_id: str):
    action = msg.USER_MESSAGES["USER_ACTIVATED"] if is_active else msg.USER_MESSAGES["USER_DEACTIVATED"]
    logger.info(
        "[PATCH-USER-STATUS] %s | target_user=%s | status=%s | by=%s",
        action.upper(),
        user_id,
        is_active,
        actor_id,
    )
    return success(result, action)


def toggle_user_record(user: User) -> tuple[dict, bool]:
    new_status = not user.isActive
    user.isActive = new_status
    user.updatedAt = datetime.now(UTC)
    return _user_status_result(user, new_status), new_status


async def toggle_tenant_user(session, user_id: str, tenant_id: str | None):
    user = (await session.execute(_user_lookup_stmt(tenant_id, User.id == user_id))).scalar_one_or_none()
    if not user:
        return None
    return toggle_user_record(user)


def _user_status_result(user: User, is_active: bool) -> dict:
    return {
        "id": str(user.id),
        "tenantId": str(user.tenantId) if user.tenantId else None,
        "isActive": is_active,
    }


def _count_expert_reviews_in_df(deployment_framework: DeploymentFramework, user_id: str) -> int:
    count = 0
    for package in deployment_framework.packages or []:
        if isinstance(package, dict):
            expert_rev = package.get("expertReview") or {}
            if str(expert_rev.get("assignedExpert", "")) == user_id:
                count += 1
        else:
            expert_rev = getattr(package, "expertReview", None)
            if expert_rev and str(getattr(expert_rev, "assignedExpert", "")) == user_id:
                count += 1
    return count


async def _count_assigned_reviews(session, user: User, user_id: str) -> int:
    all_dfs_stmt = select(DeploymentFramework).where(DeploymentFramework.isDeleted.is_(False))
    if user.tenantId:
        all_dfs_stmt = all_dfs_stmt.where(DeploymentFramework.tenantId == user.tenantId)
    all_dfs_res = await session.execute(all_dfs_stmt)
    return sum(
        _count_expert_reviews_in_df(deployment_framework, user_id)
        for deployment_framework in all_dfs_res.scalars().all()
    )


async def _count_created_users(session, user: User, user_id: str) -> int:
    all_users_stmt = select(User).where(User.id != user.id, User.isDeleted.is_(False))
    if user.tenantId:
        all_users_stmt = all_users_stmt.where(User.tenantId == user.tenantId)
    all_users_res = await session.execute(all_users_stmt)
    count = 0
    for created_user in all_users_res.scalars().all():
        if (
            isinstance(created_user.createdBy, dict)
            and str(created_user.createdBy.get("userId", "")) == user_id
        ):
            count += 1
    return count


async def _count_created_orgs(session, user_id: str) -> int:
    org_stmt = select(Organization).where(Organization.isDeleted.is_(False))
    org_res = await session.execute(org_stmt)
    count = 0
    for organization in org_res.scalars().all():
        if (
            isinstance(organization.createdBy, dict)
            and str(organization.createdBy.get("userId", "")) == user_id
        ):
            count += 1
    return count


async def check_user_dependencies(session, user: User) -> dict[str, int]:
    """Check if any operational records, assignments, reviews, or creations depend on this user."""
    user_id = str(user.id)

    expert_reviews_count = await _count_assigned_reviews(session, user, user_id)
    created_users_count = await _count_created_users(session, user, user_id)
    org_count = await _count_created_orgs(session, user_id)

    return {
        "assigned_audits": await count_query_rows(
            session,
            select(FrameworkAssignment).where(
                FrameworkAssignment.assignedAuditorId == user_id,
                FrameworkAssignment.isDeleted.is_(False),
            ),
        ),
        "frameworks": await count_query_rows(
            session,
            select(Framework).where(
                Framework.uploadedBy == user_id,
                Framework.isDeleted.is_(False),
            ),
        ),
        "deployment_frameworks": await count_query_rows(
            session,
            select(DeploymentFramework).where(
                DeploymentFramework.uploadedBy == user_id,
                DeploymentFramework.isDeleted.is_(False),
            ),
        ),
        "expert_access": await count_query_rows(
            session,
            select(FrameworkAccess).where(FrameworkAccess.expertId == user_id),
        ),
        "assigned_reviews": expert_reviews_count,
        "created_users": created_users_count,
        "framework_categories": await count_query_rows(
            session,
            select(FrameworkCategory).where(
                FrameworkCategory.createdBy == user_id,
                FrameworkCategory.isDeleted.is_(False),
            ),
        ),
        "deployment_documents": await count_query_rows(
            session,
            select(DeploymentDocument).where(DeploymentDocument.uploadedBy == user_id),
        ),
        "created_organizations": org_count,
    }


async def delete_user_record(session, user: User) -> dict:
    result = {"id": str(user.id), "tenantId": str(user.tenantId) if user.tenantId else None}
    await session.delete(user)
    return result


def organization_list_query(is_active: str | None, search: str | None):
    stmt = select(Organization)
    if is_active is not None:
        stmt = stmt.where(Organization.isActive.is_(is_active.lower() == "true"))
    return apply_search_filter(Organization, search, ["name", "email", "tenantId", "phone"], stmt)


def organization_sort_fields() -> list[str]:
    return ["name", "email", "tenantId", "createdAt", "updatedAt"]


async def build_organization_list(session, organizations: list[Organization]) -> list[dict]:
    creator_ids = {cid for item in organizations if (cid := created_by_user_id(item.createdBy)) is not None}
    creators = await _load_creators(session, creator_ids)
    return [
        organization_dict(item, creators.get(created_by_user_id(item.createdBy))) for item in organizations
    ]


async def _load_creators(session, creator_ids: set[str]) -> dict:
    if not creator_ids:
        return {}
    result = await session.execute(select(User).where(User.id.in_(list(creator_ids))))
    return {user.id: user for user in result.scalars().all()}


async def load_organization_detail(
    session,
    organization_id: str,
    query: OrganizationUserPage,
):
    organization = await session.get(Organization, organization_id)
    if not organization:
        return None, 0
    creator = await _load_creator(session, organization.createdBy)
    users_stmt = _organization_users_query(
        organization.tenantId,
        query.search,
        query.is_active,
        query.sort_by,
        query.sort_order,
    )
    users, pagination = await paginate_stmt(session, users_stmt, page=query.page, limit=query.limit)
    detail = organization_dict(organization, creator)
    detail["users"] = {"data": [sanitize_user(user) for user in users], "pagination": pagination}
    return detail, len(users)


async def _load_creator(session, created_by):
    creator_id = created_by_user_id(created_by)
    return await session.get(User, creator_id) if creator_id else None


def _organization_users_query(
    tenant_id: str,
    search: str | None,
    is_active: str | None,
    sort_by: str | None,
    sort_order: str | None,
):
    stmt = select(User).where(User.tenantId == tenant_id)
    if is_active is not None:
        stmt = stmt.where(User.isActive.is_(is_active.lower() == "true"))
    stmt = apply_search_filter(User, search, ["name", "email"], stmt)
    return apply_sort(
        User,
        stmt,
        SortOptions(
            field=sort_by,
            order=sort_order,
            allowed_fields=["name", "email", "createdAt", "updatedAt"],
        ),
    )


def create_organization_record(
    body: CreateOrganizationRequest,
    tenant_id: str,
    creator_id: str,
    creator_role: str,
    now: datetime,
) -> Organization:
    return Organization(
        tenantId=tenant_id,
        name=body.name,
        email=body.email,
        phone=body.phone,
        secondaryPhone=body.secondaryPhone,
        avatar=body.avatar,
        address=_organization_address(body.address),
        createdBy=OrganizationCreatedBy(type=creator_role, userId=creator_id).model_dump(mode="json"),
        createdAt=now,
        updatedAt=now,
    )


def _organization_address(body_address):
    return OrganizationAddress(
        permanentAddress=AddressBlock(
            **(
                body_address.permanentAddress.model_dump(exclude_none=True)
                if body_address and body_address.permanentAddress
                else {}
            )
        ),
        temporaryAddress=AddressBlock(
            **(
                body_address.temporaryAddress.model_dump(exclude_none=True)
                if body_address and body_address.temporaryAddress
                else {}
            )
        ),
    ).model_dump(mode="json")


def apply_organization_update(organization: Organization, body: UpdateOrganizationRequest) -> None:
    if body.name is not None:
        organization.name = body.name
    if body.isActive is not None:
        organization.isActive = body.isActive
    if body.avatar is not None:
        organization.avatar = body.avatar
    if body.email is not None:
        organization.email = body.email
    if body.phone is not None:
        organization.phone = body.phone
    if body.secondaryPhone is not None:
        organization.secondaryPhone = body.secondaryPhone
    if body.address:
        organization.address = _merge_organization_address(organization.address, body.address)
        flag_modified(organization, "address")
    organization.updatedAt = datetime.now(UTC)


def _merge_organization_address(current, body_address):
    return merge_address(current, body_address.permanentAddress, body_address.temporaryAddress)


async def organization_response(session, organization: Organization) -> dict:
    creator = await _load_creator(session, organization.createdBy)
    return organization_dict(organization, creator)


async def organization_identity(session, organization_id: str) -> tuple[str, str] | None:
    organization = await session.get(Organization, organization_id)
    if not organization:
        return None
    return str(organization.id), organization.tenantId


def organization_deletion_response(organization_id: str, tenant_id: str):
    return success(
        {
            "organization_id": organization_id,
            "tenant_id": tenant_id,
        },
        msg.ORGANIZATION_MESSAGES["ORGANIZATION_DELETED"],
    )


def format_organization_conflict_reasons(dependencies: dict) -> list[str]:
    reasons: list[str] = []
    specs = [
        ("users", "user", "users"),
        ("assignments", "framework assignment", "framework assignments"),
        ("deployment_frameworks", "deployed framework", "deployed frameworks"),
        ("deployment_documents", "deployment document", "deployment documents"),
        ("compliance_analyses", "compliance analysis", "compliance analyses"),
        ("endpoint_devices", "endpoint device", "endpoint devices"),
    ]
    for key, singular, plural in specs:
        count = dependencies.get(key, 0)
        if count > 0:
            reasons.append(f"{count} {plural if count > 1 else singular}")
    return reasons


def format_user_conflict_reasons(dependencies: dict) -> list[str]:
    reasons: list[str] = []
    specs = [
        ("assigned_audits", "assigned framework audit", "assigned framework audits"),
        ("assigned_reviews", "assigned package review", "assigned package reviews"),
        ("frameworks", "uploaded industry framework", "uploaded industry frameworks"),
        ("deployment_frameworks", "deployed framework", "deployed frameworks"),
        ("deployment_documents", "uploaded deployment document", "uploaded deployment documents"),
        (
            "expert_access",
            "framework category review access permission",
            "framework category review access permissions",
        ),
        ("created_users", "active created user", "active created users"),
        ("framework_categories", "created framework category", "created framework categories"),
        ("created_organizations", "created organization", "created organizations"),
    ]
    for key, singular, plural in specs:
        count = dependencies.get(key, 0)
        if count > 0:
            reasons.append(f"{count} {plural if count > 1 else singular}")
    return reasons


# ------------------------------------------------------------------------
# User update workflow helpers
# ------------------------------------------------------------------------


def user_by_tenant_stmt(tenant_id: str | None, *extra):
    stmt = select(User)
    if tenant_id:
        stmt = stmt.where(User.tenantId == tenant_id)
    for clause in extra:
        stmt = stmt.where(clause)
    return stmt


def validate_organization_admin_permission(user: User, actor: User) -> bool:
    """Validate if organization-admin has permission to access/modify a user in their organization."""
    return bool(
        user.tenantId
        and actor.tenantId
        and str(user.tenantId) == str(actor.tenantId)
        and user.role not in {ROLE_SUPERADMIN, ROLE_GLOBAL_EXPERT}
    )


def apply_user_updates(user: User, body: UpdateUserRequest):
    """Apply updates to user object."""
    if body.name:
        user.name = body.name
    if body.role:
        user.role = body.role
    if body.designation is not None:
        user.designation = body.designation
    if body.secondaryPhone is not None:
        user.secondaryPhone = body.secondaryPhone
    if body.phone and body.phone != user.phone:
        user.phone = body.phone
    user.updatedAt = datetime.now(UTC)


def validate_user_update_permissions(
    current_user: AuthenticatedUser, target_user: User, new_role: str | None
) -> tuple[bool, str | None, int | None]:
    validators = (_self_role_change_error, _organization_admin_update_error, _superadmin_update_error)
    for validator in validators:
        validation_error = validator(current_user, target_user, new_role)
        if validation_error:
            return validation_error
    return True, None, None


def _self_role_change_error(current_user: AuthenticatedUser, target_user: User, new_role: str | None):
    actor = current_user.user
    if str(actor.id) == str(target_user.id) and new_role and new_role != actor.role:
        return False, msg.cannot_change_own_role(actor.role), 400
    return None


def _organization_admin_update_error(
    current_user: AuthenticatedUser, target_user: User, new_role: str | None
):
    actor = current_user.user
    if actor.role != ROLE_ORG_ADMIN:
        return None
    if not validate_organization_admin_permission(target_user, actor):
        return False, msg.AUTH_MESSAGES["UNAUTHORIZED_ACTION"], 403
    restricted_roles = {ROLE_SUPERADMIN, ROLE_ORG_ADMIN, ROLE_GLOBAL_EXPERT}
    if new_role and new_role != target_user.role and new_role in restricted_roles:
        return (
            False,
            msg.role_assignment_restriction(actor.role, "organization-admin, super-admin, or global-expert"),
            403,
        )
    return None


def _superadmin_update_error(current_user: AuthenticatedUser, target_user: User, new_role: str | None):
    actor = current_user.user
    if (
        actor.role == ROLE_SUPERADMIN
        and target_user.role == ROLE_SUPERADMIN
        and new_role
        and new_role != ROLE_SUPERADMIN
        and str(actor.id) != str(target_user.id)
    ):
        return False, msg.USER_MESSAGES["CANNOT_CHANGE_ADMIN_ROLE"], 400
    return None


async def _update_role_conflict(session, user: User, new_role: str | None):
    if not new_role:
        return None
    if new_role == ROLE_SUPERADMIN and user.role != ROLE_SUPERADMIN:
        return await superadmin_role_conflict(session, new_role, str(user.id))
    if new_role == ROLE_ORG_ADMIN and user.role != ROLE_ORG_ADMIN:
        tenant_id = str(user.tenantId) if user.tenantId else None
        return await org_admin_role_conflict(session, new_role, tenant_id, str(user.id))
    return None


def _changed_update_phones(user: User, body: UpdateUserRequest) -> tuple[str | None, str | None]:
    primary = body.phone if body.phone and body.phone != user.phone else None
    secondary = (
        body.secondaryPhone if body.secondaryPhone and body.secondaryPhone != user.secondaryPhone else None
    )
    return primary, secondary


async def validate_user_update_request(
    session, current_user: AuthenticatedUser, user: User, body: UpdateUserRequest
):
    """Validate all business constraints, permissions, and contacts for updating a user."""
    is_valid, error_msg, status_code = validate_user_update_permissions(current_user, user, body.role)
    if not is_valid:
        return error(error_msg, status_code)

    specialist_role_error = await validate_org_framework_specialist_role_change(session, user, body.role)
    if specialist_role_error:
        return specialist_role_error

    role_error = await _update_role_conflict(session, user, body.role)
    if role_error:
        return role_error

    phone_error = phone_pair_error(
        body.phone if body.phone is not None else user.phone,
        body.secondaryPhone if body.secondaryPhone is not None else user.secondaryPhone,
    )
    if phone_error:
        return phone_error

    return await contact_conflict(
        session,
        phone_numbers=_changed_update_phones(user, body),
        exclude_user_id=str(user.id),
    )


async def execute_user_update(
    session,
    user: User,
    body: UpdateUserRequest,
    context: UserUpdateContext,
) -> dict:
    """Apply updates to user record and schedule Org Admin notifications."""
    apply_user_updates(user, body)
    result = {"id": str(user.id), "tenantId": str(user.tenantId) if user.tenantId else None}
    if context.tenant_id:
        await notify_org_admins(
            session,
            context.background_tasks,
            context.request,
            context.tenant_id,
            NotificationContent(
                event_type="org_user.updated",
                title="User Updated",
                message=f"{context.actor.user.name} updated profile for {user.name}.",
                target_path=f"/profiles/{user.id}",
                entity_id=str(user.id),
            ),
            exclude_user_id=str(context.actor.user.id),
        )
    return result


TEMPLATES_DIR = Path(vora_shared.__file__).resolve().parent / "templates"
TENANT_SCOPED_ROLES = {
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_IT_ADMIN,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
}
RESTRICTED_ROLES_FOR_ORGANIZATION_ADMIN = {ROLE_SUPERADMIN, ROLE_ORG_ADMIN, ROLE_GLOBAL_EXPERT}


def build_user_search_conditions(search: str, creator_ids: list):
    """Build search conditions for user query."""
    conditions = [
        User.name.ilike(f"%{search}%"),
        User.email.ilike(f"%{search}%"),
        User.role.ilike(f"%{search}%"),
        User.phone.ilike(f"%{search}%"),
    ]
    if creator_ids:
        conditions.append(User.createdBy["userId"].astext.in_(creator_ids))
    return conditions


def validate_user_creation_permissions(
    current_role: str, body: CreateUserRequest, creator_tenant_id: str | None
) -> tuple[str | None, object | None]:
    """Validate user creation permissions and return (tenant_id, error_response)."""
    if current_role == ROLE_ORG_ADMIN and body.role in RESTRICTED_ROLES_FOR_ORGANIZATION_ADMIN:
        return None, error(
            msg.role_restriction(current_role, ORG_ADMIN_RESTRICTED_ROLE_DESCRIPTION),
            403,
        )

    if current_role == ROLE_SUPERADMIN and body.role in TENANT_SCOPED_ROLES and not body.tenantId:
        return None, error(
            msg.format_message(msg.TENANT_MESSAGES["TENANT_ID_REQUIRED_ROLE"], role=body.role),
            400,
            field="tenantId",
        )

    if current_role == ROLE_SUPERADMIN:
        new_tenant_id = body.tenantId if body.role in TENANT_SCOPED_ROLES else None
    else:
        new_tenant_id = creator_tenant_id

    return new_tenant_id, None


def render_temp_password_email(name: str, email: str, temp_password: str) -> str:
    """Render temp-password onboarding email template."""
    return load_template(
        TEMPLATES_DIR,
        "temp-password",
        {"userName": name, "userEmail": email, "tempPassword": temp_password},
    )
