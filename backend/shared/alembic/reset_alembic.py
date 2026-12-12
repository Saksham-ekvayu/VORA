import asyncio
import os
import sys

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine
from vora_shared.config import get_settings

# Ensure we can import from vora_shared
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def drop_alembic():
    url = get_settings().resolved_database_url()
    engine = create_async_engine(url)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    except (SQLAlchemyError, OSError) as e:
        print(f"Could not drop alembic_version: {e}")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(drop_alembic())
