#!/usr/bin/env python3
"""Wipe all signals/entities/relationships and reprocess URLs from scratch.

Usage:
    uv run python -m scripts.reprocess_all
    uv run python -m scripts.reprocess_all --urls URL1 URL2 ...
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
from pathlib import Path
from urllib.parse import urlparse

from src.config.settings import Settings
from src.fetcher.web_extractor_fetcher import WebExtractorContentFetcher
from src.llm.client import LiteLLMClient
from src.llm.entity_extractor import LLMEntityExtractor
from src.llm.relationship_extractor import LLMRelationshipExtractor
from src.models.entity import find_missing_relationship_entity_ids
from src.models.signal import ACTIONABLE_STATUSES, ProcessingStatus, Signal
from src.pipeline.content_fetching.service import ContentFetchingService
from src.pipeline.entities.embedding import LiteLLMEmbeddingService
from src.pipeline.entities.service import EntityExtractionService
from src.pipeline.graph.critic import RelationshipCritic
from src.pipeline.graph.service import GraphLinkingService
from src.pipeline.implications.service import ImplicationsEnrichmentService
from src.pipeline.structuring.service import StructuringService
from src.repositories.neo4j.dead_letter_repo import Neo4jDeadLetterRepository
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository
from src.repositories.neo4j.schema import ensure_schema
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.worker.main import create_pipeline_dispatcher

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "e2e-output" / "review"

PIPELINE_STAGES = [
    ProcessingStatus.PENDING,
    ProcessingStatus.EXTRACTED,
    ProcessingStatus.STRUCTURED,
    ProcessingStatus.ENTITIES_RESOLVED,
    ProcessingStatus.GRAPH_LINKED,
    ProcessingStatus.IMPLICATIONS_ENRICHED,
]


def _content_fingerprint(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def _extract_domain(url: str) -> str:
    parsed = urlparse(url)
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


async def _fetch_existing_urls(session) -> list[str]:
    result = await session.run(
        "MATCH (s:Signal) RETURN s.url AS url ORDER BY s.url"
    )
    return [record["url"] async for record in result]


async def _wipe_all(session) -> dict[str, int]:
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

    return {
        "signals": signal_count,
        "entities": entity_count,
        "relationships": rel_count,
    }


async def _process_url(
    url: str,
    label: str,
    signal_repo: Neo4jSignalRepository,
    entity_repo: Neo4jEntityRepository,
    relationship_repo: Neo4jRelationshipRepository,
    dispatcher,
) -> str | None:
    domain = _extract_domain(url)
    fingerprint = _content_fingerprint(url)

    signal = Signal(
        url=url,
        domain=domain,
        raw_markdown="",
        raw_word_count=0,
        raw_token_count=0,
        content_fingerprint=fingerprint,
        processing_status=ProcessingStatus.PENDING,
    )

    signal_id = await signal_repo.create(signal)
    signal.id = signal_id
    print(f"\n{'=' * 70}")
    print(f"[{label}] Processing: {url}")
    print(f"  Signal ID: {signal_id}")

    for _stage in PIPELINE_STAGES:
        current = await signal_repo.get_by_id(signal_id)
        if current is None:
            print(f"  ERROR: Signal {signal_id} not found")
            return None

        if current.processing_status not in ACTIONABLE_STATUSES:
            print(f"  Non-actionable state: {current.processing_status.value}")
            break

        print(f"  Stage: {current.processing_status.value} ...", end=" ", flush=True)
        should_halt = await dispatcher.dispatch(current)

        if should_halt:
            print("AUTH ERROR — halting reprocess")
            return None

        refreshed = await signal_repo.get_by_id(signal_id)
        if refreshed is None:
            print("ERROR: lost signal")
            return None

        if refreshed.processing_status == ProcessingStatus.FAILED:
            print(
                f"FAILED at {refreshed.failure_stage}: {refreshed.failure_message}"
            )
            return None

        print(f"-> {refreshed.processing_status.value}")

    final = await signal_repo.get_by_id(signal_id)
    if final and final.processing_status == ProcessingStatus.COMPLETED:
        print(f"  Complete! Card title: {final.card.title if final.card else 'N/A'}")
    return signal_id


async def _run(urls: list[str] | None, append: bool = False) -> None:
    settings = Settings()
    driver = create_async_driver(settings.neo4j)

    try:
        print("Ensuring Neo4j schema (indexes + constraints)...")
        await ensure_schema(driver)

        async with driver.session() as session:
            if urls is None:
                print("Fetching existing signal URLs...")
                urls = await _fetch_existing_urls(session)
                if not urls:
                    print("No existing signals found. Nothing to reprocess.")
                    return
                print(f"Found {len(urls)} signals:")
                for u in urls:
                    print(f"  {u}")

            if not append:
                print("\nWiping all data from Neo4j...")
                counts = await _wipe_all(session)
                print(
                    f"  Deleted: {counts['signals']} signals, "
                    f"{counts['entities']} entities, "
                    f"{counts['relationships']} relationships"
                )
            else:
                print(f"\nAppending {len(urls)} new URLs (keeping existing data)")

        signal_repo = Neo4jSignalRepository(driver)
        entity_repo = Neo4jEntityRepository(driver)
        relationship_repo = Neo4jRelationshipRepository(driver)
        dead_letter_repo = Neo4jDeadLetterRepository(driver)

        llm_client = LiteLLMClient(settings.llm)
        entity_extractor = LLMEntityExtractor(
            llm_client=llm_client, model=settings.llm.default_model
        )
        relationship_extractor = LLMRelationshipExtractor(
            llm_client=llm_client, model=settings.llm.relationship_model
        )

        embedding_service = LiteLLMEmbeddingService()
        relationship_critic = RelationshipCritic(
            llm_client=llm_client, model=settings.llm.default_model
        )

        content_fetcher = WebExtractorContentFetcher()
        content_fetching_service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=content_fetcher,
        )
        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )
        entity_service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=entity_extractor,
            embedding_service=embedding_service,
            entity_similarity_threshold=settings.pipeline.entity_similarity_threshold,
        )
        graph_service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=relationship_extractor,
            relationship_critic=relationship_critic,
        )
        implications_service = ImplicationsEnrichmentService(
            signal_repo=signal_repo,
            llm_client=llm_client,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            model=settings.llm.implications_model,
        )

        dispatcher = create_pipeline_dispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            content_fetching_service=content_fetching_service,
            structuring_service=structuring_service,
            entity_service=entity_service,
            graph_service=graph_service,
            implications_service=implications_service,
        )

        processed_ids: list[str] = []
        for i, url in enumerate(urls, 1):
            label = f"{i}/{len(urls)}"
            signal_id = await _process_url(
                url, label, signal_repo, entity_repo, relationship_repo, dispatcher
            )
            if signal_id:
                processed_ids.append(signal_id)

        print(f"\n{'=' * 70}")
        print(f"Reprocessing complete: {len(processed_ids)}/{len(urls)} succeeded")

        if processed_ids:
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            print(f"\nRendering HTML cards to {OUTPUT_DIR}/")

            for signal_id in processed_ids:
                final = await signal_repo.get_by_id(signal_id)
                if final is None or final.card is None:
                    continue

                entities = []
                if final.entity_ids:
                    entities = await entity_repo.get_by_ids(final.entity_ids)
                entity_id_to_name = {e.id: e.name for e in entities if e.id}
                relationships = await relationship_repo.find_by_signal(signal_id)

                missing_ids = find_missing_relationship_entity_ids(
                    entity_id_to_name, relationships
                )
                if missing_ids:
                    missing_entities = await entity_repo.get_by_ids(missing_ids)
                    for e in missing_entities:
                        if e.id:
                            entity_id_to_name[e.id] = e.name

                from tests.e2e.test_url_pipeline import _generate_card_html
                html = _generate_card_html(
                    final, entities, relationships, entity_id_to_name
                )
                safe_domain = _extract_domain(final.url).replace(".", "-")
                html_path = OUTPUT_DIR / f"card-{safe_domain}-{signal_id[:8]}.html"
                html_path.write_text(html)
                print(f"  {html_path.name}")

            print(f"\nOpen cards: open {OUTPUT_DIR}/*.html")

    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Wipe Neo4j and reprocess all signals from scratch"
    )
    parser.add_argument(
        "--urls",
        nargs="+",
        default=None,
        help="URLs to process (default: re-ingest existing signal URLs)",
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Add new URLs without wiping existing data",
    )
    args = parser.parse_args()
    asyncio.run(_run(args.urls, append=args.append))


if __name__ == "__main__":
    main()
