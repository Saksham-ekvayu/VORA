from vora_shared.config import get_settings
from vora_shared.server import (
    configure_service_logging,
    create_db_lifespan,
    create_vora_app,
)

from app.routers import access as access_router
from app.routers import categories as categories_router

logger = configure_service_logging("framework-category-service.log", __name__)
lifespan = create_db_lifespan()

settings = get_settings()
app = create_vora_app(title=settings.service_name, lifespan=lifespan)
app.include_router(categories_router.router, prefix="/framework-categories")
app.include_router(access_router.router, prefix="/framework-category-access")
