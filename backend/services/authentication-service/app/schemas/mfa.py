"""Pydantic request schemas for TOTP MFA endpoints."""

from __future__ import annotations

from pydantic import BaseModel, field_validator


def _clean_code(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class MfaVerifySetupRequest(BaseModel):
    code: str

    @field_validator("code")
    @classmethod
    def _validate_code(cls, value: str) -> str:
        digits = value.strip()
        if not digits.isdigit() or len(digits) != 6:
            raise ValueError("Verification code must be a 6-digit number.")
        return digits


class MfaDisableRequest(BaseModel):
    password: str
    code: str | None = None
    recoveryCode: str | None = None

    @field_validator("password")
    @classmethod
    def _validate_password(cls, value: str) -> str:
        if not value:
            raise ValueError("Password is required.")
        return value

    @field_validator("code", "recoveryCode")
    @classmethod
    def _clean_optional(cls, value: str | None) -> str | None:
        return _clean_code(value)


class MfaRegenerateRecoveryRequest(BaseModel):
    code: str

    @field_validator("code")
    @classmethod
    def _validate_code(cls, value: str) -> str:
        digits = value.strip()
        if not digits.isdigit() or len(digits) != 6:
            raise ValueError("Verification code must be a 6-digit number.")
        return digits


class MfaLoginVerifyRequest(BaseModel):
    challengeToken: str
    code: str | None = None
    recoveryCode: str | None = None

    @field_validator("challengeToken")
    @classmethod
    def _validate_token(cls, value: str) -> str:
        token = value.strip()
        if not token:
            raise ValueError("Challenge token is required.")
        return token

    @field_validator("code", "recoveryCode")
    @classmethod
    def _clean_optional(cls, value: str | None) -> str | None:
        return _clean_code(value)
