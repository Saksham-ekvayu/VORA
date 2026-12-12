from vora_shared.config import get_settings
from vora_shared.server import (
    configure_service_logging,
    create_db_lifespan,
    create_vora_app,
)

from app.helpers.mfa_helper import validate_mfa_configuration
from app.routers import auth as auth_router
from app.routers import mfa as mfa_router

logger = configure_service_logging("authentication-service.log", __name__)
lifespan = create_db_lifespan(before_connect=validate_mfa_configuration)

settings = get_settings()
app = create_vora_app(title=settings.service_name, lifespan=lifespan)
app.include_router(auth_router.router, prefix="/auth")
app.include_router(mfa_router.router, prefix="/auth")
