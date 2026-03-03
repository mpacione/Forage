#!/usr/bin/env python3
"""Bulk-ingest URLs from Slack export markdown files into the signal-processor pipeline."""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from src.batch.ingestion import ingest_urls
from src.batch.parser import parse_slack_urls_directory
from src.config.settings import Settings
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository


async def _run(directory: Path, batch_size: int) -> None:
    print(f"Parsing Slack URL files from {directory} ...")
    entries = parse_slack_urls_directory(directory)
    print(f"Found {len(entries)} URL entries across files")

    if not entries:
        print("Nothing to ingest.")
        return

    settings = Settings()
    driver = create_async_driver(settings.neo4j)

    try:
        signal_repo = Neo4jSignalRepository(driver)
        result = await ingest_urls(entries, signal_repo, batch_size=batch_size)

        print(f"\nIngestion complete:")
        print(f"  Total parsed:      {result.total_parsed}")
        print(f"  Created:           {result.created}")
        print(f"  Skipped duplicate: {result.skipped_duplicate}")
        print(f"  Skipped invalid:   {result.skipped_invalid}")
    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest URLs from Slack export markdown files"
    )
    parser.add_argument(
        "directory",
        type=Path,
        help="Directory containing urls_*.md files",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="Number of signals per batch insert (default: 500)",
    )
    args = parser.parse_args()

    if not args.directory.is_dir():
        print(f"Error: {args.directory} is not a directory", file=sys.stderr)
        sys.exit(1)

    asyncio.run(_run(args.directory, args.batch_size))


if __name__ == "__main__":
    main()
