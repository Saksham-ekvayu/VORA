import math
from datetime import UTC, datetime
from typing import Any


def utcnow() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(UTC)


def get_attr_or_key(obj: Any, key: str, default: Any = None) -> Any:
    """Read `key` from a dict or attribute from an object, returning `default` if absent."""
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def dump_model(obj: Any) -> Any:
    """Recursively serialize Pydantic models, lists, and dicts into JSON-compatible data."""
    if obj is None:
        return None
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if isinstance(obj, list):
        return [dump_model(x) for x in obj]
    if isinstance(obj, dict):
        return {k: dump_model(v) for k, v in obj.items()}
    return obj


def format_file_size(num_bytes: float | None) -> str:
    if not num_bytes or num_bytes <= 0:
        return "0 Bytes"
    sizes = ["Bytes", "KB", "MB", "GB", "TB", "PB"]
    i = math.floor(math.log(num_bytes) / math.log(1024))
    # Ensure we don't go out of bounds for extremely large numbers
    i = min(i, len(sizes) - 1)
    return f"{round((num_bytes / (1024**i)) * 100) / 100} {sizes[i]}"


def format_user_ref(user: Any | None, fallback_id: Any = None) -> dict:
    """Format a related user reference, returning the shared Deleted User payload when missing or soft-deleted."""
    resolved_id = get_attr_or_key(user, "id") or fallback_id
    id_str = str(resolved_id) if resolved_id else None
    is_deleted = bool(get_attr_or_key(user, "isDeleted", False))

    if user is None or is_deleted:
        return {
            "id": id_str,
            "name": "Deleted User",
            "email": "N/A",
            "role": "N/A",
            "avatar": None,
            "isDeleted": True,
        }

    return {
        "id": id_str,
        "name": get_attr_or_key(user, "name", "Unknown") or "Unknown",
        "email": get_attr_or_key(user, "email", "N/A") or "N/A",
        "role": get_attr_or_key(user, "role", "N/A") or "N/A",
        "avatar": get_attr_or_key(user, "avatar", None),
    }


def format_uploaded_by(uploaded_by_user: Any | None, uploaded_by_id: Any = None) -> dict:
    return format_user_ref(uploaded_by_user, uploaded_by_id)


def format_optional_user_ref(user: Any | None, fallback_id: Any = None) -> dict | None:
    """Return `format_user_ref` when a user or fallback ID is present, otherwise `None`."""
    if user is None and not fallback_id:
        return None
    return format_user_ref(user, fallback_id)
