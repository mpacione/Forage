"""Standalone script to wipe all data from Neo4j.

Requires explicit confirmation to prevent accidental data loss.

Usage:
    uv run python -m scripts.wipe_database

Backup strategies before wiping:
    - Self-hosted Neo4j: neo4j-admin database dump neo4j --to-path=/backup/
    - APOC export: CALL apoc.export.cypher.all('backup.cypher', {})
    - The script prints pre-wipe counts as a checkpoint before deletion
"""

from __future__ import annotations

import asyncio
import sys

CONFIRMATION_PHRASE = "yes, delete everything"


def confirm_wipe(counts: dict[str, int], user_input: str) -> bool:
    return user_input.strip().lower() == CONFIRMATION_PHRASE


async def count_database_contents(session) -> dict[str, int]:
    signal_result = await session.run("MATCH (s:Signal) RETURN count(s) AS count")
    signal_count = (await signal_result.single())["count"]

    entity_result = await session.run("MATCH (e:Entity) RETURN count(e) AS count")
    entity_count = (await entity_result.single())["count"]

    rel_result = await session.run(
        "MATCH ()-[r:RELATES_TO]->() RETURN count(r) AS count"
    )
    rel_count = (await rel_result.single())["count"]

    dl_result = await session.run("MATCH (d:DeadLetter) RETURN count(d) AS count")
    dl_count = (await dl_result.single())["count"]

    return {
        "signals": signal_count,
        "entities": entity_count,
        "relationships": rel_count,
        "dead_letters": dl_count,
    }


async def wipe_all_data(session) -> dict[str, int]:
    rel_result = await session.run(
        "MATCH ()-[r:RELATES_TO]->() DELETE r RETURN count(r) AS count"
    )
    rel_count = (await rel_result.single())["count"]

    entity_result = await session.run(
        "MATCH (e:Entity) DETACH DELETE e RETURN count(e) AS count"
    )
    entity_count = (await entity_result.single())["count"]

    signal_result = await session.run(
        "MATCH (s:Signal) DETACH DELETE s RETURN count(s) AS count"
    )
    signal_count = (await signal_result.single())["count"]

    dl_result = await session.run(
        "MATCH (d:DeadLetter) DETACH DELETE d RETURN count(d) AS count"
    )
    dl_count = (await dl_result.single())["count"]

    return {
        "signals": signal_count,
        "entities": entity_count,
        "relationships": rel_count,
        "dead_letters": dl_count,
    }


async def main() -> None:
    from neo4j import AsyncGraphDatabase

    from src.config.settings import Neo4jSettings

    settings = Neo4jSettings()
    driver = AsyncGraphDatabase.driver(
        settings.uri,
        auth=(settings.user, settings.password),
    )

    try:
        await driver.verify_connectivity()
    except Exception as exc:
        print(f"Cannot connect to Neo4j at {settings.uri}: {exc}")
        sys.exit(1)

    async with driver.session() as session:
        counts = await count_database_contents(session)

    print("\n=== Neo4j Database Contents ===")
    print(f"  Signals:       {counts['signals']}")
    print(f"  Entities:      {counts['entities']}")
    print(f"  Relationships: {counts['relationships']}")
    print(f"  Dead Letters:  {counts['dead_letters']}")

    total = sum(counts.values())
    if total == 0:
        print("\nDatabase is already empty. Nothing to wipe.")
        await driver.close()
        return

    print(f"\n⚠️  This will permanently delete ALL {total} records.")
    print(f'    Type exactly: "{CONFIRMATION_PHRASE}"')
    print()

    user_input = input("Confirm: ")

    if not confirm_wipe(counts, user_input):
        print("\nAborted. No data was deleted.")
        await driver.close()
        return

    async with driver.session() as session:
        deleted = await wipe_all_data(session)

    print("\n=== Wipe Complete ===")
    print(f"  Deleted {deleted['signals']} signals")
    print(f"  Deleted {deleted['entities']} entities")
    print(f"  Deleted {deleted['relationships']} relationships")
    print(f"  Deleted {deleted['dead_letters']} dead letters")

    await driver.close()


if __name__ == "__main__":
    asyncio.run(main())
