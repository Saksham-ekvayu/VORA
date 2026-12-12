from vora_shared.config import get_settings
from vora_shared.server import (
    configure_service_logging,
    create_db_lifespan,
    create_vora_app,
)

from app.routers import deployment_document as deployment_document_router
from app.routers import deployment_framework as deployment_framework_router

logger = configure_service_logging("deployment-framework-service.log", __name__)
lifespan = create_db_lifespan()

settings = get_settings()
app = create_vora_app(title=settings.service_name, lifespan=lifespan)
app.include_router(deployment_framework_router.router, prefix="/deployment-frameworks")
app.include_router(deployment_document_router.router, prefix="/deployment-documents")
