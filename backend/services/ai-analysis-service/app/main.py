import asyncio
import logging
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from vora_shared.config import get_settings
from vora_shared.database import connect_db, disconnect_db
from vora_shared.server import create_vora_app

from app.routers import comparison as comparison_router
from app.routers import config as config_router
from app.routers import gap as gap_router
from app.services.comparison_runner import _get_embedder_async

# Create logs directory if it doesn't exist
os.makedirs("logs", exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("logs/ai-analysis-service.log", mode="a"),
    ],
)

logger = logging.getLogger(__name__)

# Reduce noise from 3rd party libraries
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)


@asynccontextmanager
async def lifespan(_: FastAPI):
    app_settings = get_settings()
    connect_db(app_settings.resolved_database_url())

    # Pre-load the SentenceTransformer model in the background on startup
    embedder_task = asyncio.create_task(_get_embedder_async())

    try:
        yield
    finally:
        if not embedder_task.done():
            embedder_task.cancel()
        await disconnect_db()


settings = get_settings()
app = create_vora_app(title=settings.service_name, lifespan=lifespan)
app.include_router(comparison_router.router, prefix="/api/comparison")
app.include_router(gap_router.router, prefix="/api/deployment-gap")
app.include_router(config_router.router, prefix="/api/config")
