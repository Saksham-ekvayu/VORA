"""Authentication routes: registration, OTP verification, login, password reset, and logout."""

from __future__ import annotations

import logging
from datetime import timedelta
from pathlib import Path
from typing import Annotated

import vora_shared
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from vora_shared import messages as msg
from vora_shared.auth import AuthenticatedUser, authenticate
from vora_shared.data_format import utcnow
from vora_shared.database import session_scope
from vora_shared.email import generate_otp, load_template, send_email
from vora_shared.models.user import User, UserCreatedBy, UserOtp
from vora_shared.responses import error, success
from vora_shared.roles import ROLE_SUPERADMIN, SUPERADMIN_UNIQUE_INDEX_NAME
from vora_shared.security import hash_password, verify_password

from app.helpers.auth_helper import (
    OTP_EXPIRY_MINUTES,
    RESEND_OTP_EXPIRY_MINUTES,
    invalidate_user_tokens,
    issue_mfa_challenge_response,
    issue_session_token,
    notify_login_event,
    otp_dict,
    public_user_payload,
    validate_login_user_and_org,
    validate_registration_conflict,
    validate_user_otp,
)
from app.schemas.auth import (
    ChangePasswordRequest,
    EmailOnlyRequest,
    LoginRequest,
    OtpVerifyRequest,
    RegisterRequest,
    ResetPasswordRequest,
)

router = APIRouter(tags=["auth"])
logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(vora_shared.__file__).resolve().parent / "templates"


@router.post("/register/superadmin", status_code=201)
async def register_superadmin(body: RegisterRequest):
    logger.info("[REGISTER] New superadmin registration attempt for email: %s", body.email)
    try:
        async with session_scope() as session:
            conflict_error = await validate_registration_conflict(session, body.email, body.phone)
            if conflict_error:
                return conflict_error

            otp = generate_otp()
            otp_expiry = utcnow() + timedelta(minutes=OTP_EXPIRY_MINUTES)
            new_user = User(
                tenantId=None,
                name=body.name,
                email=body.email,
                password=hash_password(body.password),
                phone=body.phone,
                role=ROLE_SUPERADMIN,
                createdBy=UserCreatedBy(type="self", userId=None).model_dump(mode="json"),
                otp=otp_dict(UserOtp(code=otp, expiresAt=otp_expiry)),
            )
            session.add(new_user)
            await session.flush()
            user_name = new_user.name
            user_id = new_user.id
    except IntegrityError as exc:
        error_msg = str(exc)
        if SUPERADMIN_UNIQUE_INDEX_NAME in error_msg or "uq_users_single_superadmin" in error_msg:
            return error(msg.AUTH_MESSAGES["SUPERADMIN_ALREADY_EXISTS"], 409)
        raise

    email_sent = await send_email(
        body.email,
        msg.EMAIL_MESSAGES["EMAIL_SUBJECT_REGISTRATION"],
        load_template(TEMPLATES_DIR, "registration-otp", {"otp": otp, "userName": user_name}),
    )
    if not email_sent:
        logger.error("[REGISTER] Failed to send OTP email for: %s", body.email)
        async with session_scope() as session:
            doomed = await session.get(User, user_id)
            if doomed:
                await session.delete(doomed)
        return error(msg.EMAIL_MESSAGES["EMAIL_SEND_FAILED"], 500)

    logger.info("[REGISTER] Superadmin registration successful for: %s", body.email)
    return success({"email": body.email}, msg.AUTH_MESSAGES["REGISTRATION_SUCCESS"], 201)


@router.post("/verify-otp")
async def verify_otp(body: OtpVerifyRequest):
    logger.info("[VERIFY-OTP] OTP verification attempt for: %s", body.email)
    async with session_scope() as session:
        user = (await session.execute(select(User).where(User.email == body.email))).scalar_one_or_none()
        if not user:
            return error(msg.AUTH_MESSAGES["USER_NOT_FOUND_EMAIL"], 400, field="email")

        otp_error = validate_user_otp(user, body.email, body.otp, log_prefix="[VERIFY-OTP]")
        if otp_error:
            return otp_error

        user.isEmailVerified = True
        user.isActive = True
        user.otp = None
        user.updatedAt = utcnow()
        email = user.email

    logger.info("[VERIFY-OTP] Email verified successfully for: %s", email)
    return success({"email": email}, msg.AUTH_MESSAGES["EMAIL_VERIFIED_SUCCESS"])


@router.post("/resend-otp")
async def resend_otp(body: EmailOnlyRequest):
    logger.info("[RESEND-OTP] OTP resend request for: %s", body.email)
    otp = generate_otp()
    otp_expiry = utcnow() + timedelta(minutes=RESEND_OTP_EXPIRY_MINUTES)
    async with session_scope() as session:
        user = (await session.execute(select(User).where(User.email == body.email))).scalar_one_or_none()
        if not user:
            return error(msg.AUTH_MESSAGES["USER_NOT_FOUND_EMAIL"], 400, field="email")
        user.otp = otp_dict(UserOtp(code=otp, expiresAt=otp_expiry))
        user.updatedAt = utcnow()
        user_name = user.name
        user_id = user.id

    email_sent = await send_email(
        body.email,
        msg.EMAIL_MESSAGES["EMAIL_SUBJECT_RESEND_OTP"],
        load_template(TEMPLATES_DIR, "resend-otp", {"otp": otp, "userName": user_name}),
    )
    if not email_sent:
        logger.error("[RESEND-OTP] Failed to send OTP for: %s | user_id: %s", body.email, user_id)
        return error(msg.EMAIL_MESSAGES["EMAIL_SEND_FAILED"], 500)

    logger.info("[RESEND-OTP] OTP resent successfully to: %s | user_id: %s", body.email, user_id)
    return success(None, msg.AUTH_MESSAGES["OTP_SENT_SUCCESS"])


@router.post("/login")
async def login(body: LoginRequest, background_tasks: BackgroundTasks, request: Request):
    logger.info("[LOGIN] Login attempt for email: %s", body.email)
    async with session_scope() as session:
        user = (await session.execute(select(User).where(User.email == body.email))).scalar_one_or_none()
        access_error = await validate_login_user_and_org(session, user)
        if access_error:
            return access_error
        assert user is not None

        if not verify_password(body.password, user.password):
            logger.warning("[LOGIN] Invalid password for: %s", body.email)
            return error(msg.AUTH_MESSAGES["INVALID_CREDENTIALS"], 400, field="password")

        if user.mfaEnabled:
            return await issue_mfa_challenge_response(session, user)

        user.tokenVersion += 1
        user.updatedAt = utcnow()
        await session.flush()

        token = issue_session_token(user)
        public = public_user_payload(user)
        tenant = str(user.tenantId) if user.tenantId else None
        user_id_str = str(user.id)

        if tenant:
            await notify_login_event(
                session,
                background_tasks,
                request,
                tenant=tenant,
                user_id=user_id_str,
                user_name=user.name,
                user_role=user.role,
                token=token,
            )

    logger.info("[LOGIN] Successful login for: %s | user_id: %s", body.email, user_id_str)
    return success({"token": token, "tenantId": tenant, "user": public}, msg.AUTH_MESSAGES["LOGIN_SUCCESS"])


@router.post("/forgot-password")
async def forgot_password(body: EmailOnlyRequest):
    logger.info("[FORGOT-PASSWORD] Password reset attempt for: %s", body.email)
    otp = generate_otp()
    otp_expiry = utcnow() + timedelta(minutes=OTP_EXPIRY_MINUTES)
    async with session_scope() as session:
        user = (
            await session.execute(select(User).where(User.email == body.email, User.isActive.is_(True)))
        ).scalar_one_or_none()
        if not user:
            return error(msg.AUTH_MESSAGES["USER_NOT_FOUND_EMAIL"], 400, field="email")
        user.otp = otp_dict(UserOtp(code=otp, expiresAt=otp_expiry, purpose="password_reset"))
        user.updatedAt = utcnow()
        user_name = user.name
        user_id = user.id

    email_sent = await send_email(
        body.email,
        msg.EMAIL_MESSAGES["EMAIL_SUBJECT_PASSWORD_RESET"],
        load_template(TEMPLATES_DIR, "forgot-password-otp", {"otp": otp, "userName": user_name}),
    )
    if not email_sent:
        logger.error(
            "[FORGOT-PASSWORD] Failed to send reset OTP email for: %s | user_id: %s", body.email, user_id
        )
        return error(msg.EMAIL_MESSAGES["EMAIL_SEND_FAILED"], 500)

    logger.info("[FORGOT-PASSWORD] Reset OTP sent successfully to: %s | user_id: %s", body.email, user_id)
    return success(None, msg.AUTH_MESSAGES["PASSWORD_RESET_OTP_SENT"])


@router.post("/reset-password")
async def reset_password(body: ResetPasswordRequest):
    logger.info("[RESET-PASSWORD] Password reset attempt for: %s", body.email)
    async with session_scope() as session:
        user = (
            await session.execute(select(User).where(User.email == body.email, User.isActive.is_(True)))
        ).scalar_one_or_none()
        if not user:
            return error(msg.AUTH_MESSAGES["USER_NOT_FOUND_EMAIL"], 400, field="email")

        otp_error = validate_user_otp(
            user,
            body.email,
            body.otp,
            expected_purpose="password_reset",
            log_prefix="[RESET-PASSWORD]",
        )
        if otp_error:
            return otp_error

        if verify_password(body.password, user.password):
            return error(msg.AUTH_MESSAGES["PASSWORD_SAME_AS_OLD"], 400, field="password")

        user.password = hash_password(body.password)
        user.needsPasswordChange = False
        user.otp = None
        if user.mfaEnabled:
            return await issue_mfa_challenge_response(session, user)

        user.tokenVersion += 1
        user.updatedAt = utcnow()
        user_id = user.id

    logger.info("[RESET-PASSWORD] Password reset successfully for: %s | user_id: %s", body.email, user_id)
    return success(None, msg.AUTH_MESSAGES["PASSWORD_RESET_SUCCESS"])


@router.post("/verify-email")
async def send_verification_otp(body: EmailOnlyRequest):
    logger.info("[VERIFY-EMAIL] Email verification OTP request for: %s", body.email)
    otp = generate_otp()
    otp_expiry = utcnow() + timedelta(minutes=OTP_EXPIRY_MINUTES)
    async with session_scope() as session:
        user = (await session.execute(select(User).where(User.email == body.email))).scalar_one_or_none()
        if not user:
            return error(msg.AUTH_MESSAGES["USER_NOT_FOUND_EMAIL"], 400, field="email")
        if not user.isActive:
            return error(msg.AUTH_MESSAGES["ACCOUNT_DEACTIVATED"], 403, field="account")
        if user.isEmailVerified:
            return error(msg.AUTH_MESSAGES["EMAIL_ALREADY_VERIFIED"], 400, field="email")

        user.otp = otp_dict(UserOtp(code=otp, expiresAt=otp_expiry, purpose="email_verification"))
        user.updatedAt = utcnow()
        user_name = user.name
        user_id = user.id

    email_sent = await send_email(
        body.email,
        msg.EMAIL_MESSAGES["EMAIL_SUBJECT_EMAIL_VERIFICATION"],
        load_template(TEMPLATES_DIR, "email-verification-otp", {"otp": otp, "userName": user_name}),
    )
    if not email_sent:
        logger.error(
            "[VERIFY-EMAIL] Failed to send verification OTP for: %s | user_id: %s", body.email, user_id
        )
        return error(msg.EMAIL_MESSAGES["EMAIL_SEND_FAILED"], 500)

    logger.info("[VERIFY-EMAIL] Verification OTP sent successfully to: %s | user_id: %s", body.email, user_id)
    return success(None, msg.AUTH_MESSAGES["VERIFICATION_OTP_SENT"])


@router.post("/logout")
async def logout(ctx: Annotated[AuthenticatedUser, Depends(authenticate)]):
    logger.info("[LOGOUT] Logout request for user_id: %s", ctx.user.id)
    await invalidate_user_tokens(ctx.user.id)
    logger.info("[LOGOUT] User logged out successfully | user_id: %s", ctx.user.id)
    return success(None, msg.AUTH_MESSAGES["LOGOUT_SUCCESS"])


@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    ctx: Annotated[AuthenticatedUser, Depends(authenticate)],
):
    logger.info("[CHANGE-PASSWORD] Password change attempt for user_id: %s", ctx.user.id)
    async with session_scope() as session:
        user = await session.get(User, ctx.user.id)
        if not user:
            return error(msg.AUTH_MESSAGES["USER_NOT_FOUND_EMAIL"], 400)
        if not verify_password(body.currentPassword, user.password):
            return error(msg.AUTH_MESSAGES["PASSWORD_MISMATCH"], 400, field="currentPassword")
        if verify_password(body.newPassword, user.password):
            return error(msg.AUTH_MESSAGES["PASSWORD_SAME_AS_OLD"], 400, field="newPassword")

        user.password = hash_password(body.newPassword)
        user.needsPasswordChange = False
        user.updatedAt = utcnow()
        user_id = ctx.user.id

    logger.info("[CHANGE-PASSWORD] Password changed successfully for user_id: %s", user_id)
    return success(None, msg.AUTH_MESSAGES["PASSWORD_CHANGED_SUCCESS"])
