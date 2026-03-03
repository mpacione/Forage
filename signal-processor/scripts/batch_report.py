#!/usr/bin/env python3
"""Display error report for failed signals."""
from __future__ import annotations

import asyncio

from src.batch.reporting import summarize_failures
from src.config.settings import Settings
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.repositories.protocols import SignalFilters


async def _run() -> None:
    settings = Settings()
    driver = create_async_driver(settings.neo4j)

    try:
        signal_repo = Neo4jSignalRepository(driver)
        failed_signals, _total = await signal_repo.list_signals(
            SignalFilters(status="failed", limit=1000)
        )
        summary = summarize_failures(failed_signals)

        print(f"Total failed: {summary.total_failed}")
        print()

        if summary.by_stage:
            print("Failures by stage:")
            for stage, count in sorted(
                summary.by_stage.items(), key=lambda x: -x[1]
            ):
                print(f"  {stage:30s} {count}")
            print()

        if summary.details:
            print("Details (first 50):")
            for detail in summary.details[:50]:
                print(f"  [{detail.stage}] {detail.url}")
                if detail.error_message:
                    print(f"    -> {detail.error_message}")
    finally:
        await driver.close()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
