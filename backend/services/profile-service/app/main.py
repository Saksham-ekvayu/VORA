from pathlib import Path

from fastapi.staticfiles import StaticFiles
from vora_shared.config import get_settings
from vora_shared.server import (
    configure_service_logging,
    create_db_lifespan,
    create_vora_app,
)

from app.routers import admin as admin_router
from app.routers import user as user_router

UPLOADS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "shared" / "uploads"

logger = configure_service_logging("profile-service.log", __name__)
lifespan = create_db_lifespan(
    on_startup=lambda _s: UPLOADS_DIR.mkdir(parents=True, exist_ok=True),
)

settings = get_settings()
app = create_vora_app(title=settings.service_name, lifespan=lifespan)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")
app.include_router(user_router.router, prefix="/user")
app.include_router(admin_router.router, prefix="/admin")
