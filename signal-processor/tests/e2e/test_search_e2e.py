from __future__ import annotations

import pytest

from src.config.settings import Settings
from src.fetcher.web_extractor_fetcher import WebExtractorContentFetcher
from src.llm.client import LiteLLMClient
from src.llm.relationship_extractor import LLMRelationshipExtractor
from src.models.signal import ProcessingStatus, Signal
from src.pipeline.content_fetching.service import ContentFetchingService
from src.pipeline.entities.service import EntityExtractionService
from src.pipeline.graph.service import GraphLinkingService
from src.pipeline.image_generation.generator import GeminiImageGenerator
from src.pipeline.image_generation.service import ImageGenerationService
from src.pipeline.implications.service import ImplicationsEnrichmentService
from src.pipeline.structuring.service import StructuringService
from src.repositories.neo4j.dead_letter_repo import Neo4jDeadLetterRepository
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository
from src.repositories.neo4j.schema import ensure_schema
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.worker.dispatcher import PipelineDispatcher
from src.worker.main import _build_entity_extractor, create_pipeline_dispatcher
from tests.e2e.helpers import (
    backfill_signal_search_fields,
    content_fingerprint,
    extract_domain,
)

SEARCH_TEST_URLS = [
    (
        "ai_deepmind",
        "https://www.theverge.com/2024/1/4/24025270/google-ai-deepmind-alphageometry-math-olympiad",
    ),
    (
        "ai_openai",
        "https://techcrunch.com/2025/01/15/openai-launches-operator-an-ai-agent-that-can-do-tasks-for-you/",
    ),
]


_content_fingerprint = content_fingerprint
_extract_domain = extract_domain


async def _process_url_for_search(
    url: str,
    label: str,
    signal_repo: Neo4jSignalRepository,
    dispatcher: PipelineDispatcher,
) -> tuple[str, bool]:
    """Process a URL through the pipeline. Returns (signal_id, success).

    If the URL already exists in the DB (e.g., from a prior batch reprocess),
    reuses the existing signal instead of creating a duplicate.
    Always returns the signal_id so it can be cleaned up, even on failure.
    """
    existing = await signal_repo.get_by_url(url)
    if existing and existing.id:
        print(f"\n  [{label}] Reusing existing signal for: {url}")
        print(f"    Signal ID: {existing.id} (status: {existing.processing_status.value})")
        is_complete = existing.processing_status == ProcessingStatus.COMPLETED
        return existing.id, is_complete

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
    print(f"\n  [{label}] Processing: {url}")
    print(f"    Signal ID: {signal_id}")

    stages = [
        ProcessingStatus.PENDING,
        ProcessingStatus.EXTRACTED,
        ProcessingStatus.STRUCTURED,
        ProcessingStatus.ENTITIES_RESOLVED,
        ProcessingStatus.GRAPH_LINKED,
        ProcessingStatus.IMPLICATIONS_ENRICHED,
    ]

    for _stage in stages:
        claimed = await signal_repo.claim_next_actionable("e2e-search-test")
        if claimed is None:
            break

        print(f"    Stage: {claimed.processing_status.value} ...", end=" ", flush=True)
        await dispatcher.dispatch(claimed)

        refreshed = await signal_repo.get_by_id(signal_id)
        if refreshed is None:
            print("ERROR: lost signal")
            return signal_id, False

        if refreshed.processing_status == ProcessingStatus.FAILED:
            print(
                f"FAILED at {refreshed.failure_stage}: {refreshed.failure_message}"
            )
            return signal_id, False

        print(f"-> {refreshed.processing_status.value}")

    final = await signal_repo.get_by_id(signal_id)
    if final and final.processing_status == ProcessingStatus.COMPLETED:
        print(f"    Complete! Card: {final.card.title if final.card else 'N/A'}")
        return signal_id, True
    return signal_id, False


@pytest.mark.e2e
async def test_search_and_traversal_after_pipeline(
    e2e_settings: Settings,
    e2e_cleanup: bool,
) -> None:
    """Process two AI-related URLs through the full pipeline, then verify:

    1. Search by card title returns each signal
    2. Denormalized fields are populated on Neo4j nodes
    3. MENTIONS edges exist for signals with entities
    4. find_signals_by_entity returns correct signals
    5. find_related_signals finds overlap when signals share entities
    """
    from pathlib import Path

    from neo4j import AsyncGraphDatabase

    driver = AsyncGraphDatabase.driver(
        e2e_settings.neo4j.uri,
        auth=(e2e_settings.neo4j.user, e2e_settings.neo4j.password),
    )

    try:
        await driver.verify_connectivity()
    except Exception:
        pytest.skip("Neo4j not available")

    processed_signal_ids: list[str] = []
    all_signal_ids: list[str] = []
    all_entity_ids: list[str] = []

    try:
        print("\n=== E2E Search & Traversal Test ===")
        await ensure_schema(driver)

        signal_repo = Neo4jSignalRepository(driver)
        entity_repo = Neo4jEntityRepository(driver)
        relationship_repo = Neo4jRelationshipRepository(driver)
        dead_letter_repo = Neo4jDeadLetterRepository(driver)

        llm_client = LiteLLMClient(e2e_settings.llm)
        entity_extractor = _build_entity_extractor(e2e_settings, llm_client)
        relationship_extractor = LLMRelationshipExtractor(
            llm_client=llm_client, model=e2e_settings.llm.relationship_model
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
        )
        graph_service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=relationship_extractor,
        )
        implications_service = ImplicationsEnrichmentService(
            signal_repo=signal_repo,
            llm_client=llm_client,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            model=e2e_settings.llm.implications_model,
        )

        image_generator = GeminiImageGenerator(
            api_key=e2e_settings.llm.google_api_key,
            model=e2e_settings.image_generation.model,
        )
        image_generation_service = ImageGenerationService(
            signal_repo=signal_repo,
            image_generator=image_generator,
            output_dir=Path(e2e_settings.image_generation.output_dir),
        )

        dispatcher = create_pipeline_dispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            content_fetching_service=content_fetching_service,
            structuring_service=structuring_service,
            entity_service=entity_service,
            graph_service=graph_service,
            implications_service=implications_service,
            image_generation_service=image_generation_service,
        )

        # --- Phase 1: Process both URLs through the full pipeline ---
        print("\n--- Phase 1: Processing URLs ---")
        failed_urls: list[str] = []
        for label, url in SEARCH_TEST_URLS:
            signal_id, success = await _process_url_for_search(
                url, label, signal_repo, dispatcher
            )
            all_signal_ids.append(signal_id)
            if success:
                processed_signal_ids.append(signal_id)
            else:
                failed_urls.append(url)

        if failed_urls:
            print(f"\n  WARNING: {len(failed_urls)} URL(s) failed to process:")
            for u in failed_urls:
                print(f"    - {u}")

        assert len(processed_signal_ids) >= 1, (
            f"Expected at least 1 URL to process, all {len(SEARCH_TEST_URLS)} failed"
        )

        # Collect entity IDs for cleanup
        for sid in processed_signal_ids:
            s = await signal_repo.get_by_id(sid)
            if s and s.entity_ids:
                all_entity_ids.extend(s.entity_ids)

        # --- Phase 2: Backfill denormalized fields and verify ---
        print("\n--- Phase 2: Backfilling and verifying denormalized fields ---")
        for sid in processed_signal_ids:
            s = await signal_repo.get_by_id(sid)
            assert s is not None, f"Signal {sid} not found"
            await backfill_signal_search_fields(
                s, signal_repo, entity_repo, relationship_repo
            )

        for sid in processed_signal_ids:
            async with driver.session() as session:
                result = await session.run(
                    "MATCH (s:Signal {id: $id}) RETURN s", {"id": sid}
                )
                record = await result.single()
                assert record is not None, f"Signal {sid} not found in Neo4j"
                node = record["s"]

                assert node.get("card_title") is not None, (
                    f"Signal {sid} missing card_title"
                )
                assert len(node["card_title"]) > 0, (
                    f"Signal {sid} has empty card_title"
                )
                assert node.get("card_description") is not None, (
                    f"Signal {sid} missing card_description"
                )
                assert node.get("card_topics") is not None, (
                    f"Signal {sid} missing card_topics"
                )
                assert node.get("card_implications") is not None, (
                    f"Signal {sid} missing card_implications"
                )
                assert node.get("card_entity_names") is not None, (
                    f"Signal {sid} missing card_entity_names"
                )
                assert node.get("card_relationships") is not None, (
                    f"Signal {sid} missing card_relationships"
                )
                print(f"  Signal {sid[:8]}: card_title='{node['card_title'][:50]}...'")

        # --- Phase 3: Verify search by card title ---
        print("\n--- Phase 3: Verifying full-text search ---")
        for sid in processed_signal_ids:
            s = await signal_repo.get_by_id(sid)
            assert s is not None and s.card is not None

            title_word = s.card.title.split()[0]
            search_result = await signal_repo.search(title_word)
            matching_ids = [item.id for item in search_result.items]
            assert sid in matching_ids, (
                f"Signal {sid[:8]} not found when searching for '{title_word}'"
            )
            print(
                f"  Search '{title_word}' -> found signal {sid[:8]} "
                f"(total: {search_result.total})"
            )

        # --- Phase 4: Verify MENTIONS edges and entity search ---
        print("\n--- Phase 4: Verifying MENTIONS edges and entity search ---")
        signals_with_entities: list[tuple[str, list[str]]] = []
        for sid in processed_signal_ids:
            s = await signal_repo.get_by_id(sid)
            if not s or not s.entity_ids:
                print(f"  Signal {sid[:8]}: no entities extracted, skipping")
                continue

            async with driver.session() as session:
                edges_result = await session.run(
                    """
                    MATCH (s:Signal {id: $id})-[:MENTIONS]->(e:Entity)
                    RETURN count(e) AS cnt
                    """,
                    {"id": sid},
                )
                rec = await edges_result.single()
                assert rec is not None
                edge_count = rec["cnt"]
                assert edge_count >= 1, (
                    f"Signal {sid[:8]} has entities but no MENTIONS edges"
                )
                print(f"  Signal {sid[:8]}: {edge_count} MENTIONS edges")

            signals_with_entities.append((sid, s.entity_ids))

            entity_id = s.entity_ids[0]
            by_entity_result = await signal_repo.find_signals_by_entity(entity_id)
            by_entity_ids = [item.id for item in by_entity_result.items]
            assert sid in by_entity_ids, (
                f"Signal {sid[:8]} not found via find_signals_by_entity({entity_id[:8]})"
            )
            print(
                f"  find_signals_by_entity({entity_id[:8]}...) -> "
                f"found signal {sid[:8]} (total: {by_entity_result.total})"
            )

        # --- Phase 5: Verify entity name search ---
        print("\n--- Phase 5: Verifying search by entity names ---")
        for sid, _entity_ids in signals_with_entities:
            async with driver.session() as session:
                result = await session.run(
                    "MATCH (s:Signal {id: $id}) RETURN s.card_entity_names AS names",
                    {"id": sid},
                )
                record = await result.single()
                entity_names_str = record["names"] if record else None

            if entity_names_str:
                first_entity_name = entity_names_str.split()[0]
                entity_search = await signal_repo.search(first_entity_name)
                entity_match_ids = [item.id for item in entity_search.items]
                assert sid in entity_match_ids, (
                    f"Signal {sid[:8]} not found when searching "
                    f"for entity name '{first_entity_name}'"
                )
                print(
                    f"  Search '{first_entity_name}' -> found signal {sid[:8]} "
                    f"(total: {entity_search.total})"
                )

        # --- Phase 6: Verify related signals via shared entities ---
        print("\n--- Phase 6: Verifying related signals (shared entities) ---")
        if len(signals_with_entities) >= 2:
            sid_a, eids_a = signals_with_entities[0]
            sid_b, eids_b = signals_with_entities[1]
            shared_entities = set(eids_a) & set(eids_b)

            if shared_entities:
                related_from_a = await signal_repo.find_related_signals(sid_a)
                related_ids_from_a = [s.id for s in related_from_a]

                related_from_b = await signal_repo.find_related_signals(sid_b)
                related_ids_from_b = [s.id for s in related_from_b]

                assert sid_b in related_ids_from_a, (
                    f"Signal {sid_b[:8]} not in related signals of {sid_a[:8]} "
                    f"(shared entities: {len(shared_entities)})"
                )
                assert sid_a in related_ids_from_b, (
                    f"Signal {sid_a[:8]} not in related signals of {sid_b[:8]} "
                    f"(shared entities: {len(shared_entities)})"
                )
                print(
                    f"  Signals {sid_a[:8]} and {sid_b[:8]} are mutually related "
                    f"({len(shared_entities)} shared entities)"
                )
            else:
                print(
                    f"  Signals {sid_a[:8]} and {sid_b[:8]} share no entities — "
                    f"skipping related signals assertion"
                )
                related_from_a = await signal_repo.find_related_signals(sid_a)
                related_ids_from_a = [s.id for s in related_from_a]
                assert sid_a not in related_ids_from_a, (
                    "Source signal should never appear in its own related list"
                )
                print(f"  Verified {sid_a[:8]} is not in its own related list")
        else:
            print("  Fewer than 2 signals with entities — skipping related test")

        # --- Phase 7: Verify relationship text search ---
        print("\n--- Phase 7: Verifying relationship text search ---")
        for sid in processed_signal_ids:
            async with driver.session() as session:
                result = await session.run(
                    "MATCH (s:Signal {id: $id}) RETURN s.card_relationships AS rels",
                    {"id": sid},
                )
                record = await result.single()
                rel_text = record["rels"] if record else None

            if rel_text and len(rel_text) > 0:
                first_word = rel_text.split()[0]
                rel_search = await signal_repo.search(first_word)
                rel_match_ids = [item.id for item in rel_search.items]
                assert sid in rel_match_ids, (
                    f"Signal {sid[:8]} not found when searching "
                    f"for relationship text '{first_word}'"
                )
                print(
                    f"  Search '{first_word}' (from relationship text) -> "
                    f"found signal {sid[:8]}"
                )
            else:
                print(f"  Signal {sid[:8]}: no relationship text to search")

        print("\n=== E2E Search & Traversal Test PASSED ===")

    finally:
        if e2e_cleanup:
            async with driver.session() as session:
                for sid in all_signal_ids:
                    await session.run(
                        "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": sid}
                    )
                for eid in all_entity_ids:
                    await session.run(
                        "MATCH (e:Entity {id: $id}) DETACH DELETE e", {"id": eid}
                    )
        await driver.close()
