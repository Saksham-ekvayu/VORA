from pathlib import Path

from dotenv import load_dotenv
from vora_shared.config import get_settings
from vora_shared.server import (
    configure_service_logging,
    create_db_lifespan,
    create_vora_app,
)

from app.routers import extract as extract_router

# Load configuration from this service's .env file.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

logger = configure_service_logging("extract-controls-service.log", __name__)
lifespan = create_db_lifespan()

settings = get_settings()
app = create_vora_app(title=settings.service_name, lifespan=lifespan)
app.include_router(extract_router.router, prefix="/api/extract")
