import asyncio

from vora_shared.config import get_settings
from vora_shared.server import (
    configure_service_logging,
    create_db_lifespan,
    create_vora_app,
)

from app.routers.devices import router as devices_router
from app.routers.remote_status import router as remote_status_router
from app.routers.report_files import router as report_files_router
from app.routers.scheduler import router as scheduler_router
from app.scheduler import resume_scheduler_if_enabled

logger = configure_service_logging("evidence-collector-service.log", __name__)


async def _resume_scheduler(_settings):
    # If the scheduler was running before this restart/redeploy, start it again
    await asyncio.to_thread(resume_scheduler_if_enabled)


lifespan = create_db_lifespan(on_startup=_resume_scheduler)

settings = get_settings()
app = create_vora_app(
    title=settings.service_name,
    lifespan=lifespan,
)

app.include_router(scheduler_router, prefix="/api/evidence-collector")
app.include_router(remote_status_router, prefix="/api/evidence-collector")
app.include_router(report_files_router, prefix="/api/evidence-collector")
app.include_router(devices_router, prefix="/api/evidence-collector")
