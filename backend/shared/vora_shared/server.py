import inspect
import logging
import sys
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from vora_shared.config import get_settings
from vora_shared.database import connect_db, disconnect_db
from vora_shared.responses import (
    http_exception_handler,
    request_validation_exception_handler,
)


def _resolve_service_log_dir() -> Path:
    """Resolve `<service-dir>/logs` from the caller module path, falling back to `cwd/logs`."""
    frame = inspect.currentframe()
    caller = frame.f_back.f_back if frame and frame.f_back else None
    if caller:
        caller_path = Path(caller.f_code.co_filename).resolve()
        if caller_path.parent.name == "app":
            return caller_path.parent.parent / "logs"
        return caller_path.parent / "logs"
    return Path("logs")


def configure_service_logging(log_filename: str, logger_name: str = "__main__") -> logging.Logger:
    """Ensure `<service>/logs/` exists and configure standard stdout + file logging for a service."""
    log_dir = _resolve_service_log_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_dir / log_filename, mode="a"),
        ],
    )
    return logging.getLogger(logger_name)


def create_db_lifespan(
    *,
    before_connect: Callable[[Any], Any] | None = None,
    on_startup: Callable[[Any], Any] | None = None,
    on_shutdown: Callable[[], Any] | None = None,
):
    """Create a FastAPI lifespan managing shared DB connection and optional lifecycle hooks."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        settings = get_settings()
        if before_connect is not None:
            res = before_connect(settings)
            if inspect.isawaitable(res):
                await res
        connect_db(settings.resolved_database_url())
        if on_startup is not None:
            res = on_startup(settings)
            if inspect.isawaitable(res):
                await res
        try:
            yield
        finally:
            if on_shutdown is not None:
                res = on_shutdown()
                if inspect.isawaitable(res):
                    await res
            await disconnect_db()

    return lifespan


def create_vora_app(title: str | None = None, lifespan: Callable[[FastAPI], Any] | None = None) -> FastAPI:
    @asynccontextmanager
    async def custom_lifespan(app_instance: FastAPI):
        port = 8000
        if "--port" in sys.argv:
            try:
                port = int(sys.argv[sys.argv.index("--port") + 1])
            except (ValueError, IndexError):
                pass

        logger = logging.getLogger("uvicorn.error")
        logger.info("Service URL: http://localhost:%s", port)
        logger.info("Docs URL: http://localhost:%s/docs", port)

        if lifespan:
            # We call the user's lifespan context manager
            async with lifespan(app_instance):
                yield
        else:
            yield

    settings = get_settings()
    app_title = title or settings.service_name
    app = FastAPI(
        title=app_title,
        lifespan=custom_lifespan,
        swagger_ui_parameters={"persistAuthorization": True},
    )

    origins = [o.strip() for o in settings.cors_origin.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["*"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "x-tenant-id"],
    )

    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore
    app.add_exception_handler(RequestValidationError, request_validation_exception_handler)  # type: ignore

    @app.get("/")
    async def root():
        return {"success": True, "message": f"Welcome to {app.title}"}

    @app.get("/health")
    async def health():
        return {
            "success": True,
            "service": app_title.lower().replace(" ", "-"),
            "status": "healthy",
        }

    return app
