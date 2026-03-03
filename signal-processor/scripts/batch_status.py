#!/usr/bin/env python3
"""Display current batch processing progress."""
from __future__ import annotations

import asyncio

from src.batch.progress import calculate_batch_progress
from src.config.settings import Settings
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository


async def _run() -> None:
    settings = Settings()
    driver = create_async_driver(settings.neo4j)

    try:
        signal_repo = Neo4jSignalRepository(driver)
        counts = await signal_repo.count_by_status()
        progress = calculate_batch_progress(counts)

        print(f"Total signals: {progress.total}")
        print(f"Completed:     {progress.completed} ({progress.completion_percentage}%)")
        print(f"Failed:        {progress.failed}")
        print(f"In progress:   {progress.in_progress}")
        print(f"Pending:       {progress.pending}")
        print()
        print("Breakdown by status:")
        for status, count in sorted(progress.counts_by_status.items()):
            print(f"  {status:30s} {count}")
    finally:
        await driver.close()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
