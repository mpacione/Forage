#!/usr/bin/env python3
"""Backfill denormalized search fields and MENTIONS edges for existing signals.

Populates:
  - card_title, card_description, card_implications, card_topics (via save_card)
  - card_entity_names + MENTIONS edges (via save_entity_ids with entity_names)
  - card_relationships (via save_relationship_text)

Usage:
    uv run python -m scripts.backfill_search_fields
"""
from __future__ import annotations

import asyncio

import structlog

from src.config.settings import Settings
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository
from src.repositories.neo4j.schema import ensure_schema
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.repositories.protocols import (
    EntityRepository,
    RelationshipRepository,
    SignalFilters,
    SignalRepository,
)

logger = structlog.get_logger()

BATCH_SIZE = 50


async def backfill_search_fields(
    signal_repo: SignalRepository,
    entity_repo: EntityRepository,
    relationship_repo: RelationshipRepository,
) -> int:
    backfilled = 0
    offset = 0

    while True:
        page = await signal_repo.list_signals(
            SignalFilters(limit=BATCH_SIZE, offset=offset)
        )
        if not page.items:
            break

        for signal in page.items:
            signal_id = signal.id or ""

            if signal.card is not None:
                await signal_repo.save_card(signal_id, signal.card)

            if signal.entity_ids:
                entities = await entity_repo.get_by_ids(signal.entity_ids)
                names = [e.name for e in entities]
                await signal_repo.save_entity_ids(
                    signal_id, signal.entity_ids, entity_names=names
                )

                id_to_name = {e.id: e.name for e in entities if e.id}
                relationships = await relationship_repo.find_by_signal(signal_id)
                descriptions = []
                for rel in relationships:
                    src = id_to_name.get(rel.source_entity_id, "")
                    tgt = id_to_name.get(rel.target_entity_id, "")
                    if src and tgt:
                        descriptions.append(
                            f"{src} {rel.relationship_type} {tgt}"
                        )
                if descriptions:
                    await signal_repo.save_relationship_text(
                        signal_id, ", ".join(descriptions)
                    )

            backfilled += 1
            logger.info(
                "backfill_signal_complete",
                signal_id=signal_id,
                backfilled=backfilled,
            )

        offset += BATCH_SIZE
        if offset >= page.total:
            break

    return backfilled


async def main() -> None:
    settings = Settings()
    driver = create_async_driver(settings.neo4j_uri, settings.neo4j_password)

    try:
        await ensure_schema(driver)
        signal_repo = Neo4jSignalRepository(driver)
        entity_repo = Neo4jEntityRepository(driver)
        relationship_repo = Neo4jRelationshipRepository(driver)

        count = await backfill_search_fields(
            signal_repo, entity_repo, relationship_repo
        )
        logger.info("backfill_complete", total_backfilled=count)
    finally:
        await driver.close()


if __name__ == "__main__":
    asyncio.run(main())
