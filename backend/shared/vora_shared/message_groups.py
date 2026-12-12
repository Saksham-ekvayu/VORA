"""Helpers for composing centralized message dictionaries."""


def merge_message_groups(*groups: dict[str, str]) -> dict[str, str]:
    """Merge topic groups and fail loudly if a message key is duplicated."""
    merged: dict[str, str] = {}
    for group in groups:
        duplicates = merged.keys() & group.keys()
        if duplicates:
            raise ValueError(f"Duplicate message keys: {sorted(duplicates)}")
        merged.update(group)
    return merged
