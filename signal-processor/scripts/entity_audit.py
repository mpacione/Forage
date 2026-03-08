#!/usr/bin/env python3
"""Audit entity grounding across the processed signal corpus."""
from __future__ import annotations

import argparse
import asyncio
import csv
from pathlib import Path

from src.batch.entity_audit import (
    build_entity_signal_matches,
    format_matches_as_csv_rows,
    summarize_audit,
)
from src.config.settings import Settings
from src.models.entity import Entity
from src.models.signal import Signal
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.repositories.protocols import SignalFilters

ENTITY_RESOLVED_STATUSES = [
    "entities_resolved",
    "graph_linking",
    "graph_linked",
    "implications_enriching",
    "implications_enriched",
    "image_generating",
    "completed",
]


async def _fetch_signals_with_entities(
    signal_repo: Neo4jSignalRepository,
    entity_repo: Neo4jEntityRepository,
) -> tuple[list[tuple[Signal, list[Entity]]], list[Entity]]:
    page_size = 100
    pairs: list[tuple[Signal, list[Entity]]] = []
    all_entities_by_id: dict[str, Entity] = {}

    for status in ENTITY_RESOLVED_STATUSES:
        offset = 0
        while True:
            result = await signal_repo.list_signals(
                SignalFilters(status=status, limit=page_size, offset=offset)
            )
            if not result.items:
                break

            for signal in result.items:
                if not signal.entity_ids:
                    continue
                entities = await entity_repo.get_by_ids(signal.entity_ids)
                pairs.append((signal, entities))
                for entity in entities:
                    if entity.id:
                        all_entities_by_id[entity.id] = entity

            if offset + page_size >= result.total:
                break
            offset += page_size

    return pairs, list(all_entities_by_id.values())


async def _run(output_path: Path, mention_threshold: int) -> None:
    settings = Settings()
    driver = create_async_driver(settings.neo4j)

    try:
        signal_repo = Neo4jSignalRepository(driver)
        entity_repo = Neo4jEntityRepository(driver)

        print("Fetching signals and entities...")
        pairs, all_entities = await _fetch_signals_with_entities(
            signal_repo, entity_repo
        )
        print(f"Loaded {len(pairs)} signal-entity groups, {len(all_entities)} unique entities")

        matches = build_entity_signal_matches(pairs)
        summary = summarize_audit(
            matches, all_entities, mention_count_threshold=mention_threshold
        )

        rows = format_matches_as_csv_rows(matches)
        with open(output_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerows(rows)
        print(f"CSV written to {output_path}")

        print("\n--- Entity Grounding Audit ---")
        print(f"Total entity-signal pairs: {summary.total_pairs}")
        print(f"  Exact:             {summary.exact_count}")
        print(f"  Surname fallback:  {summary.surname_fallback_count}")
        print(f"  No match:          {summary.no_match_count}")
        print(f"  Grounded:          {summary.grounded_percentage}%")

        if summary.entities_with_no_match:
            print(f"\nEntities with NO_MATCH ({len(summary.entities_with_no_match)}):")
            for name in summary.entities_with_no_match[:20]:
                print(f"  - {name}")
            if len(summary.entities_with_no_match) > 20:
                print(f"  ... and {len(summary.entities_with_no_match) - 20} more (see CSV)")

        if summary.high_mention_entities_with_gaps:
            print("\nHigh-mention entities with grounding gaps:")
            for gap in summary.high_mention_entities_with_gaps[:20]:
                print(
                    f"  {gap.entity_name} ({gap.entity_type}): "
                    f"mention_count={gap.mention_count}, "
                    f"grounded in {gap.grounded_signals}/{gap.total_signals} signals"
                )
    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Audit entity grounding across the signal corpus"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("entity_audit.csv"),
        help="Output CSV path (default: entity_audit.csv)",
    )
    parser.add_argument(
        "--mention-threshold",
        type=int,
        default=3,
        help="Minimum mention_count for high-mention gap analysis (default: 3)",
    )
    args = parser.parse_args()
    asyncio.run(_run(args.output, args.mention_threshold))


if __name__ == "__main__":
    main()
