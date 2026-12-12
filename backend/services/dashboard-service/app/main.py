from vora_shared.config import get_settings
from vora_shared.server import (
    configure_service_logging,
    create_db_lifespan,
    create_vora_app,
)

from app.routers import global_expert as global_expert_router
from app.routers import org_admin as org_admin_router
from app.routers import org_auditor as org_auditor_router
from app.routers import org_expert as org_expert_router
from app.routers import superadmin as super_admin_router

logger = configure_service_logging("dashboard-service.log", __name__)
lifespan = create_db_lifespan()

settings = get_settings()
app = create_vora_app(title=settings.service_name, lifespan=lifespan)
app.include_router(super_admin_router.router, prefix="/dashboard/superadmin")
app.include_router(global_expert_router.router, prefix="/dashboard/global-expert")
app.include_router(org_admin_router.router, prefix="/dashboard/org-admin")
app.include_router(org_auditor_router.router, prefix="/dashboard/org-auditor")
app.include_router(org_expert_router.router, prefix="/dashboard/org-expert")
