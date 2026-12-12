import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from apscheduler.events import EVENT_JOB_ADDED, EVENT_JOB_REMOVED
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from vora_shared.websockets import WebSocketBroadcaster

import app.utils.live_logs as live_log_manager
from app.services.evidence_collector_controller import run_pipeline

logger = logging.getLogger(__name__)


# --- Event Broadcaster for WebSocket ---
scheduler_broadcaster = WebSocketBroadcaster()


def broadcast_scheduler_status(_event=None) -> None:
    status = scheduler_status()
    scheduler_broadcaster.broadcast(status)


# ---------------------------------------


live_logs = []  # type: ignore

scheduler = AsyncIOScheduler()
scheduler.add_listener(broadcast_scheduler_status, EVENT_JOB_ADDED | EVENT_JOB_REMOVED)

current_scheduler_config: dict[str, Any] = {"scheduler_type": "interval", "minutes": 1}


def _state_file() -> Path:
    """Where the scheduler's last Start/Stop is remembered across restarts.

    In Docker, HF_HOME is /app/.cache/huggingface on the persistent
    "model-cache" volume, so the file survives redeploys; locally it lives in
    the git-ignored logs/ folder.
    """
    if os.getenv("SCHEDULER_STATE_FILE"):
        return Path(os.environ["SCHEDULER_STATE_FILE"])
    if os.getenv("HF_HOME"):
        return Path(os.environ["HF_HOME"]).parent / "evidence-collector-service-state.json"
    return Path("logs") / "evidence-collector-service-state.json"


def _save_state(running: bool, config: dict[str, Any]) -> None:
    try:
        path = _state_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"running": running, "config": config}), encoding="utf-8")
    except OSError:
        logger.exception("Could not save scheduler state (it will not auto-resume)")


def resume_scheduler_if_enabled() -> None:
    """On service startup: if the scheduler was running before the restart or
    redeploy, start it again with the same settings (nobody has to click Start)."""
    path = _state_file()
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return
    except (OSError, ValueError):
        logger.exception("Could not read scheduler state from %s", path)
        return
    if state.get("running") and isinstance(state.get("config"), dict):
        result = start_dynamic_scheduler(state["config"])
        if not result.get("status"):
            _save_state(False, state["config"])
            logger.warning(
                "Could not resume scheduler after restart: %s. State has been reset.",
                result.get("message"),
            )
        else:
            logger.info("Scheduler resumed after restart with %s: %s", state["config"], result.get("message"))


def _parse_iso_date(date_str: str) -> datetime:
    if date_str.endswith("Z"):
        date_str = date_str[:-1] + "+00:00"
    return datetime.fromisoformat(date_str)


def _build_schedule_kwargs(
    start_date_str: str | None, end_date_str: str | None
) -> tuple[dict | None, str | None]:
    kwargs: dict = {"id": "evidence_collector_pipeline", "replace_existing": True}
    if start_date_str:
        try:
            kwargs["start_date"] = _parse_iso_date(start_date_str)
        except ValueError:
            pass
    else:
        kwargs["next_run_time"] = datetime.now(UTC)

    if end_date_str:
        try:
            parsed_end_date = _parse_iso_date(end_date_str)
            kwargs["end_date"] = parsed_end_date
            if parsed_end_date < datetime.now(UTC):
                return None, "End date cannot be in the past."
        except ValueError:
            pass
    return kwargs, None


def _register_scheduler_job(scheduler_type: str, payload: dict, kwargs: dict) -> None:
    job_kwargs = {"framework_id": payload["framework_id"]} if payload.get("framework_id") else {}
    if scheduler_type == "interval":
        scheduler.add_job(
            run_pipeline, "interval", minutes=payload.get("minutes", 1), kwargs=job_kwargs, **kwargs
        )
    else:
        scheduler.add_job(
            run_pipeline,
            "cron",
            hour=payload.get("hour", 0),
            minute=payload.get("minute", 0),
            kwargs=job_kwargs,
            **kwargs,
        )


def start_dynamic_scheduler(payload: dict):
    scheduler_type = payload.get("scheduler_type", "interval")
    scheduler.remove_all_jobs()

    kwargs, date_error = _build_schedule_kwargs(payload.get("start_date"), payload.get("end_date"))
    if date_error or kwargs is None:
        return {"status": False, "message": date_error or "Invalid schedule dates."}

    _register_scheduler_job(scheduler_type, payload, kwargs)

    if not scheduler.running:
        try:
            scheduler.start()
        except (RuntimeError, ValueError, OSError) as e:
            logger.exception("Failed to start scheduler")
            return {"status": False, "message": f"Failed to start scheduler: {e}"}

    current_scheduler_config.clear()
    current_scheduler_config.update({k: v for k, v in payload.items() if v is not None})
    _save_state(True, dict(current_scheduler_config))

    broadcast_scheduler_status()

    framework_label = payload.get("framework_name")
    message = (
        f"Scheduler started for {framework_label}"
        if framework_label
        else "Scheduler started - sources are auto-detected from the LIVE deployment framework"
    )
    return {"status": True, "message": message}


def stop_scheduler():
    if not scheduler.running:
        # Still remember the Stop, so it is not auto-resumed after a restart
        _save_state(False, dict(current_scheduler_config))
        return {"Status": False, "Message": "Scheduler is already stop"}
    if scheduler.running:
        scheduler.shutdown(wait=False)
        live_log_manager.live_logs.clear()
    # Stopped on purpose: do not resume after the next restart
    _save_state(False, dict(current_scheduler_config))

    broadcast_scheduler_status()

    return {"status": True, "message": "Scheduler stopped successfully"}


def scheduler_status():
    jobs = scheduler.get_jobs()

    # If scheduler is running but no jobs remain (e.g. end_date passed), we report it as not running
    is_running = scheduler.running and len(jobs) > 0

    return {
        "running": is_running,
        "jobs": [job.id for job in jobs],
        "config": current_scheduler_config,
        "framework_id": current_scheduler_config.get("framework_id"),
        "framework_name": current_scheduler_config.get("framework_name"),
        "framework_version": current_scheduler_config.get("framework_version"),
        "package_version": current_scheduler_config.get("package_version"),
    }


def add_live_log(message):

    live_logs.append(message)

    # STORE ONLY LAST 100 LOGS
    if len(live_logs) > 1000:
        live_logs.pop(0)

    logger.info(message)
