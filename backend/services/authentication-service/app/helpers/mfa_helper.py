"""TOTP encryption, verification, recovery-code, lockout, and IP rate-limit helpers."""

from __future__ import annotations

import base64
import copy
import hashlib
import hmac
import io
import ipaddress
import secrets
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pyotp
import qrcode
import qrcode.image.svg
from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared import messages as msg
from vora_shared.auth import verify_token
from vora_shared.config import Settings, get_settings
from vora_shared.models.user import MfaRateLimit, User

TOTP_PERIOD_SECONDS = 30
TOTP_DIGITS = 6
RECOVERY_CODE_COUNT = 8
RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MAX_MFA_ATTEMPTS = 5
MFA_LOCKOUT_MINUTES = 5
MFA_CHALLENGE_EXPIRE_MINUTES = 5
MAX_FORWARDED_HOPS = 20
MAX_FORWARDED_HEADER_LENGTH = 2048
MIN_RECOVERY_PEPPER_LENGTH = 16
_PRODUCTION_ENVS = {"production", "prod"}


def is_production_env(settings: Settings | None = None) -> bool:
    """Return True when APP_ENV indicates a production deployment."""
    cfg = settings or get_settings()
    return (cfg.app_env or "development").strip().lower() in _PRODUCTION_ENVS


def _fernet_key_from_secret(secret_material: str) -> bytes:
    raw = secret_material.strip().encode("utf-8")
    return base64.urlsafe_b64encode(hashlib.sha256(raw).digest())


def _primary_fernet_key(settings: Settings) -> bytes:
    if settings.mfa_encryption_key and settings.mfa_encryption_key.strip():
        return _fernet_key_from_secret(settings.mfa_encryption_key)
    if is_production_env(settings):
        raise RuntimeError("MFA_ENCRYPTION_KEY must be configured in production environments.")
    seed = f"vora-mfa-totp-secret-v1:{settings.jwt_secret}:{settings.jwt_project_salt}"
    return _fernet_key_from_secret(seed)


def _recovery_pepper_bytes(settings: Settings | None = None) -> bytes:
    cfg = settings or get_settings()
    pepper = (cfg.mfa_recovery_pepper or "").strip()
    if pepper:
        if is_production_env(cfg) and len(pepper) < MIN_RECOVERY_PEPPER_LENGTH:
            raise RuntimeError(
                f"MFA_RECOVERY_PEPPER must be at least {MIN_RECOVERY_PEPPER_LENGTH} characters in production."
            )
        return hashlib.sha256(f"vora-mfa-recovery-v2:{pepper}".encode()).digest()
    if is_production_env(cfg):
        raise RuntimeError("MFA_RECOVERY_PEPPER must be configured in production environments.")
    dev_seed = f"vora-mfa-recovery-dev-v2:{cfg.jwt_secret}:{cfg.jwt_project_salt}"
    return hashlib.sha256(dev_seed.encode()).digest()


def _legacy_recovery_hmac_keys(settings: Settings | None = None) -> list[bytes]:
    """Build candidate legacy v1 HMAC keys (derived from Fernet keys) for backward compatibility."""
    cfg = settings or get_settings()
    keys: list[bytes] = []
    if cfg.mfa_encryption_key and cfg.mfa_encryption_key.strip():
        keys.append(hashlib.sha256(_fernet_key_from_secret(cfg.mfa_encryption_key) + b":recovery").digest())
    if cfg.mfa_previous_encryption_keys:
        for raw_key in cfg.mfa_previous_encryption_keys.split(","):
            trimmed = raw_key.strip()
            if trimmed:
                keys.append(hashlib.sha256(_fernet_key_from_secret(trimmed) + b":recovery").digest())
    if not is_production_env(cfg):
        dev_seed = f"vora-mfa-totp-secret-v1:{cfg.jwt_secret}:{cfg.jwt_project_salt}"
        keys.append(hashlib.sha256(_fernet_key_from_secret(dev_seed) + b":recovery").digest())
    return keys


def _get_multi_fernet() -> MultiFernet:
    settings = get_settings()
    fernets = [Fernet(_primary_fernet_key(settings))]
    if settings.mfa_previous_encryption_keys:
        for raw_key in settings.mfa_previous_encryption_keys.split(","):
            trimmed = raw_key.strip()
            if trimmed:
                fernets.append(Fernet(_fernet_key_from_secret(trimmed)))
    return MultiFernet(fernets)


def validate_mfa_configuration(settings: Settings | None = None) -> None:
    """Fail fast on startup if production MFA encryption or recovery pepper config is invalid."""
    cfg = settings or get_settings()
    if is_production_env(cfg) and not (cfg.mfa_encryption_key and cfg.mfa_encryption_key.strip()):
        raise RuntimeError("MFA_ENCRYPTION_KEY must be configured in production environments.")
    _ = Fernet(_primary_fernet_key(cfg))
    _ = _recovery_pepper_bytes(cfg)


def encrypt_totp_secret(secret: str) -> str:
    """Encrypt a base32 TOTP secret using Fernet authenticated encryption."""
    return _get_multi_fernet().encrypt(secret.encode("utf-8")).decode("utf-8")


def decrypt_totp_secret(encrypted: str | None) -> str | None:
    """Decrypt a stored TOTP secret across active/previous keys; returns None if invalid."""
    if not encrypted:
        return None
    try:
        return _get_multi_fernet().decrypt(encrypted.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None


def pending_setup_expiry() -> datetime:
    """Return UTC expiration timestamp for pending MFA enrollment secrets."""
    minutes = max(1, int(get_settings().mfa_setup_expire_minutes))
    return datetime.now(UTC) + timedelta(minutes=minutes)


def is_pending_setup_expired(user: User) -> bool:
    """Return True if user's pending MFA setup secret is missing an expiry or has expired."""
    expires_at = user.mfaPendingSecretExpiresAt
    if not expires_at:
        return True
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at <= datetime.now(UTC)


def generate_totp_secret() -> str:
    """Generate a random RFC 6238 base32 secret."""
    return pyotp.random_base32()


def format_manual_key(secret: str) -> str:
    """Group base32 secret into 4-character blocks for manual entry."""
    return " ".join(secret[i : i + 4] for i in range(0, len(secret), 4))


def build_provisioning_uri(secret: str, email: str) -> str:
    """Build an otpauth:// provisioning URI compatible with Google/Microsoft Authenticator."""
    settings = get_settings()
    totp = pyotp.TOTP(secret, digits=TOTP_DIGITS, interval=TOTP_PERIOD_SECONDS)
    return totp.provisioning_uri(name=email, issuer_name=settings.mfa_issuer_name)


def build_qr_data_url(otpauth_uri: str) -> str:
    """Render an otpauth:// URI into a data:image/svg+xml;base64,... URL."""
    img = qrcode.make(otpauth_uri, image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def verify_totp_code(
    secret: str,
    code: str | None,
    last_used_step: int | None = None,
) -> int | None:
    """Verify a 6-digit TOTP code with +/-1 step tolerance and replay protection."""
    if not code:
        return None
    digits = code.strip()
    if len(digits) != TOTP_DIGITS or not digits.isdigit():
        return None

    totp = pyotp.TOTP(secret, digits=TOTP_DIGITS, interval=TOTP_PERIOD_SECONDS)
    current_step = int(time.time()) // TOTP_PERIOD_SECONDS
    for offset in (-1, 0, 1):
        candidate_step = current_step + offset
        expected = totp.at(candidate_step * TOTP_PERIOD_SECONDS)
        if hmac.compare_digest(expected, digits):
            if last_used_step is not None and candidate_step <= last_used_step:
                return None
            return candidate_step
    return None


def _hash_recovery_code(normalized_code: str, settings: Settings | None = None) -> str:
    key = _recovery_pepper_bytes(settings)
    return hmac.new(key, normalized_code.encode("utf-8"), hashlib.sha256).hexdigest()


def _normalize_recovery_code(raw_code: str) -> str:
    return raw_code.strip().upper().replace("-", "").replace(" ", "")


def generate_recovery_codes(count: int = RECOVERY_CODE_COUNT) -> tuple[list[str], list[dict[str, Any]]]:
    """Generate human-readable recovery codes and their v2 pepper-hashed storage entries."""
    plaintext_codes: list[str] = []
    hashed_entries: list[dict[str, Any]] = []
    for _ in range(count):
        part_a = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4))
        part_b = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4))
        display = f"{part_a}-{part_b}"
        plaintext_codes.append(display)
        hashed_entries.append({"v": 2, "hash": _hash_recovery_code(f"{part_a}{part_b}"), "usedAt": None})
    return plaintext_codes, hashed_entries


def _match_legacy_entry(stored_hash: str, normalized_code: str, legacy_keys: list[bytes]) -> bool:
    for key in legacy_keys:
        candidate = hmac.new(key, normalized_code.encode("utf-8"), hashlib.sha256).hexdigest()
        if hmac.compare_digest(stored_hash, candidate):
            return True
    return False


def consume_recovery_code(
    stored_codes: list[dict[str, Any]] | None,
    raw_code: str | None,
) -> tuple[bool, list[dict[str, Any]] | None]:
    """Verify and mark a single-use recovery code as consumed, supporting v2 pepper and legacy v1 hashes."""
    if not stored_codes or not raw_code:
        return False, stored_codes
    normalized = _normalize_recovery_code(raw_code)
    if len(normalized) != 8:
        return False, stored_codes

    settings = get_settings()
    v2_candidate = _hash_recovery_code(normalized, settings)
    legacy_keys = _legacy_recovery_hmac_keys(settings)
    updated = copy.deepcopy(stored_codes)

    for entry in updated:
        if entry.get("usedAt"):
            continue
        stored_hash = str(entry.get("hash") or "")
        if not stored_hash:
            continue
        version = entry.get("v", 1)
        if version == 2 and hmac.compare_digest(stored_hash, v2_candidate):
            entry["usedAt"] = datetime.now(UTC).isoformat()
            return True, updated
        if version != 2 and _match_legacy_entry(stored_hash, normalized, legacy_keys):
            entry["v"] = 2
            entry["hash"] = v2_candidate
            entry["usedAt"] = datetime.now(UTC).isoformat()
            return True, updated

    return False, stored_codes


def mfa_status_payload(user: User) -> dict[str, Any]:
    """Return safe MFA status metadata without exposing secrets or code hashes."""
    codes = user.mfaRecoveryCodes or []
    remaining = sum(1 for item in codes if not item.get("usedAt"))
    return {
        "enabled": bool(user.mfaEnabled),
        "method": "totp" if user.mfaEnabled else None,
        "enrolledAt": user.mfaEnrolledAt,
        "remainingRecoveryCodes": remaining,
        "totalRecoveryCodes": len(codes),
    }


def is_mfa_locked(user: User) -> bool:
    """Return True if the user is currently locked out from repeated failed MFA attempts."""
    if not user.mfaLockedUntil:
        return False
    locked_until = user.mfaLockedUntil
    if locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=UTC)
    return locked_until > datetime.now(UTC)


def record_mfa_failure(user: User) -> None:
    """Increment failed MFA attempt counter and apply temporary lockout at threshold."""
    user.mfaFailedAttempts = (user.mfaFailedAttempts or 0) + 1
    if user.mfaFailedAttempts >= MAX_MFA_ATTEMPTS:
        user.mfaLockedUntil = datetime.now(UTC) + timedelta(minutes=MFA_LOCKOUT_MINUTES)
    user.updatedAt = datetime.now(UTC)


def reset_mfa_failures(user: User) -> None:
    """Clear failed MFA attempts and lockout state."""
    user.mfaFailedAttempts = 0
    user.mfaLockedUntil = None
    user.updatedAt = datetime.now(UTC)


def _parse_trusted_networks(trusted_proxies_csv: str) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for raw_entry in trusted_proxies_csv.split(","):
        candidate = raw_entry.strip()
        if not candidate:
            continue
        try:
            networks.append(ipaddress.ip_network(candidate, strict=False))
        except ValueError:
            continue
    return networks


def _is_ip_in_networks(
    ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address,
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network],
) -> bool:
    return any(ip_obj in net for net in networks)


def _parse_forwarded_for_hops(
    forwarded_for: str,
) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address] | None:
    """Parse and validate every IP hop in an X-Forwarded-For header."""
    if not forwarded_for or len(forwarded_for) > MAX_FORWARDED_HEADER_LENGTH:
        return None

    raw_hops = [part.strip() for part in forwarded_for.split(",")]
    if not raw_hops or len(raw_hops) > MAX_FORWARDED_HOPS:
        return None

    parsed_hops: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
    for hop in raw_hops:
        if not hop:
            return None
        try:
            parsed_hops.append(ipaddress.ip_address(hop))
        except ValueError:
            return None
    return parsed_hops


def resolve_client_ip(request: Request) -> str:
    """Resolve client IP from direct TCP peer and right-to-left X-Forwarded-For chain.

    Forwarded headers are ignored unless the direct TCP peer belongs to TRUSTED_PROXY_IPS.
    """
    raw_peer = request.client.host if request.client and request.client.host else ""
    try:
        peer_ip = ipaddress.ip_address(raw_peer.strip())
    except ValueError:
        return "unknown"

    trusted_networks = _parse_trusted_networks(get_settings().trusted_proxy_ips)
    if not trusted_networks or not _is_ip_in_networks(peer_ip, trusted_networks):
        return str(peer_ip)

    parsed_hops = _parse_forwarded_for_hops(request.headers.get("x-forwarded-for", ""))
    if not parsed_hops:
        return str(peer_ip)

    for hop_ip in reversed(parsed_hops):
        if not _is_ip_in_networks(hop_ip, trusted_networks):
            return str(hop_ip)

    return str(parsed_hops[0])


async def check_and_increment_ip_rate_limit(
    session: AsyncSession,
    endpoint: str,
    client_ip: str,
) -> int | None:
    """Enforce PostgreSQL-backed distributed IP rate limiting.

    Returns Retry-After seconds if exceeded, otherwise None.
    """
    settings = get_settings()
    max_attempts = max(1, int(settings.mfa_ip_rate_limit_max_attempts))
    window_seconds = max(1, int(settings.mfa_ip_rate_limit_window_seconds))
    rate_key = f"{endpoint}:{client_ip}"[:128]
    now = datetime.now(UTC)

    for _ in range(2):
        row = (
            await session.execute(select(MfaRateLimit).where(MfaRateLimit.key == rate_key).with_for_update())
        ).scalar_one_or_none()
        if row is None:
            try:
                async with session.begin_nested():
                    session.add(MfaRateLimit(key=rate_key, attempts=1, windowStart=now, updatedAt=now))
                return None
            except IntegrityError:
                continue

        window_start = row.windowStart
        if window_start.tzinfo is None:
            window_start = window_start.replace(tzinfo=UTC)
        elapsed = (now - window_start).total_seconds()
        if elapsed >= window_seconds:
            row.attempts = 1
            row.windowStart = now
            row.updatedAt = now
            return None
        if row.attempts >= max_attempts:
            return max(1, int(window_seconds - elapsed))
        row.attempts += 1
        row.updatedAt = now
        return None
    return None


async def cleanup_expired_rate_limits(
    session: AsyncSession,
    *,
    retention_hours: int | None = None,
    batch_size: int = 500,
    dry_run: bool = False,
) -> dict[str, int]:
    """Delete expired mfa_rate_limits rows older than retention threshold in bounded batches."""
    settings = get_settings()
    hours = retention_hours if retention_hours is not None else settings.mfa_rate_limit_retention_hours
    min_retention_seconds = max(int(hours) * 3600, int(settings.mfa_ip_rate_limit_window_seconds))
    cutoff = datetime.now(UTC) - timedelta(seconds=min_retention_seconds)

    eligible = int(
        (
            await session.execute(
                select(func.count()).select_from(MfaRateLimit).where(MfaRateLimit.windowStart < cutoff)
            )
        ).scalar_one()
    )
    if dry_run or eligible == 0:
        return {"eligible": eligible, "deleted": 0}

    bounded_batch = max(1, min(int(batch_size), 5000))
    total_deleted = 0
    while True:
        keys: list[str] = list(
            (
                await session.execute(
                    select(MfaRateLimit.key)
                    .where(MfaRateLimit.windowStart < cutoff)
                    .order_by(MfaRateLimit.windowStart.asc())
                    .limit(bounded_batch)
                )
            )
            .scalars()
            .all()
        )
        if not keys:
            break
        result = await session.execute(delete(MfaRateLimit).where(MfaRateLimit.key.in_(keys)))
        await session.commit()
        total_deleted += int(getattr(result, "rowcount", 0) or 0)
        if len(keys) < bounded_batch:
            break

    return {"eligible": eligible, "deleted": total_deleted}


def rate_limited_response(retry_after: int) -> JSONResponse:
    """Build a 429 Too Many Requests response with Retry-After header."""
    return JSONResponse(
        status_code=429,
        content={"success": False, "message": msg.AUTH_MESSAGES["MFA_RATE_LIMITED"]},
        headers={"Retry-After": str(retry_after)},
    )


async def lock_user(session: AsyncSession, user_id: str) -> User | None:
    """Fetch a user row with SELECT ... FOR UPDATE lock."""
    result = await session.execute(select(User).where(User.id == user_id).with_for_update())
    return result.scalar_one_or_none()


def decode_challenge_token(token: str) -> dict[str, Any] | None:
    """Decode and validate an MFA challenge token."""
    settings = get_settings()
    try:
        payload = verify_token(token, None, settings)
    except jwt.PyJWTError:
        return None
    if payload.get("purpose") != "mfa_challenge":
        return None
    if not payload.get("sub") or not payload.get("jti"):
        return None
    return payload


def verify_user_second_factor(
    user: User,
    code: str | None,
    recovery_code: str | None,
) -> tuple[bool, str]:
    """Verify TOTP or unused recovery code against an MFA-enabled user."""
    if code:
        secret = decrypt_totp_secret(user.mfaSecretEncrypted)
        if not secret:
            return False, msg.AUTH_MESSAGES["MFA_CODE_INVALID"]
        matched_step = verify_totp_code(secret, code, user.mfaLastUsedStep)
        if matched_step is None:
            return False, msg.AUTH_MESSAGES["MFA_CODE_INVALID"]
        user.mfaLastUsedStep = matched_step
        return True, ""

    if recovery_code:
        matched, updated_codes = consume_recovery_code(user.mfaRecoveryCodes, recovery_code)
        if not matched:
            return False, msg.AUTH_MESSAGES["MFA_RECOVERY_CODE_INVALID"]
        user.mfaRecoveryCodes = updated_codes
        return True, ""

    return False, msg.AUTH_MESSAGES["MFA_CODE_OR_RECOVERY_REQUIRED"]
