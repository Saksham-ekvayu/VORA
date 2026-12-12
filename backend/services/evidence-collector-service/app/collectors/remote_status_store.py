import json
import logging
from datetime import UTC, datetime
from pathlib import Path

from app.utils.live_logs import add_live_log

BASE_DIR = Path(__file__).resolve().parents[4]
REMOTE_STATUS_DIR = BASE_DIR / "shared" / "uploads" / "remote-security-status"

logger = logging.getLogger(__name__)


def save_remote_status(hostname: str, payload: dict) -> Path:
    host_dir = REMOTE_STATUS_DIR / hostname
    host_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    saved_path = host_dir / f"{timestamp}.json"
    saved_path.write_text(json.dumps(payload, indent=2))

    logger.info("Saved remote security status for '%s' to %s", hostname, saved_path)
    add_live_log(f"Received remote security status from '{hostname}' (patch/AV/firewall)")

    return saved_path


def list_hosts() -> list[str]:
    if not REMOTE_STATUS_DIR.is_dir():
        return []
    return [d.name for d in REMOTE_STATUS_DIR.iterdir() if d.is_dir()]


def get_latest_status(hostname: str) -> dict | None:
    host_dir = REMOTE_STATUS_DIR / hostname
    if not host_dir.is_dir():
        return None

    files = sorted(host_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        return None

    return json.loads(files[0].read_text())


def list_remote_status(hostname: str | None = None, limit: int = 20) -> list[dict]:
    if not REMOTE_STATUS_DIR.is_dir():
        return []

    host_dirs = [REMOTE_STATUS_DIR / hostname] if hostname else list(REMOTE_STATUS_DIR.iterdir())

    files = []  # type: ignore
    for host_dir in host_dirs:
        if not host_dir.is_dir():
            continue
        files.extend(host_dir.glob("*.json"))

    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)

    results = []
    for file in files[:limit]:
        results.append(json.loads(file.read_text()))

    return results
