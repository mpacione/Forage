#!/usr/bin/env python3
"""Detect communities in the entity graph using Neo4j GDS Leiden algorithm."""
from __future__ import annotations

import argparse
import asyncio

from src.batch.community_detection import (
    build_communities_with_members,
    derive_signal_community_memberships,
)
from src.batch.gds_community_service import (
    check_gds_available,
    drop_graph,
    project_entity_graph,
    run_leiden,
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

        communities_with_members = build_communities_with_members(
            assignments, entity_names, min_community_size=min_community_size
        )

        if not quiet:
            print(f"\n--- Community Detection Summary ---")
            print(f"Total entities:      {len(assignments)}")
            print(f"Total communities:   {len(communities_with_members)}")

            for cwm in sorted(
                communities_with_members,
                key=lambda c: -c.community.entity_count,
            )[:10]:
                print(f"  [{cwm.community.entity_count} entities] {cwm.community.name}")

        if persist:
            if not quiet:
                print("\nPersisting to Neo4j...")

            community_repo = Neo4jCommunityRepository(driver)

            existing = await community_repo.get_all_with_entity_ids(0)
            from src.batch.community_detection import match_communities
            matched = match_communities(communities_with_members, existing)

            communities = [cwm.community for cwm in matched]
            ids = await community_repo.upsert_batch(communities)
            if not quiet:
                print(f"Upserted {len(ids)} community nodes")

            for cwm in matched:
                if cwm.community.id is not None:
                    await community_repo.set_entity_memberships(
                        cwm.community.id, list(cwm.entity_ids)
                    )

            entity_to_community: dict[str, str] = {}
            for cwm in matched:
                if cwm.community.id is None:
                    continue
                for entity_id in cwm.entity_ids:
                    entity_to_community[entity_id] = cwm.community.id

            signal_repo = Neo4jSignalRepository(driver)
            signals = await _fetch_signals(signal_repo)
            signal_memberships = derive_signal_community_memberships(
                signals, entity_to_community
            )

            community_to_signals: dict[str, list[str]] = {}
            for signal_id, community_ids in signal_memberships.items():
                for cid in community_ids:
                    community_to_signals.setdefault(cid, []).append(signal_id)

            for community_id, signal_ids in community_to_signals.items():
                await community_repo.set_signal_memberships(
                    community_id, signal_ids
                )

            removed = await community_repo.cleanup_empty_communities()

            if not quiet:
                print(f"Cleaned up {removed} empty communities")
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
            persist=args.persist,
            quiet=args.quiet,
        )
    )


if __name__ == "__main__":
    main()
