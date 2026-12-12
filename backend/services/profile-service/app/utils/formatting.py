"""Mirrors `data-formatter.service.js` from profile-service-main."""

from typing import Any

from vora_shared import data_format
from vora_shared import messages as msg
from vora_shared.models.organization import Organization
from vora_shared.models.user import User
from vora_shared.roles import (
    CREATOR_TYPE_SELF,
    ROLE_ORG_ADMIN,
    ROLE_SUPERADMIN,
)


def _cb_get(created_by: Any, key: str, default=None):
    if created_by is None:
        return default
    if isinstance(created_by, dict):
        return created_by.get(key, default)
    return getattr(created_by, key, default)


def format_created_by(created_by: Any, creator: User | None = None) -> dict:
    ctype = _cb_get(created_by, "type") or CREATOR_TYPE_SELF
    if ctype == CREATOR_TYPE_SELF and creator is None and not _cb_get(created_by, "userId"):
        return {"type": CREATOR_TYPE_SELF, "user": None}
    if ctype in (ROLE_SUPERADMIN, ROLE_ORG_ADMIN) or creator is not None or _cb_get(created_by, "userId"):
        return _format_known_creator(ctype, created_by, creator)
    return _format_unrecognized_creator(ctype)


def _format_known_creator(creator_type: str, created_by: Any, creator: User | None) -> dict:
    user_id = _cb_get(created_by, "userId")
    if creator is not None or user_id:
        return {"type": creator_type, "user": data_format.format_user_ref(creator, user_id)}
    return {"type": creator_type, "user": None}


def _format_unrecognized_creator(creator_type: str) -> dict:
    return {"type": creator_type or msg.PROFILE_MESSAGES["UNKNOWN_CREATOR_TYPE"], "user": None}


def default_address_block() -> dict:
    return {"country": None, "state": None, "city": None, "locality": None}


def _block_dict(block: Any) -> dict:
    if block is None:
        return default_address_block()
    if isinstance(block, dict):
        return {**default_address_block(), **block}
    if hasattr(block, "model_dump"):
        return block.model_dump()
    return default_address_block()


def address_dict(address: Any) -> dict:
    if address is None:
        return {
            "permanentAddress": default_address_block(),
            "temporaryAddress": default_address_block(),
        }
    if isinstance(address, dict):
        return {
            "permanentAddress": _block_dict(address.get("permanentAddress")),
            "temporaryAddress": _block_dict(address.get("temporaryAddress")),
        }
    return {
        "permanentAddress": _block_dict(getattr(address, "permanentAddress", None)),
        "temporaryAddress": _block_dict(getattr(address, "temporaryAddress", None)),
    }


def merge_address(
    existing: Any,
    permanent: Any = None,
    temporary: Any = None,
) -> dict:
    """Deep-merge address block updates into a JSONB-friendly dict."""
    addr = address_dict(existing)
    if permanent is not None:
        updates = (
            permanent.model_dump(exclude_unset=True) if hasattr(permanent, "model_dump") else dict(permanent)
        )
        addr["permanentAddress"] = {**addr["permanentAddress"], **updates}
    if temporary is not None:
        updates = (
            temporary.model_dump(exclude_unset=True) if hasattr(temporary, "model_dump") else dict(temporary)
        )
        addr["temporaryAddress"] = {**addr["temporaryAddress"], **updates}
    return addr


def organization_summary(organization: Organization | None) -> dict | None:
    if not organization:
        return None
    return {
        "id": str(organization.id),
        "name": organization.name,
        "email": organization.email,
        "phone": organization.phone,
        "secondaryPhone": organization.secondaryPhone,
        "avatar": organization.avatar,
        "address": address_dict(organization.address),
    }


def organization_dict(organization: Organization, creator: User | None = None) -> dict:
    """Curated organization representation used for create/update/toggle/list."""
    return {
        "id": str(organization.id),
        "tenantId": (
            str(organization.tenantId) if organization and getattr(organization, "tenantId", None) else None
        ),
        "name": organization.name,
        "email": organization.email,
        "phone": organization.phone,
        "secondaryPhone": organization.secondaryPhone,
        "isActive": organization.isActive,
        "avatar": organization.avatar,
        "address": address_dict(organization.address),
        "createdBy": format_created_by(organization.createdBy, creator),
        "createdAt": organization.createdAt,
        "updatedAt": organization.updatedAt,
    }


def sanitize_user(user: User) -> dict:
    """Public-safe user fields (no password/otp/tokenVersion)."""
    return {
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
        "designation": user.designation,
        "isActive": user.isActive,
        "isEmailVerified": user.isEmailVerified,
        "avatar": user.avatar,
        "createdAt": user.createdAt,
        "updatedAt": user.updatedAt,
    }


def user_admin_dict(user: User, creator: User | None = None) -> dict:
    """Matches the `transform` callback in `admin.controller.js#getAllUsers`."""
    return {
        "id": str(user.id),
        "tenantId": str(user.tenantId) if user and getattr(user, "tenantId", None) else None,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "designation": user.designation,
        "phone": user.phone,
        "secondaryPhone": user.secondaryPhone,
        "avatar": user.avatar,
        "createdBy": format_created_by(user.createdBy, creator),
        "isEmailVerified": user.isEmailVerified,
        "isActive": user.isActive,
        "createdAt": user.createdAt,
        "updatedAt": user.updatedAt,
    }


def created_by_user_id(created_by: Any) -> str | None:
    uid = _cb_get(created_by, "userId")
    return str(uid) if uid else None


def created_by_type(created_by: Any) -> str | None:
    return _cb_get(created_by, "type")
