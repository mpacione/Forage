#!/usr/bin/env python3
"""One-time cleanup script to fix existing relationship edges in Neo4j.

Performs three operations:
1. Normalize relationship types using the canonical vocabulary
2. Attribute signal_id to edges that don't have one (best-effort)
3. Deduplicate edges with the same (source, target, type, signal_id)
"""
from __future__ import annotations

import argparse
import asyncio

from src.config.settings import Settings
from src.pipeline.graph.relationship_types import normalize_relationship_type
from src.repositories.neo4j.driver import create_async_driver


async def _normalize_relationship_types(
    session, dry_run: bool
) -> int:
    result = await session.run(
        "MATCH ()-[r:RELATES_TO]->() RETURN DISTINCT r.relationship_type AS rt"
    )
    raw_types = [record["rt"] async for record in result]

    updates = []
    for raw in raw_types:
        canonical = normalize_relationship_type(raw)
        if canonical != raw:
            updates.append((raw, canonical))

    if not updates:
        print("  No relationship types need normalization.")
        return 0

    for raw, canonical in updates:
        print(f"  {raw} -> {canonical}")
        if not dry_run:
            await session.run(
                """
                MATCH ()-[r:RELATES_TO {relationship_type: $raw}]->()
                SET r.relationship_type = $canonical
                """,
                {"raw": raw, "canonical": canonical},
            )

    return len(updates)


async def _attribute_signal_ids(
    session, dry_run: bool
) -> int:
    result = await session.run(
        """
        MATCH (source:Entity)-[r:RELATES_TO]->(target:Entity)
        WHERE r.signal_id IS NULL
        RETURN count(r) AS orphan_count
        """
    )
    record = await result.single()
    orphan_count = record["orphan_count"]

    if orphan_count == 0:
        print("  No edges missing signal_id.")
        return 0

    print(f"  {orphan_count} edges missing signal_id.")

    if not dry_run:
        await session.run(
            """
            MATCH (source:Entity)-[r:RELATES_TO]->(target:Entity)
            WHERE r.signal_id IS NULL
            WITH r, source, target
            OPTIONAL MATCH (s:Signal)
            WHERE s.entity_ids CONTAINS source.id AND s.entity_ids CONTAINS target.id
            WITH r, collect(s.id) AS candidate_signals
            WHERE size(candidate_signals) > 0
            SET r.signal_id = candidate_signals[0]
            """
        )

        result = await session.run(
            """
            MATCH ()-[r:RELATES_TO]->()
            WHERE r.signal_id IS NULL
            RETURN count(r) AS remaining
            """
        )
        remaining_record = await result.single()
        remaining = remaining_record["remaining"]
        attributed = orphan_count - remaining
        print(f"  Attributed {attributed} edges. {remaining} still unattributed.")
        return attributed

    return orphan_count


async def _deduplicate_edges(
    session, dry_run: bool
) -> int:
    result = await session.run(
        """
        MATCH (source:Entity)-[r:RELATES_TO]->(target:Entity)
        WITH source, target, r.relationship_type AS rt, r.signal_id AS sid,
             collect(r) AS edges, max(r.strength) AS max_strength
        WHERE size(edges) > 1
        RETURN count(*) AS duplicate_groups,
               sum(size(edges) - 1) AS duplicate_count
        """
    )
    record = await result.single()
    duplicate_groups = record["duplicate_groups"]
    duplicate_count = record["duplicate_count"]

    if duplicate_groups == 0:
        print("  No duplicate edges found.")
        return 0

    print(f"  {duplicate_groups} groups with {duplicate_count} total duplicates.")

    if not dry_run:
        result = await session.run(
            """
            MATCH (source:Entity)-[r:RELATES_TO]->(target:Entity)
            WITH source, target, r.relationship_type AS rt, r.signal_id AS sid,
                 collect(r) AS edges, max(r.strength) AS max_strength
            WHERE size(edges) > 1
            WITH edges, max_strength,
                 [e IN edges WHERE e.strength = max_strength][0] AS keeper
            UNWIND [e IN edges WHERE e <> keeper] AS to_delete
            DELETE to_delete
            RETURN count(to_delete) AS deleted
            """
        )
        deleted_record = await result.single()
        deleted = deleted_record["deleted"]
        print(f"  Deleted {deleted} duplicate edges.")
        return deleted

    return duplicate_count


async def _run(dry_run: bool) -> None:
    settings = Settings()
    driver = create_async_driver(settings.neo4j)

    mode = "DRY RUN" if dry_run else "LIVE"
    print(f"=== Relationship Cleanup ({mode}) ===\n")

    try:
        async with driver.session() as session:
            print("Step 1: Normalize relationship types")
            normalized = await _normalize_relationship_types(session, dry_run)
            print(f"  -> {normalized} types {'would be ' if dry_run else ''}updated\n")

            print("Step 2: Attribute signal_id to orphan edges")
            attributed = await _attribute_signal_ids(session, dry_run)
            print(f"  -> {attributed} edges {'would be ' if dry_run else ''}attributed\n")

            print("Step 3: Deduplicate edges")
            deduped = await _deduplicate_edges(session, dry_run)
            print(f"  -> {deduped} duplicates {'would be ' if dry_run else ''}removed\n")

            print("=== Summary ===")
            print(f"  Types normalized:  {normalized}")
            print(f"  IDs attributed:    {attributed}")
            print(f"  Duplicates removed: {deduped}")
            if dry_run:
                print("\n  (Dry run — no changes made. Run without --dry-run to apply.)")
    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Clean up duplicate and inconsistent relationship edges in Neo4j"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without modifying data",
    )
    args = parser.parse_args()
    asyncio.run(_run(args.dry_run))


if __name__ == "__main__":
    main()
