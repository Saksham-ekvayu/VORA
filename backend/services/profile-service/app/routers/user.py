import logging
from typing import Annotated

from fastapi import APIRouter, Body, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.avatar_uploads import delete_avatar_file
from vora_shared.data_format import utcnow
from vora_shared.database import session_scope
from vora_shared.models import Organization
from vora_shared.models.user import User
from vora_shared.responses import error, success
from vora_shared.roles import ROLE_ORG_ADMIN

from app.contact_helpers import contact_conflict
from app.phone_helpers import phone_pair_error
from app.profile_helpers import (
    apply_profile_updates,
    build_profile_response,
    has_profile_changes,
    load_profile_related_data,
    profile_name_error,
    save_avatar_or_error,
)
from app.schemas.user import ProfileUpdateRequest

router = APIRouter(tags=["profile"])
logger = logging.getLogger(__name__)


def require_organization_admin(
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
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


@router.get("/my-profile")
async def get_profile(ctx: Annotated[AuthenticatedUser, Depends(authenticate)]):
    logger.info("[GET-PROFILE] Profile request | user_id: %s", ctx.user.id)
    user = ctx.user

    if not user.isActive:
        logger.warning("[GET-PROFILE] Inactive user attempted profile access: %s", ctx.user.id)
        return error(msg.USER_MESSAGES["USER_ACCOUNT_DEACTIVATED"], 400, field="user")

    creator, organization, organization_error = await load_profile_related_data(user)
    if organization_error:
        logger.warning("[GET-PROFILE] Organization organization is inactive for user: %s", ctx.user.id)
        return organization_error

    logger.info("[GET-PROFILE] Profile retrieved successfully | user_id: %s", ctx.user.id)
    return success(
        build_profile_response(user, creator, organization), msg.PROFILE_MESSAGES["PROFILE_RETRIEVED"]
    )


@router.patch("/update")
async def edit_profile(
    body: Annotated[ProfileUpdateRequest, Body()], ctx: Annotated[AuthenticatedUser, Depends(authenticate)]
):
    logger.info(
        "[PATCH-PROFILE] Update profile request | user_id: %s | fields: name=%s | phone=%s",
        ctx.user.id,
        body.name,
        body.phone,
    )
    name_error = profile_name_error(body)
    if name_error:
        logger.warning("[PATCH-PROFILE] Validation failed | user_id: %s | reason: name_is_empty", ctx.user.id)
        return name_error

    user = ctx.user

    # Check if there are any changes
    if not has_profile_changes(body, user):
        return error(msg.PROFILE_MESSAGES["NO_CHANGES_DETECTED"], 400)

    async with session_scope() as session:
        db_user = await session.get(User, str(user.id))
        if not db_user:
            return error(msg.USER_MESSAGES["USER_ACCOUNT_DEACTIVATED"], 400, field="user")

        pair_error = phone_pair_error(
            body.phone if body.phone is not None else db_user.phone,
            body.secondaryPhone if body.secondaryPhone is not None else db_user.secondaryPhone,
        )
        if pair_error:
            return pair_error

        changed_phones = (
            body.phone if body.phone and body.phone != db_user.phone else None,
            (
                body.secondaryPhone
                if body.secondaryPhone and body.secondaryPhone != db_user.secondaryPhone
                else None
            ),
        )
        contact_error = await contact_conflict(
            session,
            phone_numbers=changed_phones,
            exclude_user_id=str(user.id),
        )
        if contact_error:
            return contact_error

        # Apply updates
        apply_profile_updates(db_user, body)

        tenant = str(db_user.tenantId) if db_user.tenantId else None
        user_id = str(db_user.id)

    logger.info("[PATCH-PROFILE] Profile updated | user_id: %s | tenant: %s", ctx.user.id, tenant)
    return success({"id": user_id, "tenantId": tenant}, msg.PROFILE_MESSAGES["PROFILE_UPDATED"])


@router.post("/avatar")
async def update_avatar(
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
    avatar: Annotated[UploadFile | None, File()] = None,
):
    logger.info(
        "[POST-AVATAR] Avatar upload request | user_id: %s | filename: %s",
        ctx.user.id,
        avatar.filename if avatar else "None",
    )
    user = ctx.user
    avatar_url, upload_err = await save_avatar_or_error(avatar, str(user.id), "[POST-AVATAR]")
    if upload_err or avatar_url is None:
        return upload_err

    async with session_scope() as session:
        db_user = await session.get(User, str(user.id))
        if not db_user:
            return error(msg.USER_MESSAGES["USER_ACCOUNT_DEACTIVATED"], 400, field="user")
        old_avatar = db_user.avatar
        db_user.avatar = avatar_url
        db_user.updatedAt = utcnow()
        user_id = str(db_user.id)

    delete_avatar_file(old_avatar)

    logger.info("[POST-AVATAR] Avatar updated | user_id: %s | avatar_url: %s", ctx.user.id, avatar_url)
    return success({"id": user_id, "avatar": avatar_url}, msg.PROFILE_MESSAGES["AVATAR_UPDATED"])


@router.post("/organizations/my/avatar")
async def update_organization_avatar(
    ctx: Annotated[AuthenticatedUser, Depends(require_organization_admin)],
    avatar: Annotated[UploadFile | None, File()] = None,
):
    logger.info(
        "[POST-ORGANIZATION-AVATAR] Avatar upload request | user_id: %s | tenant: %s | filename: %s",
        ctx.user.id,
        ctx.tenant_id,
        avatar.filename if avatar else "None",
    )
    tenant_id = ctx.tenant_id
    avatar_url, upload_err = await save_avatar_or_error(
        avatar, f"organization-{tenant_id}", "[POST-ORGANIZATION-AVATAR]"
    )
    if upload_err or avatar_url is None:
        return upload_err

    async with session_scope() as session:
        current_organization = (
            await session.execute(select(Organization).where(Organization.tenantId == tenant_id))
        ).scalar_one_or_none()
        if not current_organization:
            return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 404, field="organization")

        old_avatar = current_organization.avatar
        current_organization.avatar = avatar_url
        current_organization.updatedAt = utcnow()
        organization_id = str(current_organization.id)

    delete_avatar_file(old_avatar)

    logger.info(
        "[POST-ORGANIZATION-AVATAR] Organization avatar updated | tenant_id: %s | organization_id: %s",
        ctx.tenant_id,
        organization_id,
    )
    return success(
        {"id": organization_id, "avatar": avatar_url},
        msg.PROFILE_MESSAGES["AVATAR_UPDATED"],
    )
