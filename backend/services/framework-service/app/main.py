from vora_shared.config import get_settings
from vora_shared.server import (
    configure_service_logging,
    create_db_lifespan,
    create_vora_app,
)

from app.routers import framework
from app.routers import framework_assignment as framework_assignment_router

logger = configure_service_logging("framework-service.log", __name__)
lifespan = create_db_lifespan()

settings = get_settings()
app = create_vora_app(title=settings.service_name, lifespan=lifespan)

app.include_router(framework.router, prefix="/framework")
app.include_router(framework_assignment_router.router, prefix="/assignment-frameworks")
