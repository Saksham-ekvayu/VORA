from vora_shared.config import get_settings
from vora_shared.server import (
    configure_service_logging,
    create_db_lifespan,
    create_vora_app,
)

from app.routers import framework_tracking, inbox, notifications

logger = configure_service_logging("notification-service.log", __name__)
lifespan = create_db_lifespan()

settings = get_settings()
app = create_vora_app(title=settings.service_name, lifespan=lifespan)
app.include_router(notifications.router, prefix="/notifications")
app.include_router(inbox.router, prefix="/inbox")
app.include_router(framework_tracking.router, prefix="/framework-tracking")
