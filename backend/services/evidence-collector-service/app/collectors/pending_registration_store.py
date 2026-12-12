"""Holds the framework/control a recipient was assigned to AT EMAIL-SEND
TIME, before their machine's Windows hostname is known (it only becomes
known once Action1 enrolls it and it pushes its first status). Once the
hostname is known, POST /complete-registration looks the assignment up by
recipient email and finishes the deployment-point registration - so the
merge_id/section_id/control_id only has to be typed once, at send time.

File-based (like remote_status_store.py) rather than a new DB table: the
alembic migration chain is currently broken (see remote_security_monitoring_
feature memory), so adding a table right now isn't safe.
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[4]
PENDING_DIR = BASE_DIR / "shared" / "uploads" / "pending-registrations"


def _safe_key(to: str) -> str:
    return to.strip().lower().replace("/", "_").replace("\\", "_")


def save_pending(
    to: str, merge_id: str, section_id: str, control_id: str, client_name: str | None = None
) -> None:
    PENDING_DIR.mkdir(parents=True, exist_ok=True)
    path = PENDING_DIR / f"{_safe_key(to)}.json"
    path.write_text(
        json.dumps(
            {
                "to": to,
                "client_name": client_name,
                "merge_id": merge_id,
                "section_id": section_id,
                "control_id": control_id,
            },
            indent=2,
        )
    )
    logger.info("Saved pending registration for '%s' -> control %s", to, control_id)


def get_pending(to: str) -> dict | None:
    path = PENDING_DIR / f"{_safe_key(to)}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def delete_pending(to: str) -> None:
    path = PENDING_DIR / f"{_safe_key(to)}.json"
    if path.is_file():
        path.unlink()
