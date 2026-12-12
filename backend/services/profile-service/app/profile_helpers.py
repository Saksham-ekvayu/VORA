import logging

from fastapi import UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import select
from vora_shared import messages as msg
from vora_shared.avatar_uploads import AvatarUploadError, save_avatar
from vora_shared.data_format import utcnow
from vora_shared.database import session_scope
from vora_shared.models.organization import Organization
from vora_shared.models.user import User
from vora_shared.responses import error

from app.schemas.user import ProfileUpdateRequest
from app.utils.formatting import (
    created_by_user_id,
    format_created_by,
    organization_summary,
)

logger = logging.getLogger(__name__)


async def load_profile_related_data(
    user: User,
) -> tuple[User | None, Organization | None, object | None]:
    creator_id = created_by_user_id(user.createdBy)
    async with session_scope() as session:
        creator = await session.get(User, str(creator_id)) if creator_id else None
        organization = await load_profile_organization(session, user.tenantId)
        if organization and not organization.isActive:
            return (
                creator,
                organization,
                error(msg.AUTH_MESSAGES["ORGANIZATION_NOT_ACTIVE"], 403, field="organization"),
            )
    return creator, organization, None


async def load_profile_organization(session, tenant_id: str | None) -> Organization | None:
    if not tenant_id:
        return None
    result = await session.execute(select(Organization).where(Organization.tenantId == tenant_id))
    return result.scalar_one_or_none()


def build_profile_response(user: User, creator: User | None, organization: Organization | None) -> dict:
    return {
        "tenantId": str(user.tenantId) if user.tenantId else None,
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "designation": user.designation,
        "phone": user.phone,
        "secondaryPhone": user.secondaryPhone or None,
        "avatar": user.avatar or None,
        "isEmailVerified": user.isEmailVerified,
        "createdAt": user.createdAt,
        "updatedAt": user.updatedAt,
        "createdBy": format_created_by(user.createdBy, creator),
        "organization": organization_summary(organization),
    }


def profile_name_error(body: ProfileUpdateRequest):
    if body.name is not None and not body.name.strip():
        return error(msg.PROFILE_MESSAGES["NAME_CANNOT_BE_EMPTY"], 400, field="name")
    return None


def has_profile_changes(body: ProfileUpdateRequest, user: User) -> bool:
    if body.name is not None and body.name != user.name:
        return True
    if body.phone is not None and body.phone != user.phone:
        return True
    return bool(body.secondaryPhone is not None and body.secondaryPhone != user.secondaryPhone)


def apply_profile_updates(user: User, body: ProfileUpdateRequest) -> None:
    if body.name is not None and body.name != user.name:
        user.name = body.name
    if body.phone is not None and body.phone != user.phone:
        user.phone = body.phone
    if body.secondaryPhone is not None and body.secondaryPhone != user.secondaryPhone:
        user.secondaryPhone = body.secondaryPhone
    user.updatedAt = utcnow()


async def save_avatar_or_error(
    avatar: UploadFile | None,
    owner_key: str,
    log_prefix: str,
) -> tuple[str | None, JSONResponse | None]:
    """Validate and store an uploaded avatar file, returning (url, None) or (None, error_response)."""
    if avatar is None:
        logger.warning("%s Validation failed | reason: avatar_required", log_prefix)
        return None, error(msg.PROFILE_MESSAGES["AVATAR_REQUIRED"], 400, field="avatar")
    try:
        avatar_url = await save_avatar(avatar, owner_key)
        logger.info("%s Avatar saved | url=%s", log_prefix, avatar_url)
        return avatar_url, None
    except AvatarUploadError as exc:
        logger.exception("%s Error | error: %s", log_prefix, exc.message)
        return None, error(exc.message, 400, field="avatar")
