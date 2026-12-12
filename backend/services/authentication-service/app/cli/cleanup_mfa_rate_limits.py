"""Maintenance CLI command to clean up expired mfa_rate_limits rows in bounded batches."""

from __future__ import annotations

import argparse
import asyncio
import logging

from vora_shared.config import get_settings
from vora_shared.database import connect_db, disconnect_db, session_scope

from app.helpers.mfa_helper import cleanup_expired_rate_limits

logger = logging.getLogger("mfa_rate_limit_cleanup")


async def _run_cleanup(retention_hours: int | None, batch_size: int, dry_run: bool) -> dict[str, int]:
    settings = get_settings()
    connect_db(settings.resolved_database_url())
    try:
        async with session_scope() as session:
            result = await cleanup_expired_rate_limits(
                session,
                retention_hours=retention_hours,
                batch_size=batch_size,
                dry_run=dry_run,
            )
        logger.info(
            "MFA rate-limit cleanup finished | dry_run=%s | eligible=%d | deleted=%d",
            dry_run,
            result["eligible"],
            result["deleted"],
        )
        return result
    finally:
        await disconnect_db()


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean up expired MFA IP rate-limit records.")
    parser.add_argument(
        "--retention-hours", type=int, default=None, help="Override retention threshold in hours."
    )
    parser.add_argument(
        "--batch-size", type=int, default=500, help="Maximum rows deleted per batch (default: 500)."
    )
    parser.add_argument("--dry-run", action="store_true", help="Report eligible records without deleting.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    result = asyncio.run(_run_cleanup(args.retention_hours, args.batch_size, args.dry_run))
    print(f"eligible={result['eligible']} deleted={result['deleted']} dry_run={args.dry_run}")


if __name__ == "__main__":
    main()
