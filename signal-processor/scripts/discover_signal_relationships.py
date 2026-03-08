#!/usr/bin/env python3
"""Discover signal-to-signal relationships via shared entities."""
from __future__ import annotations

import argparse
import asyncio
import csv
from pathlib import Path

from src.batch.signal_relationships import (
    discover_relationships,
    format_relationships_as_csv_rows,
    group_by_signal,
    summarize_discovery,
)
from src.config.settings import Settings
from src.models.entity import Entity
from src.models.signal import Signal
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.repositories.protocols import SignalFilters

COMPLETED_STATUSES = [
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
) -> tuple[list[Signal], dict[str, Entity]]:
    page_size = 100
    all_signals: list[Signal] = []
    all_entities_by_id: dict[str, Entity] = {}

    for status in COMPLETED_STATUSES:
        offset = 0
        while True:
            result = await signal_repo.list_signals(
                SignalFilters(status=status, limit=page_size, offset=offset)
            )
            if not result.items:
                break

            for signal in result.items:
                all_signals.append(signal)
                if signal.entity_ids:
                    entities = await entity_repo.get_by_ids(signal.entity_ids)
                    for entity in entities:
                        if entity.id:
                            all_entities_by_id[entity.id] = entity

            if offset + page_size >= result.total:
                break
            offset += page_size

    return all_signals, all_entities_by_id


async def _run(
    output_path: Path,
    min_shared_entities: int,
    persist: bool,
) -> None:
    settings = Settings()
    driver = create_async_driver(settings.neo4j)

    try:
        signal_repo = Neo4jSignalRepository(driver)
        entity_repo = Neo4jEntityRepository(driver)

        print("Fetching signals and entities...")
        signals, entities_by_id = await _fetch_signals_with_entities(
            signal_repo, entity_repo
        )
        print(
            f"Loaded {len(signals)} signals, "
            f"{len(entities_by_id)} unique entities"
        )

        print("Discovering relationships...")
        relationships = discover_relationships(
            signals, entities_by_id, min_shared_entities=min_shared_entities
        )

        summary = summarize_discovery(relationships, total_signal_count=len(signals))

        rows = format_relationships_as_csv_rows(relationships)
        with open(output_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerows(rows)
        print(f"CSV written to {output_path}")

        print("\n--- Signal Relationship Discovery ---")
        print(f"Total signals:                {summary.total_signals}")
        print(f"Signals with relationships:   {summary.signals_with_relationships}")
        print(f"Total relationship pairs:     {summary.total_relationship_pairs}")
        print(
            f"Avg relationships/connected:  "
            f"{summary.avg_relationships_per_connected_signal:.1f}"
        )
        print(f"Strongest pair strength:      {summary.strongest_pair_strength:.3f}")

        if relationships:
            print("\nTop 10 strongest pairs:")
            for rel in sorted(relationships, key=lambda r: -r.strength)[:10]:
                source_signal = next(
                    (s for s in signals if s.id == rel.source_signal_id), None
                )
                source_title = (
                    source_signal.card.title
                    if source_signal and source_signal.card
                    else rel.source_signal_id
                )
                print(
                    f"  [{rel.strength:.3f}] "
                    f"{source_title} <-> {rel.target_title}"
                )
                print(f"           shared: {', '.join(rel.shared_entity_names)}")

        if persist and relationships:
            print("\nPersisting related_signals to signal cards...")
            signals_by_id = {s.id: s for s in signals if s.id is not None}
            grouped = group_by_signal(relationships, signals_by_id)

            persisted_count = 0
            for signal_id, related in grouped.items():
                signal = signals_by_id.get(signal_id)
                if signal is None or signal.card is None:
                    continue
                signal.card.related_signals = related
                await signal_repo.save_card(signal_id, signal.card)
                persisted_count += 1

            print(f"Updated {persisted_count} signal cards")

    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Discover signal-to-signal relationships via shared entities"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("signal_relationships.csv"),
        help="Output CSV path (default: signal_relationships.csv)",
    )
    parser.add_argument(
        "--min-shared-entities",
        type=int,
        default=1,
        help="Minimum shared entities to form a relationship (default: 1)",
    )
    parser.add_argument(
        "--persist",
        action="store_true",
        help="Persist related_signals to signal cards in Neo4j",
    )
    args = parser.parse_args()
    asyncio.run(_run(args.output, args.min_shared_entities, args.persist))


if __name__ == "__main__":
    main()
