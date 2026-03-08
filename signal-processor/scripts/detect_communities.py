#!/usr/bin/env python3
"""Detect communities in the entity graph using Neo4j GDS Leiden algorithm."""
from __future__ import annotations

import argparse
import asyncio
import csv
from pathlib import Path

from src.batch.community_detection import (
    CommunityDetectionResult,
    build_communities_from_leiden_results,
    build_entity_to_community_map,
    derive_signal_community_memberships,
    format_communities_as_csv_rows,
    summarize_community_detection,
)
from src.batch.gds_community_service import (
    check_gds_available,
    drop_graph,
    project_entity_graph,
    run_leiden,
    write_community_ids_to_entities,
)
from src.config.settings import Settings
from src.models.signal import Signal
from src.repositories.neo4j.community_repo import Neo4jCommunityRepository
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.repositories.protocols import SignalFilters

GRAPH_NAME = "entity-community-graph"

COMPLETED_STATUSES = [
    "entities_resolved",
    "graph_linking",
    "graph_linked",
    "implications_enriching",
    "implications_enriched",
    "image_generating",
    "completed",
]


async def _fetch_signals(
    signal_repo: Neo4jSignalRepository,
) -> list[Signal]:
    page_size = 100
    all_signals: list[Signal] = []

    for status in COMPLETED_STATUSES:
        offset = 0
        while True:
            result = await signal_repo.list_signals(
                SignalFilters(status=status, limit=page_size, offset=offset)
            )
            if not result.items:
                break
            all_signals.extend(result.items)
            if offset + page_size >= result.total:
                break
            offset += page_size

    return all_signals


async def _fetch_entity_names(driver) -> dict[str, str]:
    query = "MATCH (e:Entity) RETURN e.id AS id, e.name AS name"
    entity_names: dict[str, str] = {}
    async with driver.session() as session:
        result = await session.run(query)
        async for record in result:
            entity_names[record["id"]] = record["name"]
    return entity_names


async def _run(
    resolution: float,
    max_levels: int,
    min_community_size: int,
    output: Path | None,
    persist: bool,
    quiet: bool,
) -> None:
    settings = Settings()
    driver = create_async_driver(settings.neo4j)

    try:
        if not await check_gds_available(driver):
            print("ERROR: Neo4j GDS plugin is not available.")
            print("Add 'graph-data-science' to NEO4J_PLUGINS in docker-compose.yml")
            return

        if not quiet:
            print("Projecting entity graph...")
        node_count, rel_count = await project_entity_graph(driver, GRAPH_NAME)
        if not quiet:
            print(f"Projected {node_count} nodes, {rel_count} relationships")

        if node_count == 0:
            if not quiet:
                print("No entities found. Nothing to cluster.")
            await drop_graph(driver, GRAPH_NAME)
            return

        if not quiet:
            print(f"Running Leiden (resolution={resolution}, max_levels={max_levels})...")
        assignments = await run_leiden(
            driver, GRAPH_NAME, resolution=resolution, max_levels=max_levels
        )

        await drop_graph(driver, GRAPH_NAME)

        if not quiet:
            print(f"Got {len(assignments)} entity assignments")

        entity_names = await _fetch_entity_names(driver)

        communities = build_communities_from_leiden_results(
            assignments, entity_names, min_community_size=min_community_size
        )

        entity_to_community = build_entity_to_community_map(communities)

        detection_result = CommunityDetectionResult(
            communities=communities,
            entity_to_community=entity_to_community,
            total_entities=len(assignments),
            total_communities=len(communities),
            levels=len({c.level for c in communities}) if communities else 0,
        )

        if not quiet:
            summary = summarize_community_detection(detection_result)
            print(f"\n--- Community Detection Summary ---")
            print(f"Total entities:      {summary.total_entities}")
            print(f"Total communities:   {summary.total_communities}")
            print(f"Levels:              {summary.levels}")
            print(f"Avg community size:  {summary.avg_community_size:.1f}")
            print(f"Max community size:  {summary.max_community_size}")
            print(f"Min community size:  {summary.min_community_size}")

            if summary.communities_by_level:
                print(f"\nCommunities by level:")
                for level, count in sorted(summary.communities_by_level.items()):
                    print(f"  Level {level}: {count} communities")

            print(f"\nTop communities:")
            for c in sorted(communities, key=lambda c: -c.entity_count)[:10]:
                print(f"  [{c.entity_count} entities] {c.name}")

        if output is not None:
            rows = format_communities_as_csv_rows(communities)
            with open(output, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerows(rows)
            if not quiet:
                print(f"\nCSV written to {output}")

        if persist:
            if not quiet:
                print("\nPersisting to Neo4j...")

            community_repo = Neo4jCommunityRepository(driver)
            deleted = await community_repo.delete_all()
            if not quiet:
                print(f"Cleared {deleted} existing communities")

            if communities:
                ids = await community_repo.upsert_batch(communities)
                if not quiet:
                    print(f"Created {len(ids)} community nodes")

                entity_to_community = build_entity_to_community_map(communities)
                updated = await write_community_ids_to_entities(
                    driver, entity_to_community
                )
                if not quiet:
                    print(f"Updated {updated} entity nodes with community_id")

                signal_repo = Neo4jSignalRepository(driver)
                signals = await _fetch_signals(signal_repo)
                signal_memberships = derive_signal_community_memberships(
                    signals, entity_to_community
                )
                for community in communities:
                    if community.id is None:
                        continue
                    member_signals = [
                        sid for sid, cids in signal_memberships.items()
                        if community.id in cids
                    ]
                    community.member_signal_ids = member_signals

                await community_repo.upsert_batch(communities)
                if not quiet:
                    print("Updated community nodes with signal memberships")

            if not quiet:
                print("Done!")
        elif not quiet:
            print("\nDry run (use --persist to write to Neo4j)")

    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Detect communities in the entity graph using Leiden algorithm"
    )
    parser.add_argument(
        "--resolution",
        type=float,
        default=1.5,
        help="Leiden resolution parameter (default: 1.5, higher = more communities)",
    )
    parser.add_argument(
        "--max-levels",
        type=int,
        default=3,
        help="Maximum hierarchy levels (default: 3)",
    )
    parser.add_argument(
        "--min-community-size",
        type=int,
        default=3,
        help="Minimum entities per community (default: 3)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="CSV output path (optional)",
    )
    parser.add_argument(
        "--persist",
        action="store_true",
        help="Write communities to Neo4j (default: dry run)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress console output",
    )
    args = parser.parse_args()
    asyncio.run(
        _run(
            resolution=args.resolution,
            max_levels=args.max_levels,
            min_community_size=args.min_community_size,
            output=args.output,
            persist=args.persist,
            quiet=args.quiet,
        )
    )


if __name__ == "__main__":
    main()
