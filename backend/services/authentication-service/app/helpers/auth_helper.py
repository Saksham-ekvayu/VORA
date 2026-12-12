"""Authentication business helpers shared across auth and MFA routers."""

from __future__ import annotations

import logging
import secrets
from datetime import UTC, timedelta
from typing import Any

from fastapi import BackgroundTasks, Request
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared import messages as msg
from vora_shared.auth import sign_token
from vora_shared.data_format import utcnow
from vora_shared.database import session_scope
from vora_shared.models.organization import Organization
from vora_shared.models.user import User, UserOtp
from vora_shared.notifications import NotificationContent, notify_org_admins
from vora_shared.responses import error, success
from vora_shared.roles import ROLE_SUPERADMIN

logger = logging.getLogger(__name__)

MFA_CHALLENGE_EXPIRES_SECONDS = 300
OTP_EXPIRY_MINUTES = 5
RESEND_OTP_EXPIRY_MINUTES = 10


def public_user_payload(user: User) -> dict[str, Any]:
    """Serialize non-sensitive user fields for auth/login responses."""
    return {
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
        "needsPasswordChange": bool(getattr(user, "needsPasswordChange", False)),
        "mfaEnabled": bool(getattr(user, "mfaEnabled", False)),
    }


def otp_dict(otp: UserOtp | None) -> dict[str, Any] | None:
    if otp is None:
        return None
    return otp.model_dump(mode="json")


def parse_otp(raw: dict[str, Any] | None) -> UserOtp | None:
    if not raw:
        return None
    return UserOtp.model_validate(raw)


def validate_user_otp(
    user: User,
    email: str,
    submitted_otp: str,
    *,
    expected_purpose: str | None = None,
    log_prefix: str = "[VERIFY-OTP]",
) -> JSONResponse | None:
    """Validate stored OTP presence, optional purpose, expiry, and code match."""
    otp = parse_otp(user.otp)
    if not otp or not otp.code or not otp.expiresAt:
        logger.warning("%s OTP not found for: %s", log_prefix, email)
        return error(msg.AUTH_MESSAGES["OTP_NOT_FOUND"], 400, field="otp")

    if expected_purpose and otp.purpose and otp.purpose != expected_purpose:
        logger.warning(
            "%s Wrong OTP purpose for: %s | expected: %s | actual: %s",
            log_prefix,
            email,
            expected_purpose,
            otp.purpose,
        )
        return error(msg.AUTH_MESSAGES["OTP_WRONG_PURPOSE"], 400, field="otp")

    expires_at = otp.expiresAt
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at < utcnow():
        logger.warning("%s OTP expired for: %s", log_prefix, email)
        return error(msg.AUTH_MESSAGES["OTP_EXPIRED"], 400, field="otp")

    if otp.code != submitted_otp:
        logger.warning("%s Invalid OTP for: %s", log_prefix, email)
        return error(msg.AUTH_MESSAGES["OTP_INVALID"], 400, field="otp")

    return None


async def issue_mfa_challenge_response(session: AsyncSession, user: User) -> JSONResponse:
    """Generate a single-use MFA challenge nonce and return the 2FA challenge response."""
    nonce = secrets.token_hex(16)
    user.mfaChallengeNonce = nonce
    user.updatedAt = utcnow()
    await session.flush()

    tenant = str(user.tenantId) if user.tenantId else None
    challenge_token = sign_token(
        {
            "sub": str(user.id),
            "tenantId": tenant,
            "purpose": "mfa_challenge",
            "jti": nonce,
        },
        None,
        expires_delta=timedelta(seconds=MFA_CHALLENGE_EXPIRES_SECONDS),
    )
    logger.info("[LOGIN] 2FA challenge issued | user_id: %s", user.id)
    return success(
        {
            "requiresTwoFactor": True,
            "challengeToken": challenge_token,
            "method": "totp",
            "expiresInSeconds": MFA_CHALLENGE_EXPIRES_SECONDS,
            "user": {"email": user.email},
        },
        msg.AUTH_MESSAGES["MFA_CHALLENGE_REQUIRED"],
    )


def issue_session_token(user: User) -> str:
    """Sign a session JWT for an authenticated user."""
    return sign_token(
        {
            "sub": str(user.id),
            "tenantId": str(user.tenantId) if user.tenantId else None,
            "role": user.role,
            "tokenVersion": user.tokenVersion,
        },
        user.tenantId,
    )


async def invalidate_user_tokens(user_id: str) -> None:
    """Bump tokenVersion so previously issued JWTs become invalid."""
    async with session_scope() as session:
        user = await session.get(User, user_id)
        if not user:
            return
        user.tokenVersion += 1
        user.updatedAt = utcnow()


async def validate_login_user_and_org(
    session: AsyncSession,
    user: User | None,
    *,
    missing_user_status: int = 400,
    missing_user_message: str | None = None,
    missing_user_field: str | None = "email",
) -> JSONResponse | None:
    """Validate that a user exists, is active, email-verified, and belongs to an active org."""
    if not user:
        return error(
            missing_user_message or msg.AUTH_MESSAGES["USER_NOT_FOUND_EMAIL"],
            missing_user_status,
            field=missing_user_field,
        )
    if not user.isActive:
        return error(msg.AUTH_MESSAGES["ACCOUNT_DEACTIVATED"], 403, field="account")
    if not user.isEmailVerified:
        return error(msg.AUTH_MESSAGES["ACCOUNT_NOT_VERIFIED"], 400, field="email")
    if user.tenantId:
        org = (
            await session.execute(select(Organization).where(Organization.tenantId == user.tenantId))
        ).scalar_one_or_none()
        if not org:
            return error(msg.ORGANIZATION_MESSAGES["ORGANIZATION_NOT_FOUND"], 403, field="organization")
        if not org.isActive:
            return error(msg.AUTH_MESSAGES["ORGANIZATION_NOT_ACTIVE"], 403, field="organization")
    return None


async def validate_registration_conflict(
    session: AsyncSession, email: str, phone: str | None
) -> JSONResponse | None:
    """Validate that superadmin doesn't already exist and email/phone are unique."""
    superadmin_exists = (
        await session.execute(select(func.count()).select_from(User).where(User.role == ROLE_SUPERADMIN))
    ).scalar_one() > 0
    if superadmin_exists:
        logger.warning("[REGISTER] Registration blocked: Superadmin already exists. Email: %s", email)
        return error(msg.AUTH_MESSAGES["SUPERADMIN_ALREADY_EXISTS"], 409)

    existing_user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing_user:
        key = "ACCOUNT_DEACTIVATED" if not existing_user.isActive else "USER_ALREADY_EXISTS"
        return error(msg.AUTH_MESSAGES[key], 400, field="email")

    if phone:
        phone_user = (await session.execute(select(User).where(User.phone == phone))).scalar_one_or_none()
        if phone_user:
            if not phone_user.isActive:
                return error(msg.AUTH_MESSAGES["ACCOUNT_DEACTIVATED"], 400, field="phone")
            return error(msg.USER_MESSAGES["PHONE_ALREADY_EXISTS"], 400, field="phone")

    return None


async def notify_login_event(
    session: AsyncSession,
    background_tasks: BackgroundTasks,
    request: Request,
    *,
    tenant: str,
    user_id: str,
    user_name: str,
    user_role: str,
    token: str,
) -> None:
    """Dispatch organization admin notification for user login."""
    await notify_org_admins(
        session,
        background_tasks,
        request,
        tenant,
        NotificationContent(
            event_type="user.logged_in",
            title="User Logged In",
            message=f"{user_name} ({user_role}) logged in.",
            target_path=f"/profiles/{user_id}",
            entity_id=user_id,
        ),
        exclude_user_id=user_id,
        token=token,
    )
