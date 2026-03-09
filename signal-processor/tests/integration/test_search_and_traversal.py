from __future__ import annotations

import uuid

import pytest
from neo4j import AsyncDriver

from src.models.signal import ProcessingStatus, SignalCard
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from tests.conftest import make_entity, make_signal

pytestmark = pytest.mark.integration


def _make_card(overrides: dict | None = None) -> SignalCard:
    defaults: dict = {
        "title": "Test Signal Title",
        "description": "A description for testing search",
        "implications": "Strategic implications of this signal",
        "source_domain": "example.com",
        "source_url": "https://example.com/test",
        "topics": ["testing", "search"],
    }
    if overrides:
        defaults.update(overrides)
    return SignalCard(**defaults)


async def _cleanup(
    driver: AsyncDriver,
    signal_ids: list[str],
    entity_ids: list[str] | None = None,
) -> None:
    async with driver.session() as session:
        for sid in signal_ids:
            await session.run(
                "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": sid}
            )
        for eid in (entity_ids or []):
            await session.run(
                "MATCH (e:Entity {id: $id}) DETACH DELETE e", {"id": eid}
            )


class TestDenormalizedFieldsPersistence:
    async def test_save_card_persists_denormalized_search_fields(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURED})
        signal_id = await signal_repo.create(signal)

        try:
            card = _make_card({
                "title": "Quantum Computing Breakthrough",
                "description": "New qubit architecture achieves unprecedented stability",
                "implications": "Could accelerate drug discovery timelines",
                "topics": ["quantum_computing", "hardware"],
            })
            await signal_repo.save_card(signal_id, card)

            async with neo4j_driver.session() as session:
                result = await session.run(
                    "MATCH (s:Signal {id: $id}) RETURN s",
                    {"id": signal_id},
                )
                record = await result.single()
                assert record is not None
                node = record["s"]

                assert node["card_title"] == "Quantum Computing Breakthrough"
                assert node["card_description"] == "New qubit architecture achieves unprecedented stability"
                assert node["card_implications"] == "Could accelerate drug discovery timelines"
                assert node["card_topics"] == "quantum_computing hardware"
        finally:
            await _cleanup(neo4j_driver, [signal_id])

    async def test_save_entity_ids_persists_entity_names_and_mentions_edges(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.ENTITIES_RESOLVED})
        signal_id = await signal_repo.create(signal)

        entity_a = make_entity({"name": "OpenAI", "type": "ORGANIZATION"})
        entity_b = make_entity({"name": "GPT-5", "type": "PRODUCT"})
        entity_id_a = await entity_repo.create(entity_a)
        entity_id_b = await entity_repo.create(entity_b)

        try:
            await signal_repo.save_entity_ids(
                signal_id,
                [entity_id_a, entity_id_b],
                entity_names=["OpenAI", "GPT-5"],
            )

            async with neo4j_driver.session() as session:
                result = await session.run(
                    "MATCH (s:Signal {id: $id}) RETURN s.card_entity_names AS names",
                    {"id": signal_id},
                )
                record = await result.single()
                assert record is not None
                assert record["names"] == "OpenAI GPT-5"

                edges_result = await session.run(
                    """
                    MATCH (s:Signal {id: $id})-[:MENTIONS]->(e:Entity)
                    RETURN e.id AS entity_id
                    ORDER BY e.id
                    """,
                    {"id": signal_id},
                )
                edge_entity_ids = []
                async for rec in edges_result:
                    edge_entity_ids.append(rec["entity_id"])

                assert entity_id_a in edge_entity_ids
                assert entity_id_b in edge_entity_ids
        finally:
            await _cleanup(neo4j_driver, [signal_id], [entity_id_a, entity_id_b])

    async def test_save_relationship_text_persists_card_relationships(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.GRAPH_LINKED})
        signal_id = await signal_repo.create(signal)

        try:
            text = "OpenAI CREATED GPT-5, Sam Altman LEADS OpenAI"
            await signal_repo.save_relationship_text(signal_id, text)

            async with neo4j_driver.session() as session:
                result = await session.run(
                    "MATCH (s:Signal {id: $id}) RETURN s.card_relationships AS rels",
                    {"id": signal_id},
                )
                record = await result.single()
                assert record is not None
                assert record["rels"] == "OpenAI CREATED GPT-5, Sam Altman LEADS OpenAI"
        finally:
            await _cleanup(neo4j_driver, [signal_id])


class TestFullTextSearch:
    async def test_search_finds_signal_by_card_title(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.COMPLETED})
        signal_id = await signal_repo.create(signal)

        try:
            card = _make_card({"title": "Revolutionary Blockchain Protocol"})
            await signal_repo.save_card(signal_id, card)

            result = await signal_repo.search("blockchain")

            matching_ids = [s.id for s in result.items]
            assert signal_id in matching_ids
            assert result.total >= 1
        finally:
            await _cleanup(neo4j_driver, [signal_id])

    async def test_search_finds_signal_by_description(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.COMPLETED})
        signal_id = await signal_repo.create(signal)

        try:
            card = _make_card({
                "title": "Generic Title",
                "description": "Photosynthesis efficiency breakthroughs in agriculture",
            })
            await signal_repo.save_card(signal_id, card)

            result = await signal_repo.search("photosynthesis")

            matching_ids = [s.id for s in result.items]
            assert signal_id in matching_ids
        finally:
            await _cleanup(neo4j_driver, [signal_id])

    async def test_search_finds_signal_by_entity_names(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.COMPLETED})
        signal_id = await signal_repo.create(signal)

        entity = make_entity({"name": "Anthropic", "type": "ORGANIZATION"})
        entity_id = await entity_repo.create(entity)

        try:
            card = _make_card({"title": "AI Research Update"})
            await signal_repo.save_card(signal_id, card)
            await signal_repo.save_entity_ids(
                signal_id, [entity_id], entity_names=["Anthropic"]
            )

            result = await signal_repo.search("Anthropic")

            matching_ids = [s.id for s in result.items]
            assert signal_id in matching_ids
        finally:
            await _cleanup(neo4j_driver, [signal_id], [entity_id])

    async def test_search_finds_signal_by_relationship_text(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.COMPLETED})
        signal_id = await signal_repo.create(signal)

        try:
            card = _make_card({"title": "Corporate News"})
            await signal_repo.save_card(signal_id, card)
            await signal_repo.save_relationship_text(
                signal_id, "Tesla ACQUIRED SolarCity"
            )

            result = await signal_repo.search("SolarCity")

            matching_ids = [s.id for s in result.items]
            assert signal_id in matching_ids
        finally:
            await _cleanup(neo4j_driver, [signal_id])

    async def test_search_returns_empty_for_unmatched_query(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.COMPLETED})
        signal_id = await signal_repo.create(signal)

        try:
            card = _make_card({"title": "Something Specific"})
            await signal_repo.save_card(signal_id, card)

            result = await signal_repo.search("xyznonexistent987")

            assert result.total == 0
            assert result.items == []
        finally:
            await _cleanup(neo4j_driver, [signal_id])

    async def test_search_respects_pagination(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        unique_keyword = f"uniquekeyword{uuid.uuid4().hex[:8]}"
        signal_ids: list[str] = []

        try:
            for i in range(5):
                signal = make_signal({
                    "url": f"https://example.com/pagination-{uuid.uuid4()}",
                    "content_fingerprint": f"fp-pagination-{uuid.uuid4().hex[:8]}",
                    "processing_status": ProcessingStatus.COMPLETED,
                })
                sid = await signal_repo.create(signal)
                signal_ids.append(sid)
                card = _make_card({"title": f"{unique_keyword} article {i}"})
                await signal_repo.save_card(sid, card)

            result = await signal_repo.search(unique_keyword, limit=2, offset=0)

            assert result.limit == 2
            assert len(result.items) == 2
            assert result.total == 5

            result_page2 = await signal_repo.search(unique_keyword, limit=2, offset=2)
            assert len(result_page2.items) == 2

            all_pages = await signal_repo.search(unique_keyword, limit=20, offset=0)
            assert len(all_pages.items) == 5
        finally:
            await _cleanup(neo4j_driver, signal_ids)


class TestGraphTraversal:
    async def test_find_related_signals_via_shared_entities(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
    ) -> None:
        signal_a = make_signal({
            "url": f"https://example.com/related-a-{uuid.uuid4()}",
            "content_fingerprint": f"fp-a-{uuid.uuid4().hex[:8]}",
            "processing_status": ProcessingStatus.COMPLETED,
        })
        signal_b = make_signal({
            "url": f"https://example.com/related-b-{uuid.uuid4()}",
            "content_fingerprint": f"fp-b-{uuid.uuid4().hex[:8]}",
            "processing_status": ProcessingStatus.COMPLETED,
        })

        sid_a = await signal_repo.create(signal_a)
        sid_b = await signal_repo.create(signal_b)

        shared_entity = make_entity({"name": "SharedCorp", "type": "ORGANIZATION"})
        unique_entity = make_entity({"name": "UniqueTech", "type": "TECHNOLOGY"})
        eid_shared = await entity_repo.create(shared_entity)
        eid_unique = await entity_repo.create(unique_entity)

        try:
            await signal_repo.save_entity_ids(
                sid_a, [eid_shared, eid_unique],
                entity_names=["SharedCorp", "UniqueTech"],
            )
            await signal_repo.save_entity_ids(
                sid_b, [eid_shared],
                entity_names=["SharedCorp"],
            )

            related = await signal_repo.find_related_signals(sid_a, limit=10)

            related_ids = [s.id for s in related]
            assert sid_b in related_ids
            assert sid_a not in related_ids
        finally:
            await _cleanup(
                neo4j_driver, [sid_a, sid_b], [eid_shared, eid_unique]
            )

    async def test_find_related_returns_empty_when_no_shared_entities(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
    ) -> None:
        signal_a = make_signal({
            "url": f"https://example.com/isolated-a-{uuid.uuid4()}",
            "content_fingerprint": f"fp-iso-a-{uuid.uuid4().hex[:8]}",
            "processing_status": ProcessingStatus.COMPLETED,
        })
        signal_b = make_signal({
            "url": f"https://example.com/isolated-b-{uuid.uuid4()}",
            "content_fingerprint": f"fp-iso-b-{uuid.uuid4().hex[:8]}",
            "processing_status": ProcessingStatus.COMPLETED,
        })

        sid_a = await signal_repo.create(signal_a)
        sid_b = await signal_repo.create(signal_b)

        entity_a = make_entity({"name": "EntityA", "type": "ORGANIZATION"})
        entity_b = make_entity({"name": "EntityB", "type": "ORGANIZATION"})
        eid_a = await entity_repo.create(entity_a)
        eid_b = await entity_repo.create(entity_b)

        try:
            await signal_repo.save_entity_ids(
                sid_a, [eid_a], entity_names=["EntityA"]
            )
            await signal_repo.save_entity_ids(
                sid_b, [eid_b], entity_names=["EntityB"]
            )

            related = await signal_repo.find_related_signals(sid_a)

            assert related == []
        finally:
            await _cleanup(
                neo4j_driver, [sid_a, sid_b], [eid_a, eid_b]
            )

    async def test_find_signals_by_entity_returns_matching_signals(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
    ) -> None:
        signal_a = make_signal({
            "url": f"https://example.com/by-entity-a-{uuid.uuid4()}",
            "content_fingerprint": f"fp-be-a-{uuid.uuid4().hex[:8]}",
            "processing_status": ProcessingStatus.COMPLETED,
        })
        signal_b = make_signal({
            "url": f"https://example.com/by-entity-b-{uuid.uuid4()}",
            "content_fingerprint": f"fp-be-b-{uuid.uuid4().hex[:8]}",
            "processing_status": ProcessingStatus.COMPLETED,
        })

        sid_a = await signal_repo.create(signal_a)
        sid_b = await signal_repo.create(signal_b)

        entity = make_entity({"name": "TargetEntity", "type": "TECHNOLOGY"})
        eid = await entity_repo.create(entity)

        try:
            await signal_repo.save_entity_ids(
                sid_a, [eid], entity_names=["TargetEntity"]
            )
            await signal_repo.save_entity_ids(
                sid_b, [eid], entity_names=["TargetEntity"]
            )

            result = await signal_repo.find_signals_by_entity(eid)

            result_ids = [s.id for s in result.items]
            assert sid_a in result_ids
            assert sid_b in result_ids
            assert result.total >= 2
        finally:
            await _cleanup(neo4j_driver, [sid_a, sid_b], [eid])

    async def test_find_signals_by_entity_returns_empty_for_unknown_entity(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        result = await signal_repo.find_signals_by_entity("nonexistent-entity-id")

        assert result.total == 0
        assert result.items == []

    async def test_find_related_orders_by_shared_entity_count(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
    ) -> None:
        signal_source = make_signal({
            "url": f"https://example.com/source-{uuid.uuid4()}",
            "content_fingerprint": f"fp-src-{uuid.uuid4().hex[:8]}",
            "processing_status": ProcessingStatus.COMPLETED,
        })
        signal_one_shared = make_signal({
            "url": f"https://example.com/one-shared-{uuid.uuid4()}",
            "content_fingerprint": f"fp-one-{uuid.uuid4().hex[:8]}",
            "processing_status": ProcessingStatus.COMPLETED,
        })
        signal_two_shared = make_signal({
            "url": f"https://example.com/two-shared-{uuid.uuid4()}",
            "content_fingerprint": f"fp-two-{uuid.uuid4().hex[:8]}",
            "processing_status": ProcessingStatus.COMPLETED,
        })

        sid_source = await signal_repo.create(signal_source)
        sid_one = await signal_repo.create(signal_one_shared)
        sid_two = await signal_repo.create(signal_two_shared)

        entity_alpha = make_entity({"name": "Alpha", "type": "ORGANIZATION"})
        entity_beta = make_entity({"name": "Beta", "type": "TECHNOLOGY"})
        entity_gamma = make_entity({"name": "Gamma", "type": "CONCEPT"})
        eid_alpha = await entity_repo.create(entity_alpha)
        eid_beta = await entity_repo.create(entity_beta)
        eid_gamma = await entity_repo.create(entity_gamma)

        try:
            await signal_repo.save_entity_ids(
                sid_source,
                [eid_alpha, eid_beta, eid_gamma],
                entity_names=["Alpha", "Beta", "Gamma"],
            )
            await signal_repo.save_entity_ids(
                sid_one,
                [eid_alpha],
                entity_names=["Alpha"],
            )
            await signal_repo.save_entity_ids(
                sid_two,
                [eid_alpha, eid_beta],
                entity_names=["Alpha", "Beta"],
            )

            related = await signal_repo.find_related_signals(sid_source, limit=10)

            assert len(related) >= 2
            assert related[0].id == sid_two
            assert related[1].id == sid_one
        finally:
            await _cleanup(
                neo4j_driver,
                [sid_source, sid_one, sid_two],
                [eid_alpha, eid_beta, eid_gamma],
            )


class TestPipelinePopulatesSearchFields:
    async def test_full_pipeline_produces_searchable_signal(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
        relationship_repo,
        dead_letter_repo,
        llm_client,
        content_fetcher,
    ) -> None:
        import tempfile
        from pathlib import Path

        from src.llm.entity_extractor import LLMEntityExtractor
        from src.llm.relationship_extractor import LLMRelationshipExtractor
        from src.pipeline.content_fetching.service import ContentFetchingService
        from src.pipeline.entities.service import EntityExtractionService
        from src.pipeline.graph.service import GraphLinkingService
        from src.pipeline.image_generation.generator import ImageResult
        from src.pipeline.image_generation.service import ImageGenerationService
        from src.pipeline.implications.service import ImplicationsEnrichmentService
        from src.pipeline.structuring.service import StructuringService
        from src.worker.main import create_pipeline_dispatcher
        from tests.integration.conftest import make_pending_signal

        class FakeImageGenerator:
            async def generate(self, prompt: str) -> ImageResult | None:
                return ImageResult(
                    data=b"\x89PNG\r\n\x1a\n fake",
                    mime_type="image/png",
                )

        test_url = f"https://integration-test.example.com/{uuid.uuid4()}"
        signal = make_pending_signal(url=test_url)
        signal_id = await signal_repo.create(signal)
        signal.id = signal_id

        entity_ids: list[str] = []
        try:
            entity_extractor = LLMEntityExtractor(
                llm_client=llm_client, model="test-model"
            )
            relationship_extractor = LLMRelationshipExtractor(
                llm_client=llm_client, model="test-model"
            )
            image_generation_service = ImageGenerationService(
                signal_repo=signal_repo,
                image_generator=FakeImageGenerator(),
                output_dir=Path(tempfile.mkdtemp()) / "hero-images",
                llm_client=llm_client,
            )
            dispatcher = create_pipeline_dispatcher(
                signal_repo=signal_repo,
                dead_letter_repo=dead_letter_repo,
                content_fetching_service=ContentFetchingService(
                    signal_repo=signal_repo,
                    content_fetcher=content_fetcher,
                ),
                structuring_service=StructuringService(
                    signal_repo=signal_repo,
                    llm_client=llm_client,
                ),
                entity_service=EntityExtractionService(
                    signal_repo=signal_repo,
                    entity_repo=entity_repo,
                    entity_extractor=entity_extractor,
                ),
                graph_service=GraphLinkingService(
                    signal_repo=signal_repo,
                    entity_repo=entity_repo,
                    relationship_repo=relationship_repo,
                    relationship_extractor=relationship_extractor,
                ),
                implications_service=ImplicationsEnrichmentService(
                    signal_repo=signal_repo,
                    llm_client=llm_client,
                    entity_repo=entity_repo,
                    relationship_repo=relationship_repo,
                ),
                image_generation_service=image_generation_service,
            )

            for _ in range(6):
                claimed = await signal_repo.claim_next_actionable("integration-test")
                if claimed is None:
                    break
                await dispatcher.dispatch(claimed)

            final = await signal_repo.get_by_id(signal_id)
            assert final is not None
            assert final.processing_status == ProcessingStatus.COMPLETED
            entity_ids = final.entity_ids

            async with neo4j_driver.session() as session:
                result = await session.run(
                    "MATCH (s:Signal {id: $id}) RETURN s",
                    {"id": signal_id},
                )
                record = await result.single()
                assert record is not None
                node = record["s"]

                assert node["card_title"] == "Integration Test Signal"
                assert node["card_description"] is not None
                assert node["card_topics"] is not None and len(node["card_topics"]) > 0

            search_result = await signal_repo.search("Integration Test Signal")
            matching_ids = [s.id for s in search_result.items]
            assert signal_id in matching_ids

            if entity_ids:
                search_entity = await signal_repo.search("Acme")
                entity_match_ids = [s.id for s in search_entity.items]
                assert signal_id in entity_match_ids

                async with neo4j_driver.session() as session:
                    edges_result = await session.run(
                        "MATCH (s:Signal {id: $id})-[:MENTIONS]->(e:Entity) RETURN count(e) AS cnt",
                        {"id": signal_id},
                    )
                    rec = await edges_result.single()
                    assert rec is not None
                    assert rec["cnt"] >= 1

        finally:
            async with neo4j_driver.session() as session:
                for eid in entity_ids:
                    await session.run(
                        "MATCH (e:Entity {id: $id}) DETACH DELETE e", {"id": eid}
                    )
                await session.run(
                    "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": signal_id}
                )
                await session.run(
                    "MATCH (d:DeadLetter) WHERE d.url STARTS WITH 'https://integration-test' DETACH DELETE d"
                )
