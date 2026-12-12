"""Reusable field validators mirroring the express-validator rules used by
`authentication-service-main` and `profile-service-main` (see
`user.validation.js` / `organization.validation.js` in both Node services).

Each function raises `ValueError` on failure so it can be used directly
inside Pydantic `field_validator`s — FastAPI turns those into 422s which
`vora_shared.responses.request_validation_exception_handler` reformats into
the Node-style `{success, message, field}` envelope.
"""

import re

import phonenumbers
from vora_shared import messages as msg

_REPEATED_CHARACTER_RE = re.compile(r"([a-z])\1{2,}", re.IGNORECASE | re.DOTALL)
_NAME_CHARS_RE = re.compile(r"^[a-zA-Z\s'-]+$")
_ORGANIZATION_NAME_CHARS_RE = re.compile(r"^[a-zA-Z\s'.-]+$")
_DESIGNATION_CHARS_RE = re.compile(r"^[a-zA-Z0-9\s\-()_]+$")
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]{1,253}\.[^\s@]{2,}$")
_OTP_RE = re.compile(r"^\d{6}$")
_PHONE_STRIP_RE = re.compile(r"[\s\-()+]")


def capitalize_name(name: str) -> str:
    return re.sub(r"\b\w", lambda m: m.group().upper(), name.lower())


def validate_text_input(value: str | None, label: str = "Text") -> str | None:
    if isinstance(value, str) and _REPEATED_CHARACTER_RE.search(value):
        raise ValueError(f"{label} cannot contain the same letter more than twice in a row")
    return value


def validate_designation(value: str | None, *, max_len: int = 15) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    validate_text_input(trimmed, "Designation")
    if not _DESIGNATION_CHARS_RE.match(trimmed):
        raise ValueError(
            "Designation can only contain letters, numbers, spaces, hyphens (-), underscores (_), and parentheses (())."
        )
    if len(re.sub(r"\s", "", trimmed)) > max_len:
        raise ValueError(f"Designation must not exceed {max_len} characters (excluding spaces)")
    return trimmed


def validate_name(
    value: str | None, required: bool = True, *, min_len: int = 3, max_len: int = 30
) -> str | None:
    if value is None:
        if required:
            raise ValueError(msg.VALIDATION_MESSAGES["NAME_REQUIRED"])
        return value
    validate_text_input(value, "Name")
    value = value.strip()
    if not value:
        raise ValueError(msg.VALIDATION_MESSAGES["NAME_REQUIRED"])
    if not _NAME_CHARS_RE.match(value):
        raise ValueError(msg.VALIDATION_MESSAGES["NAME_INVALID_CHARS"])
    name_length = len(re.sub(r"\s", "", value))
    if name_length < min_len or name_length > max_len:
        raise ValueError(
            msg.format_message(msg.VALIDATION_MESSAGES["NAME_LENGTH"], min_len=min_len, max_len=max_len)
        )
    return capitalize_name(value)


def validate_organization_name(value: str | None, required: bool = True) -> str | None:
    if value is None:
        if required:
            raise ValueError(msg.VALIDATION_MESSAGES["ORGANIZATION_NAME_REQUIRED"])
        return value
    validate_text_input(value, "Name")
    value = value.strip()
    if not value:
        raise ValueError(msg.VALIDATION_MESSAGES["ORGANIZATION_NAME_REQUIRED"])
    if not _ORGANIZATION_NAME_CHARS_RE.match(value):
        raise ValueError(msg.VALIDATION_MESSAGES["ORGANIZATION_NAME_INVALID_CHARS"])
    name_length = len(re.sub(r"\s", "", value))
    if name_length < 3 or name_length > 30:
        raise ValueError(msg.format_message(msg.VALIDATION_MESSAGES["NAME_LENGTH"], min_len=3, max_len=30))
    return value


def validate_email(value: str) -> str:
    if value is None:
        raise ValueError(msg.VALIDATION_MESSAGES["EMAIL_REQUIRED"])
    if not value.strip():
        raise ValueError(msg.VALIDATION_MESSAGES["EMAIL_REQUIRED"])
    if not _EMAIL_RE.match(value):
        raise ValueError(msg.VALIDATION_MESSAGES["EMAIL_INVALID_FORMAT"])
    return value.strip().lower()


def validate_password(value: str, field_label: str = "Password") -> str:
    value = value or ""
    if not value:
        raise ValueError(
            msg.format_message(msg.VALIDATION_MESSAGES["FIELD_REQUIRED"], field_label=field_label)
        )
    if len(value) < 8:
        raise ValueError(
            msg.format_message(msg.VALIDATION_MESSAGES["PASSWORD_MIN_LENGTH"], field_label=field_label)
        )
    if not re.search(r"[A-Z]", value):
        raise ValueError(
            msg.format_message(msg.VALIDATION_MESSAGES["PASSWORD_UPPERCASE"], field_label=field_label)
        )
    if not re.search(r"[a-z]", value):
        raise ValueError(
            msg.format_message(msg.VALIDATION_MESSAGES["PASSWORD_LOWERCASE"], field_label=field_label)
        )
    if not re.search(r"\d", value):
        raise ValueError(
            msg.format_message(msg.VALIDATION_MESSAGES["PASSWORD_NUMBER"], field_label=field_label)
        )
    if not re.search(r"[@$!%*#?&]", value):
        raise ValueError(
            msg.format_message(msg.VALIDATION_MESSAGES["PASSWORD_SPECIAL_CHAR"], field_label=field_label)
        )
    return value


def sanitize_phone(value: str) -> str:
    return _PHONE_STRIP_RE.sub("", value)


def _is_valid_phone_number(value: str) -> bool:
    cleaned = sanitize_phone(value)
    if not value.lstrip().startswith("+"):
        value = f"+{cleaned}" if len(cleaned) > 10 else cleaned
        region = None if value.startswith("+") else "IN"
    else:
        region = None
    try:
        parsed = phonenumbers.parse(value, region)
    except phonenumbers.NumberParseException:
        return False
    return phonenumbers.is_valid_number(parsed)


def phone_numbers_match(primary: str | None, secondary: str | None) -> bool:
    if not primary or not secondary:
        return False
    return sanitize_phone(primary) == sanitize_phone(secondary)


def validate_distinct_phone_numbers(primary: str | None, secondary: str | None) -> None:
    if phone_numbers_match(primary, secondary):
        raise ValueError(msg.PROFILE_MESSAGES["PHONE_NUMBERS_MUST_DIFFER"])


def validate_phone(value: str | None, required: bool = True) -> str | None:
    if not value or not value.strip():
        if required:
            raise ValueError(msg.VALIDATION_MESSAGES["PHONE_REQUIRED"])
        return value
    cleaned = sanitize_phone(value.strip())
    if not re.fullmatch(r"\d+", cleaned):
        raise ValueError(msg.VALIDATION_MESSAGES["PHONE_DIGITS_ONLY"])
    if not _is_valid_phone_number(value.strip()):
        raise ValueError("Please enter a valid phone number")
    return cleaned


def validate_organization_phone(value: str | None, required: bool = False) -> str | None:
    if not value or not value.strip():
        if required:
            raise ValueError(msg.VALIDATION_MESSAGES["PHONE_REQUIRED"])
        return value
    cleaned = sanitize_phone(value.strip())
    if not re.fullmatch(r"\d+", cleaned):
        raise ValueError(msg.VALIDATION_MESSAGES["PHONE_DIGITS_ONLY"])
    if not _is_valid_phone_number(value.strip()):
        raise ValueError("Please enter a valid phone number")
    return cleaned


def validate_otp(value: str) -> str:
    value = value or ""
    if not value:
        raise ValueError(msg.VALIDATION_MESSAGES["OTP_REQUIRED"])
    if not _OTP_RE.match(value):
        raise ValueError(msg.VALIDATION_MESSAGES["OTP_LENGTH"])
    return value


def validate_role(value: str) -> str:
    value = (value or "").strip().lower()
    if not value:
        raise ValueError(msg.VALIDATION_MESSAGES["ROLE_REQUIRED"])
    if len(value) < 1 or len(value) > 50:
        raise ValueError(msg.VALIDATION_MESSAGES["ROLE_LENGTH"])
    return value


_WIN_DRIVE_RE = re.compile(r"^[a-zA-Z]:[/\\]")
_UNC_RE = re.compile(r"^(?:\\\\|//)[^/\\:*?\"<>|]+[/\\]")
_UNIX_ABS_RE = re.compile(r"^/[^:*?\"<>|]*")
_UNIX_HOME_RE = re.compile(r"^~[/\\][^:*?\"<>|]*")
_REL_PATH_RE = re.compile(r"^(?:\.\.?[/\\]|[a-zA-Z0-9_-]+[/\\]).+")
_REMOTE_SSH_RE = re.compile(r"^(?:ssh|sftp)://[^/\\:*?\"<>|\s]+/.+$", re.IGNORECASE)
_REMOTE_SCP_RE = re.compile(r"^(?:[a-zA-Z0-9._-]+@)?[a-zA-Z0-9._-]{2,}:/[^*?\"<>|]*$")
_S3_URI_RE = re.compile(r"^s3[an]?://[a-z0-9][a-z0-9.-]{1,61}[a-z0-9](?:/.*)?$", re.IGNORECASE)
_S3_BUCKET_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9](?:/.*)?$", re.IGNORECASE)
_S3_HTTPS_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)


def validate_evidence_path(value: str | None, source: str | None = "local") -> str:
    path = (value or "").strip()
    if not path:
        raise ValueError("Path is required.")

    source_norm = (source or "local").strip().lower()
    if source_norm == "aws":
        if not (_S3_URI_RE.match(path) or _S3_BUCKET_KEY_RE.match(path) or _S3_HTTPS_RE.match(path)):
            raise ValueError("Please provide a valid AWS S3 path (e.g. s3://bucket-name/folder).")
        return path

    is_win = bool(_WIN_DRIVE_RE.match(path))
    is_unc = bool(_UNC_RE.match(path))
    is_unix = bool(_UNIX_ABS_RE.match(path))
    is_home = bool(_UNIX_HOME_RE.match(path))
    is_rel = bool(_REL_PATH_RE.match(path))
    is_remote = bool(_REMOTE_SSH_RE.match(path) or _REMOTE_SCP_RE.match(path))

    rest = path[2:] if is_win else path
    has_illegal = bool(re.search(r'[*?"<>|]', rest))

    if has_illegal or not (is_win or is_unc or is_unix or is_home or is_rel or is_remote):
        raise ValueError(
            "Please provide a valid directory path (e.g. C:\\Users\\..., /home/..., or user@host:/path/...)."
        )

    return path
