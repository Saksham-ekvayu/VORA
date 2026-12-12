# Standard Library
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

# Project Imports
import vora_shared

# Third-party Packages
from fastapi import Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.database import Base, session_scope
from vora_shared.email import load_template
from vora_shared.models.deployment_compliance_analysis import DeploymentComplianceAnalysis
from vora_shared.models.deployment_document import DeploymentDocument
from vora_shared.models.deployment_framework import DeploymentFramework
from vora_shared.models.endpoint import EndpointDevice
from vora_shared.models.framework_assignment import FrameworkAssignment
from vora_shared.models.organization import AddressBlock, Organization, OrganizationAddress
from vora_shared.models.user import User, UserCreatedBy
from vora_shared.responses import error
from vora_shared.roles import (
    ORG_ADMIN_RESTRICTED_ROLE_DESCRIPTION,
    ROLE_GLOBAL_EXPERT,
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
    ROLE_ORG_IT_ADMIN,
    ROLE_SUPERADMIN,
)
from vora_shared.security import hash_password

TEMPLATES_DIR = Path(vora_shared.__file__).resolve().parent / "templates"
REGEX_OPTIONS_FIELD = "$options"
REGEX_PATTERN_FIELD = "$regex"
logger = logging.getLogger(__name__)


RESTRICTED_ROLES_FOR_ORGANIZATION_ADMIN = {ROLE_SUPERADMIN, ROLE_ORG_ADMIN, ROLE_GLOBAL_EXPERT}
TENANT_SCOPED_ROLES = {
    ROLE_ORG_ADMIN,
    ROLE_ORG_AUDITOR,
    ROLE_ORG_EXPERT,
    ROLE_ORG_IT_ADMIN,
    ROLE_ORG_FRAMEWORK_SPECIALIST,
}


@dataclass(frozen=True)
class UserFilterOptions:
    search: str | None
    is_active: str | None
    role: str | None
    current_role: str
    tenant_id: str
    creator_ids: list[str]


def require_organization_admin(
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)] = None,
) -> AuthenticatedUser:
    if ctx.user.role != ROLE_ORG_ADMIN:
        raise HTTPException(
            403,
            {
                "message": msg.format_message(msg.AUTH_MESSAGES["ROLE_REQUIRED"], role=ROLE_ORG_ADMIN),
                "field": "role",
            },
        )
    return ctx


def build_organization_address(body_address) -> OrganizationAddress:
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
    )


def add_address_updates(address, update_data: dict) -> None:
    if not address:
        return
    if address.permanentAddress:
        for key, value in address.permanentAddress.model_dump(exclude_unset=True).items():
            update_data[f"address.permanentAddress.{key}"] = value
    if address.temporaryAddress:
        for key, value in address.temporaryAddress.model_dump(exclude_unset=True).items():
            update_data[f"address.temporaryAddress.{key}"] = value


def build_organization_update_data(body) -> dict:
    update_data: dict = {}
    if body.name is not None:
        update_data["name"] = body.name
    if body.isActive is not None:
        update_data["isActive"] = body.isActive
    if body.avatar is not None:
        update_data["avatar"] = body.avatar
    if body.email is not None:
        update_data["email"] = body.email
    if body.phone is not None:
        update_data["phone"] = body.phone
    if body.secondaryPhone is not None:
        update_data["secondaryPhone"] = body.secondaryPhone

    add_address_updates(body.address, update_data)
    return update_data


def render_temp_password_email(name: str, email: str, temp_password: str) -> str:
    return load_template(
        TEMPLATES_DIR,
        "temp-password",
        {"userName": name, "userEmail": email, "tempPassword": temp_password},
    )


def build_user_update_data(body, user) -> dict:
    update_data: dict = {}
    if body.name:
        update_data["name"] = body.name
    if body.role:
        update_data["role"] = body.role
    if body.designation is not None:
        update_data["designation"] = body.designation
    if body.secondaryPhone is not None:
        update_data["secondaryPhone"] = body.secondaryPhone
    if body.phone and body.phone != user.phone:
        update_data["phone"] = body.phone
    return update_data


def build_users_filter(options: UserFilterOptions) -> dict[str, Any]:
    base_filter: dict[str, Any] = (
        {} if options.current_role == ROLE_SUPERADMIN else {"tenantId": options.tenant_id}
    )
    if options.role:
        base_filter["role"] = options.role
    if options.is_active is not None:
        base_filter["isActive"] = options.is_active.lower() == "true"

    additional_filters: dict[str, Any] = {}
    if options.search:
        search_conditions: list[dict[str, Any]] = [
            {"name": {REGEX_PATTERN_FIELD: options.search, REGEX_OPTIONS_FIELD: "i"}},
            {"email": {REGEX_PATTERN_FIELD: options.search, REGEX_OPTIONS_FIELD: "i"}},
            {"role": {REGEX_PATTERN_FIELD: options.search, REGEX_OPTIONS_FIELD: "i"}},
            {"phone": {REGEX_PATTERN_FIELD: options.search, REGEX_OPTIONS_FIELD: "i"}},
        ]
        if options.creator_ids:
            search_conditions.append({"createdBy.userId": {"$in": options.creator_ids}})
        additional_filters["$or"] = search_conditions

    return {**base_filter, **additional_filters}


def get_creator_search_query(search: str, current_role: str, tenant_id: str) -> dict:
    if current_role == ROLE_SUPERADMIN:
        return {
            "$or": [
                {"name": {REGEX_PATTERN_FIELD: search, REGEX_OPTIONS_FIELD: "i"}},
                {"email": {REGEX_PATTERN_FIELD: search, REGEX_OPTIONS_FIELD: "i"}},
            ]
        }
    return {
        "tenantId": tenant_id,
        "$or": [
            {"name": {REGEX_PATTERN_FIELD: search, REGEX_OPTIONS_FIELD: "i"}},
            {"email": {REGEX_PATTERN_FIELD: search, REGEX_OPTIONS_FIELD: "i"}},
        ],
    }


def _user_creation_permission_error(body, current_role: str):
    if current_role == ROLE_ORG_ADMIN and body.role in RESTRICTED_ROLES_FOR_ORGANIZATION_ADMIN:
        return error(
            msg.role_restriction(current_role, ORG_ADMIN_RESTRICTED_ROLE_DESCRIPTION),
            403,
        )
    if current_role == ROLE_SUPERADMIN and body.role in TENANT_SCOPED_ROLES and not body.tenantId:
        return error(
            msg.format_message(msg.TENANT_MESSAGES["TENANT_ID_REQUIRED_ROLE"], role=body.role),
            400,
            field="tenantId",
        )
    return None


def _resolve_new_user_tenant(body, ctx) -> str | None:
    if ctx.user.role == ROLE_SUPERADMIN:
        return body.tenantId if body.role in TENANT_SCOPED_ROLES else None
    return ctx.tenant_id


def _build_new_user(body, ctx, tenant_id: str | None, temp_password: str) -> User:
    return User(
        tenantId=tenant_id,
        name=body.name,
        email=body.email,
        password=hash_password(temp_password),
        role=body.role,
        designation=body.designation,
        phone=body.phone,
        secondaryPhone=body.secondaryPhone,
        isEmailVerified=True,
        isActive=True,
        needsPasswordChange=True,
        tokenVersion=0,
        createdBy=UserCreatedBy(type=ctx.user.role, userId=ctx.user.id),
    )


def validate_user_roles(body, user, current_role: str, current_id_str: str, target_id_str: str):
    validators = (_self_role_error, _organization_admin_role_error, _superadmin_role_error)
    for validator in validators:
        validation_error = validator(body, user, current_role, current_id_str, target_id_str)
        if validation_error:
            return validation_error
    return None


def _self_role_error(body, _user, current_role: str, current_id: str, target_id: str):
    if current_id == target_id and body.role and body.role != current_role:
        return error(msg.cannot_change_own_role(current_role), 400)
    return None


def _organization_admin_role_error(body, user, current_role: str, current_id: str, _target_id: str):
    if current_role != ROLE_ORG_ADMIN:
        return None
    if not (
        user.createdBy and user.createdBy.type == ROLE_ORG_ADMIN and str(user.createdBy.userId) == current_id
    ):
        return error(msg.AUTH_MESSAGES["ONLY_UPDATE_CREATED_USERS"], 403)
    if body.role and body.role != user.role and body.role in RESTRICTED_ROLES_FOR_ORGANIZATION_ADMIN:
        return error(
            msg.role_assignment_restriction(current_role, ORG_ADMIN_RESTRICTED_ROLE_DESCRIPTION),
            403,
        )
    return None


def _superadmin_role_error(body, user, current_role: str, current_id: str, target_id: str):
    if (
        current_role == ROLE_SUPERADMIN
        and user.role == ROLE_SUPERADMIN
        and body.role
        and body.role != ROLE_SUPERADMIN
        and current_id != target_id
    ):
        return error(msg.AUTH_MESSAGES["CANNOT_CHANGE_ADMIN_ROLE"], 400)
    return None


def build_profile_update_data(body, user) -> dict:
    update_data: dict = {}
    if body.name is not None and body.name != user.name:
        update_data["name"] = body.name
    if body.phone is not None and body.phone != user.phone:
        update_data["phone"] = body.phone
    if body.secondaryPhone is not None:
        update_data["secondaryPhone"] = body.secondaryPhone
    return update_data


async def cascade_delete_by_tenant(tenant_id: str) -> dict:
    """
    Generic cascade delete function - deletes all records from all tables that have tenantId column.

    Args:
        tenant_id: The tenant ID to delete data for

    Returns:
        dict: Count of deleted records from each table
    """
    async with session_scope() as session:
        return await _delete_by_column(session, "tenantId", tenant_id)


async def _delete_by_column(session, column_name: str, column_value: str, key_suffix: str = "") -> dict:
    result_summary = {}
    for mapper in Base.registry.mappers:
        model = mapper.class_
        deleted_count = await _delete_model_by_column(session, model, column_name, column_value)
        if deleted_count:
            result_summary[_delete_summary_key(model.__tablename__, key_suffix)] = deleted_count
    return result_summary


def _delete_summary_key(table_name: str, key_suffix: str) -> str:
    return f"{table_name}_{key_suffix}" if key_suffix else table_name


async def _delete_model_by_column(session, model, column_name: str, column_value: str) -> int:
    table_name = model.__tablename__
    if not hasattr(model, column_name):
        return 0
    try:
        result = await session.execute(delete(model).where(getattr(model, column_name) == column_value))
        deleted_count = result.rowcount or 0
        if deleted_count:
            logger.info("[CASCADE-DELETE] Deleted %s from %s by %s", deleted_count, table_name, column_name)
        return deleted_count
    except SQLAlchemyError as exc:
        logger.warning(
            "[CASCADE-DELETE] Error deleting from %s | %s | error=%s", table_name, column_name, exc
        )
        return 0


async def check_organization_dependencies(session, organization_id: str, tenant_id: str) -> dict[str, int]:
    """Check if any operational records, users, framework assignments, or deployment frameworks depend on this organization.

    Excludes soft-deleted records where applicable.
    """
    return {
        "users": await count_query_rows(
            session,
            select(User).where(User.tenantId == tenant_id, User.isDeleted.is_(False)),
        ),
        "assignments": await count_query_rows(
            session,
            select(FrameworkAssignment).where(
                (FrameworkAssignment.organizationId == organization_id)
                | (FrameworkAssignment.tenantId == tenant_id),
                FrameworkAssignment.isDeleted.is_(False),
            ),
        ),
        "deployment_frameworks": await count_query_rows(
            session,
            select(DeploymentFramework).where(
                DeploymentFramework.tenantId == tenant_id,
                DeploymentFramework.isDeleted.is_(False),
            ),
        ),
        "deployment_documents": await count_query_rows(
            session,
            select(DeploymentDocument).where(DeploymentDocument.tenantId == tenant_id),
        ),
        "compliance_analyses": await count_query_rows(
            session,
            select(DeploymentComplianceAnalysis).where(DeploymentComplianceAnalysis.tenantId == tenant_id),
        ),
        "endpoint_devices": await count_query_rows(
            session,
            select(EndpointDevice).where(EndpointDevice.tenantId == tenant_id),
        ),
    }


async def count_query_rows(session, statement) -> int:
    result = await session.execute(statement)
    return len(result.scalars().all())


async def delete_organization_record(session, organization: Organization):
    """Delete isolated organization record when no dependencies exist."""
    await session.delete(organization)
