#!/usr/bin/env python3
"""Ingest URLs from Slack export markdown files into the signal-processor pipeline.

Usage (from signal-processor/):
    uv run python scripts/ingest_urls.py path/to/urls_aerospace.md
    uv run python scripts/ingest_urls.py path/to/slack_urls/ --all
    uv run python scripts/ingest_urls.py path/to/urls_aerospace.md --monitor

Usage (from anywhere):
    uv run --project /path/to/signal-processor python scripts/ingest_urls.py ...
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, _PROJECT_ROOT)

from src.batch.ingestion import ingest_urls  # noqa: E402
from src.batch.parser import parse_slack_urls_directory, parse_slack_urls_file  # noqa: E402
from src.batch.progress import calculate_batch_progress  # noqa: E402
from src.config.settings import Settings  # noqa: E402
from src.repositories.neo4j.driver import create_async_driver  # noqa: E402
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository  # noqa: E402

STAGE_ORDER = [
    "pending",
    "extracting",
    "extracted",
    "structuring",
    "structured",
    "entity_extracting",
    "entities_resolved",
    "graph_linking",
    "graph_linked",
    "implications_enriching",
    "implications_enriched",
    "image_generating",
    "completed",
]

STAGE_LABELS = {
    "pending": "Pending",
    "extracting": "Fetching content",
    "extracted": "Awaiting structuring",
    "structuring": "Structuring (LLM)",
    "structured": "Awaiting entity extraction",
    "entity_extracting": "Extracting entities",
    "entities_resolved": "Awaiting graph linking",
    "graph_linking": "Linking graph",
    "graph_linked": "Awaiting implications",
    "implications_enriching": "Enriching implications",
    "implications_enriched": "Awaiting image gen",
    "image_generating": "Generating image",
    "completed": "Completed",
    "failed": "Failed",
    "deduplicated": "Deduplicated",
}

BAR_WIDTH = 20


def _progress_bar(done: int, total: int) -> str:
    if total == 0:
        return f"[{'░' * BAR_WIDTH}]"
    filled = round(BAR_WIDTH * done / total)
    return f"[{'█' * filled}{'░' * (BAR_WIDTH - filled)}]"


def _render_monitor(counts: dict[str, int], total_ingested: int) -> str:
    progress = calculate_batch_progress(counts)

    terminal = progress.completed + progress.failed
    deduped = counts.get("deduplicated", 0)
    terminal_plus_dedup = terminal + deduped

    lines = []
    lines.append("")
    bar = _progress_bar(progress.completed, total_ingested)
    lines.append(
        f"  {bar}  {progress.completed}/{total_ingested} completed  "
        f"({progress.completion_percentage}%)"
    )
    lines.append("")

    if progress.failed > 0:
        lines.append(f"  ⚠  Failed: {progress.failed}")

    active_stages = [
        (status, counts.get(status, 0))
        for status in STAGE_ORDER
        if counts.get(status, 0) > 0 and status != "completed"
    ]

    if active_stages:
        lines.append("  Pipeline:")
        for status, count in active_stages:
            label = STAGE_LABELS.get(status, status)
            lines.append(f"    {label:30s} {count:>4}")

    lines.append("")
    lines.append(
        f"  Total: {progress.total}  |  "
        f"Done: {progress.completed}  |  "
        f"Active: {progress.in_progress}  |  "
        f"Queued: {progress.pending}  |  "
        f"Failed: {progress.failed}"
    )

    return "\n".join(lines)


async def _monitor_progress(
    signal_repo: Neo4jSignalRepository,
    total_ingested: int,
    poll_interval: float,
) -> None:
    print("\nMonitoring pipeline progress (Ctrl+C to stop)...\n")

    prev_line_count = 0

    while True:
        counts = await signal_repo.count_by_status()
        output = _render_monitor(counts, total_ingested)

        if prev_line_count > 0:
            sys.stdout.write(f"\033[{prev_line_count}A\033[J")

        sys.stdout.write(output + "\n")
        sys.stdout.flush()

        prev_line_count = output.count("\n") + 1

        progress = calculate_batch_progress(counts)
        remaining = progress.pending + progress.in_progress
        if remaining == 0:
            print("\nAll signals reached a terminal state.")
            break

        await asyncio.sleep(poll_interval)


async def _run(
    entries_source: Path,
    all_in_dir: bool,
    batch_size: int,
    monitor: bool,
    poll_interval: float,
) -> None:
    if all_in_dir:
        print(f"Parsing all urls_*.md files from {entries_source} ...")
        entries = parse_slack_urls_directory(entries_source)
        print(f"Found {len(entries)} URL entries across files")
    else:
        print(f"Parsing {entries_source.name} ...")
        entries = parse_slack_urls_file(entries_source)
        print(f"Found {len(entries)} URL entries")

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

        if monitor and result.created > 0:
            await _monitor_progress(signal_repo, result.created, poll_interval)
        elif monitor and result.created == 0:
            print("\nNo new signals created — nothing to monitor.")
    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest URLs from Slack export markdown files"
    )
    parser.add_argument(
        "path",
        type=Path,
        help="Path to a single urls_*.md file, or a directory when used with --all",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        dest="all_in_dir",
        help="Treat path as a directory and ingest all urls_*.md files within it",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="Number of signals per batch insert (default: 500)",
    )
    parser.add_argument(
        "--monitor",
        action="store_true",
        help="After ingestion, poll the DB and display live pipeline progress",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=5.0,
        help="Seconds between progress polls when monitoring (default: 5)",
    )
    args = parser.parse_args()

    if args.all_in_dir:
        if not args.path.is_dir():
            print(
                f"Error: {args.path} is not a directory (required with --all)",
                file=sys.stderr,
            )
            sys.exit(1)
    else:
        if not args.path.is_file():
            print(f"Error: {args.path} is not a file", file=sys.stderr)
            sys.exit(1)

    asyncio.run(
        _run(args.path, args.all_in_dir, args.batch_size, args.monitor, args.poll_interval)
    )


if __name__ == "__main__":
    main()
