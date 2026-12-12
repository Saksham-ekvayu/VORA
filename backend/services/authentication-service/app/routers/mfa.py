"""TOTP Two-Factor Authentication (MFA) routes with row-level locking and IP rate limiting."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.config import get_settings
from vora_shared.data_format import utcnow
from vora_shared.database import session_scope
from vora_shared.models.user import User
from vora_shared.responses import error, success
from vora_shared.security import verify_password

from app.helpers.auth_helper import (
    issue_session_token,
    notify_login_event,
    public_user_payload,
    validate_login_user_and_org,
)
from app.helpers.mfa_helper import (
    TOTP_DIGITS,
    TOTP_PERIOD_SECONDS,
    build_provisioning_uri,
    build_qr_data_url,
    check_and_increment_ip_rate_limit,
    decode_challenge_token,
    decrypt_totp_secret,
    encrypt_totp_secret,
    format_manual_key,
    generate_recovery_codes,
    generate_totp_secret,
    is_mfa_locked,
    is_pending_setup_expired,
    lock_user,
    mfa_status_payload,
    pending_setup_expiry,
    rate_limited_response,
    record_mfa_failure,
    reset_mfa_failures,
    resolve_client_ip,
    verify_totp_code,
    verify_user_second_factor,
)
from app.schemas.mfa import (
    MfaDisableRequest,
    MfaLoginVerifyRequest,
    MfaRegenerateRecoveryRequest,
    MfaVerifySetupRequest,
)

router = APIRouter(prefix="/mfa", tags=["mfa"])
logger = logging.getLogger(__name__)


@router.get("/status")
async def get_mfa_status(ctx: Annotated[AuthenticatedUser, Depends(authenticate)]):
    """Return current user's MFA enrollment status without exposing secrets."""
    async with session_scope() as session:
        user = await session.get(User, str(ctx.user.id))
        if not user:
            return error(msg.AUTH_MESSAGES["SESSION_EXPIRED"], 401)
        payload = mfa_status_payload(user)
    return success(payload, msg.AUTH_MESSAGES["MFA_STATUS_RETRIEVED"])


@router.post("/setup")
async def setup_mfa(ctx: Annotated[AuthenticatedUser, Depends(authenticate)]):
    """Generate an encrypted pending TOTP secret with expiration for authenticator enrollment."""
    settings = get_settings()
    async with session_scope() as session:
        user = await lock_user(session, str(ctx.user.id))
        if not user:
            return error(msg.AUTH_MESSAGES["SESSION_EXPIRED"], 401)
        if user.mfaEnabled:
            return error(msg.AUTH_MESSAGES["MFA_ALREADY_ENABLED"], 400)

        secret = generate_totp_secret()
        user.mfaPendingSecretEncrypted = encrypt_totp_secret(secret)
        user.mfaPendingSecretExpiresAt = pending_setup_expiry()
        user.updatedAt = utcnow()
        email = user.email
        user_id = str(user.id)

    otpauth_uri = build_provisioning_uri(secret, email)
    logger.info("[MFA-SETUP] Initiated TOTP setup | user_id=%s", user_id)
    return success(
        {
            "manualKey": format_manual_key(secret),
            "otpauthUri": otpauth_uri,
            "qrCodeDataUrl": build_qr_data_url(otpauth_uri),
            "issuer": settings.mfa_issuer_name,
            "digits": TOTP_DIGITS,
            "period": TOTP_PERIOD_SECONDS,
            "expiresInMinutes": settings.mfa_setup_expire_minutes,
        },
        msg.AUTH_MESSAGES["MFA_SETUP_INITIATED"],
    )


@router.post("/verify-setup")
async def verify_mfa_setup(
    body: MfaVerifySetupRequest,
    request: Request,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    """Verify initial TOTP code against unexpired pending secret and atomically activate MFA."""
    client_ip = resolve_client_ip(request)
    async with session_scope() as session:
        retry_after = await check_and_increment_ip_rate_limit(session, "verify-setup", client_ip)
        if retry_after is not None:
            return rate_limited_response(retry_after)

        user = await lock_user(session, str(ctx.user.id))
        if not user:
            return error(msg.AUTH_MESSAGES["SESSION_EXPIRED"], 401)
        setup_error = _pending_setup_error(user)
        if setup_error:
            return setup_error

        pending_secret = decrypt_totp_secret(user.mfaPendingSecretEncrypted)
        if not pending_secret:
            return error(msg.AUTH_MESSAGES["MFA_SETUP_REQUIRED"], 400)

        matched_step = verify_totp_code(pending_secret, body.code)
        if matched_step is None:
            return error(msg.AUTH_MESSAGES["MFA_CODE_INVALID"], 400, field="code")

        plaintext_codes, hashed_entries = generate_recovery_codes()
        now = utcnow()
        user.mfaEnabled = True
        user.mfaSecretEncrypted = user.mfaPendingSecretEncrypted
        user.mfaPendingSecretEncrypted = None
        user.mfaPendingSecretExpiresAt = None
        user.mfaEnrolledAt = now
        user.mfaRecoveryCodes = hashed_entries
        user.mfaLastUsedStep = matched_step
        reset_mfa_failures(user)
        logger.info("[MFA-ENABLED] Two-factor authentication enabled | user_id=%s", user.id)

    return success(
        {"enabled": True, "method": "totp", "enrolledAt": now, "recoveryCodes": plaintext_codes},
        msg.AUTH_MESSAGES["MFA_ENABLED_SUCCESS"],
    )


def _pending_setup_error(user: User):
    if user.mfaEnabled:
        return error(msg.AUTH_MESSAGES["MFA_ALREADY_ENABLED"], 400)
    if not user.mfaPendingSecretEncrypted:
        return error(msg.AUTH_MESSAGES["MFA_SETUP_REQUIRED"], 400)
    if is_pending_setup_expired(user):
        user.mfaPendingSecretEncrypted = None
        user.mfaPendingSecretExpiresAt = None
        user.updatedAt = utcnow()
        return error(msg.AUTH_MESSAGES["MFA_SETUP_EXPIRED"], 400)
    return None


def _mfa_disable_error(user: User, body: MfaDisableRequest):
    if not user.mfaEnabled:
        return error(msg.AUTH_MESSAGES["MFA_NOT_ENABLED"], 400)
    if not verify_password(body.password, user.password):
        return error(msg.AUTH_MESSAGES["PASSWORD_MISMATCH"], 400, field="password")
    if is_mfa_locked(user):
        return error(msg.AUTH_MESSAGES["MFA_TOO_MANY_ATTEMPTS"], 429)
    return None


@router.post("/disable")
async def disable_mfa(
    body: MfaDisableRequest,
    request: Request,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    """Disable MFA after verifying current password and a TOTP or single-use recovery code."""
    client_ip = resolve_client_ip(request)
    async with session_scope() as session:
        retry_after = await check_and_increment_ip_rate_limit(session, "disable", client_ip)
        if retry_after is not None:
            return rate_limited_response(retry_after)

        user = await lock_user(session, str(ctx.user.id))
        if not user:
            return error(msg.AUTH_MESSAGES["SESSION_EXPIRED"], 401)
        disable_error = _mfa_disable_error(user, body)
        if disable_error:
            return disable_error

        verified, err_msg = verify_user_second_factor(user, body.code, body.recoveryCode)
        if not verified:
            record_mfa_failure(user)
            return error(err_msg, 400, field="code" if body.code else "recoveryCode")

        user.mfaEnabled = False
        user.mfaSecretEncrypted = None
        user.mfaPendingSecretEncrypted = None
        user.mfaPendingSecretExpiresAt = None
        user.mfaEnrolledAt = None
        user.mfaRecoveryCodes = None
        user.mfaLastUsedStep = None
        user.mfaChallengeNonce = None
        reset_mfa_failures(user)
        logger.info("[MFA-DISABLED] Two-factor authentication disabled | user_id=%s", user.id)

    return success({"enabled": False}, msg.AUTH_MESSAGES["MFA_DISABLED_SUCCESS"])


@router.post("/recovery-codes/regenerate")
async def regenerate_recovery_codes(
    body: MfaRegenerateRecoveryRequest,
    request: Request,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    """Atomically replace all recovery codes after verifying an active TOTP code."""
    client_ip = resolve_client_ip(request)
    async with session_scope() as session:
        retry_after = await check_and_increment_ip_rate_limit(session, "regenerate", client_ip)
        if retry_after is not None:
            return rate_limited_response(retry_after)

        user = await lock_user(session, str(ctx.user.id))
        if not user:
            return error(msg.AUTH_MESSAGES["SESSION_EXPIRED"], 401)
        if not user.mfaEnabled:
            return error(msg.AUTH_MESSAGES["MFA_NOT_ENABLED"], 400)
        if is_mfa_locked(user):
            return error(msg.AUTH_MESSAGES["MFA_TOO_MANY_ATTEMPTS"], 429)

        verified, err_msg = verify_user_second_factor(user, body.code, None)
        if not verified:
            record_mfa_failure(user)
            return error(err_msg, 400, field="code")

        plaintext_codes, hashed_entries = generate_recovery_codes()
        user.mfaRecoveryCodes = hashed_entries
        reset_mfa_failures(user)
        logger.info("[MFA-RECOVERY-REGENERATED] Recovery codes regenerated | user_id=%s", user.id)

    return success({"recoveryCodes": plaintext_codes}, msg.AUTH_MESSAGES["MFA_RECOVERY_REGENERATED"])


@router.post("/login-verify")
async def verify_login_mfa(
    body: MfaLoginVerifyRequest,
    background_tasks: BackgroundTasks,
    request: Request,
):
    """Complete password login atomically using row-level locking and post-commit JWT issuance."""
    payload = decode_challenge_token(body.challengeToken)
    if not payload:
        return error(msg.AUTH_MESSAGES["MFA_CHALLENGE_INVALID"], 401)

    client_ip = resolve_client_ip(request)

    async with session_scope() as session:
        retry_after = await check_and_increment_ip_rate_limit(session, "login-verify", client_ip)
        if retry_after is not None:
            return rate_limited_response(retry_after)

        verification_error, login_data = await _verify_login_challenge(session, payload, body)
        if verification_error:
            return verification_error

    logger.info("[MFA-LOGIN] Successful 2FA login | user_id=%s", login_data["user_id"])
    if login_data["tenant"]:
        async with session_scope() as notify_session:
            await notify_login_event(
                notify_session,
                background_tasks,
                request,
                tenant=login_data["tenant"],
                user_id=login_data["user_id"],
                user_name=login_data["user_name"],
                user_role=login_data["user_role"],
                token=login_data["token"],
            )

    return success(
        {
            "token": login_data["token"],
            "tenantId": login_data["tenant"],
            "user": login_data["public_user"],
        },
        msg.AUTH_MESSAGES["LOGIN_SUCCESS"],
    )


async def _verify_login_challenge(session, payload: dict, body: MfaLoginVerifyRequest):
    user = await lock_user(session, str(payload["sub"]))
    access_error = await validate_login_user_and_org(
        session,
        user,
        missing_user_status=401,
        missing_user_message=msg.AUTH_MESSAGES["MFA_CHALLENGE_INVALID"],
        missing_user_field=None,
    )
    if access_error:
        return access_error, None

    assert user is not None
    if not user.mfaEnabled or not user.mfaChallengeNonce or user.mfaChallengeNonce != str(payload["jti"]):
        return error(msg.AUTH_MESSAGES["MFA_CHALLENGE_INVALID"], 401), None
    if is_mfa_locked(user):
        return error(msg.AUTH_MESSAGES["MFA_TOO_MANY_ATTEMPTS"], 429), None

    verified, error_message = verify_user_second_factor(user, body.code, body.recoveryCode)
    if not verified:
        record_mfa_failure(user)
        return error(error_message, 400, field="code" if body.code else "recoveryCode"), None

    user.mfaChallengeNonce = None
    reset_mfa_failures(user)
    user.tokenVersion += 1
    user.updatedAt = utcnow()
    return None, {
        "tenant": str(user.tenantId) if user.tenantId else None,
        "user_id": str(user.id),
        "user_name": user.name,
        "user_role": user.role,
        "public_user": public_user_payload(user),
        "token": issue_session_token(user),
    }
