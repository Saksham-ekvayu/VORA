import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from vora_shared import messages as msg
from vora_shared.config import Settings, get_settings
from vora_shared.database import session_scope
from vora_shared.models.organization import Organization
from vora_shared.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


def project_secret(settings: Settings, tenant_id: str | None) -> str:
    """Match Node JWTUtil.generateProjectSecret."""
    if not tenant_id:
        return settings.jwt_secret
    digest = hmac.new(
        settings.jwt_secret.encode("utf-8"),
        f"{tenant_id}:{settings.jwt_project_salt}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return digest


def _parse_expires(expires_in: str) -> timedelta:
    unit = expires_in[-1]
    value = int(expires_in[:-1])
    if unit == "d":
        return timedelta(days=value)
    if unit == "h":
        return timedelta(hours=value)
    if unit == "m":
        return timedelta(minutes=value)
    return timedelta(seconds=value)


def sign_token(
    payload: dict[str, Any],
    tenant_id: str | None,
    settings: Settings | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    settings = settings or get_settings()
    body = {**payload}
    body.setdefault("iat", datetime.now(UTC))
    delta = expires_delta if expires_delta is not None else _parse_expires(settings.jwt_expires_in)
    body["exp"] = datetime.now(UTC) + delta
    return jwt.encode(body, project_secret(settings, tenant_id), algorithm="HS256")


def verify_token(
    token: str,
    tenant_id: str | None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    return jwt.decode(
        token,
        project_secret(settings, tenant_id),
        algorithms=["HS256"],
    )


def get_tenant_id(
    x_tenant_id: str | None = Header(default=None, alias="x-tenant-id"),
) -> str | None:
    return x_tenant_id


def require_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),  # noqa: B008
    tenant_id: str | None = Depends(get_tenant_id),
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, Any]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
        )
    try:
        return verify_token(credentials.credentials, tenant_id, settings)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=msg.AUTH_MESSAGES["SESSION_EXPIRED"],
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=msg.AUTH_MESSAGES["SESSION_EXPIRED"],
        ) from exc


@dataclass
class AuthenticatedUser:
    """Result of `authenticate` — mirrors Node's `req.user` + `req.tenantId`."""

    user: User
    tenant_id: str | None


def _validate_token_with_tenant_fallback(
    token: str,
    header_tenant_id: str | None,
    settings: Settings,
) -> dict[str, Any]:
    """
    Verify JWT token by trying with different tenant secrets.
    First tries with the header tenant ID, then falls back to the default secret.
    Returns the verified payload.
    """
    # Try with header tenant ID first
    if header_tenant_id:
        try:
            return verify_token(token, header_tenant_id, settings)
        except jwt.ExpiredSignatureError as exc:
            # If it's correctly signed but expired, fail immediately
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, msg.AUTH_MESSAGES["SESSION_EXPIRED"]) from exc
        except jwt.PyJWTError:
            # Continue to try with default secret
            pass

    # Try with default tenant secret (no tenant)
    try:
        return verify_token(token, None, settings)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, msg.AUTH_MESSAGES["SESSION_EXPIRED"]) from exc
    except jwt.PyJWTError as exc:
        # If both attempts fail, raise the error
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, msg.AUTH_MESSAGES["SESSION_EXPIRED"]) from exc


def _validate_tenant_match(header_tenant_id: str | None, payload_tenant_id: str | None):
    """Validate that header tenant ID matches payload tenant ID.

    Superadmin tokens have tenantId=None in the payload. When a superadmin
    performs a cross-tenant operation (e.g. notifying an org admin), the
    request may carry an X-TENANT-ID header for the *recipient's* tenant
    even though the token itself is tenant-agnostic.  Skip the check in that
    case so the notification delivery is not rejected with 401.
    """
    if header_tenant_id and payload_tenant_id is not None and payload_tenant_id != header_tenant_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, msg.AUTH_MESSAGES["SESSION_EXPIRED"])


async def _fetch_user(user_id: str | None) -> User | None:
    """Fetch user from database by ID."""
    if not user_id:
        return None

    async with session_scope() as session:
        result = await session.execute(select(User).where(User.id == str(user_id)))
        user = result.scalar_one_or_none()
        if user is not None:
            # Detach-friendly: keep attrs loaded after session closes
            session.expunge(user)
        return user


def _validate_user(user: User | None) -> User:
    """Validate user exists and is active."""
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, msg.AUTH_MESSAGES["SESSION_EXPIRED"])

    if not user.isActive:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            {
                "message": msg.AUTH_MESSAGES["ACCOUNT_DEACTIVATED"],
                "field": "account",
            },
        )
    return user


async def _validate_organization(tenant_id: str | None) -> Organization | None:
    """
    Validate that the organization/organization associated with tenant_id is active.
    Returns the organization if active, raises HTTPException if inactive or not found.
    """
    if not tenant_id:
        # No tenant = not a organization user, no organization validation needed
        return None

    async with session_scope() as session:
        organization = (
            await session.execute(select(Organization).where(Organization.tenantId == tenant_id))
        ).scalar_one_or_none()

        if not organization:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                msg.AUTH_MESSAGES["SESSION_EXPIRED"],
            )

        if not organization.isActive:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                {
                    "message": msg.AUTH_MESSAGES["ORGANIZATION_NOT_ACTIVE"],
                    "field": "organization",
                },
            )

        return organization


def _validate_token_version(payload: dict[str, Any], user: User):
    """Validate token version matches user's current token version."""
    token_version = payload.get("tokenVersion")
    if token_version is not None and user.tokenVersion != token_version:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, msg.AUTH_MESSAGES["SESSION_EXPIRED"])


async def authenticate(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),  # noqa: B008
    header_tenant_id: str | None = Depends(get_tenant_id),
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AuthenticatedUser:
    """JWT auth against shared Postgres `users` table."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, msg.AUTH_MESSAGES["SESSION_EXPIRED"])

    token = credentials.credentials

    # Step 1: Verify token signature with appropriate tenant secret
    # This tries header tenant first, then falls back to no tenant
    payload = _validate_token_with_tenant_fallback(token, header_tenant_id, settings)

    # Reject purpose-bound tokens (e.g. mfa_challenge) from accessing protected APIs
    if payload.get("purpose") not in (None, "access"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, msg.AUTH_MESSAGES["SESSION_EXPIRED"])

    # Step 2: Validate tenant match
    _validate_tenant_match(header_tenant_id, payload.get("tenantId"))

    # Step 3: Fetch and validate user
    user = await _fetch_user(payload.get("sub"))
    user = _validate_user(user)

    # Step 4: Validate token version
    _validate_token_version(payload, user)

    # Step 5: Validate organization/organization is active (if user belongs to a tenant)
    tenant_id_from_payload = payload.get("tenantId") or None
    if tenant_id_from_payload:
        await _validate_organization(tenant_id_from_payload)

    return AuthenticatedUser(user=user, tenant_id=tenant_id_from_payload)


async def authenticate_system_or_user(
    x_api_key: str | None = Header(default=None, alias="x-api-key"),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),  # noqa: B008
    header_tenant_id: str | None = Depends(get_tenant_id),
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AuthenticatedUser | None:
    """JWT auth or system API key auth."""
    if x_api_key and x_api_key == settings.x_api_key and x_api_key != "":
        return None

    return await authenticate(credentials, header_tenant_id, settings)
