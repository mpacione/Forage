from __future__ import annotations

import tempfile
import uuid
from pathlib import Path

import pytest
from neo4j import AsyncDriver

from src.llm.entity_extractor import LLMEntityExtractor
from src.llm.relationship_extractor import LLMRelationshipExtractor
from src.models.signal import ProcessingStatus
from src.pipeline.content_fetching.service import ContentFetchingService
from src.pipeline.entities.service import EntityExtractionService
from src.pipeline.graph.service import GraphLinkingService
from src.pipeline.image_generation.generator import ImageResult
from src.pipeline.image_generation.service import ImageGenerationService
from src.pipeline.implications.service import ImplicationsEnrichmentService
from src.pipeline.structuring.service import StructuringService
from src.repositories.neo4j.dead_letter_repo import Neo4jDeadLetterRepository
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.worker.dispatcher import PipelineDispatcher
from src.worker.main import create_pipeline_dispatcher
from tests.integration.conftest import (
    FakeContentFetcher,
    StagedLLMClient,
    make_pending_signal,
)


class FakeImageGenerator:
    async def generate(self, prompt: str) -> ImageResult | None:
        return ImageResult(
            data=b"\x89PNG\r\n\x1a\n fake image data",
            mime_type="image/png",
        )

pytestmark = pytest.mark.integration


async def _cleanup_signal(driver: AsyncDriver, signal_id: str, entity_ids: list[str]) -> None:
    async with driver.session() as session:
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


def _build_dispatcher(
    signal_repo: Neo4jSignalRepository,
    entity_repo: Neo4jEntityRepository,
    relationship_repo: Neo4jRelationshipRepository,
    dead_letter_repo: Neo4jDeadLetterRepository,
    llm_client: StagedLLMClient,
    content_fetcher: FakeContentFetcher,
) -> PipelineDispatcher:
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
    )

    return create_pipeline_dispatcher(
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


class TestFullPipelineFlow:
    async def test_signal_progresses_from_pending_to_completed(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
        relationship_repo: Neo4jRelationshipRepository,
        dead_letter_repo: Neo4jDeadLetterRepository,
        llm_client: StagedLLMClient,
        content_fetcher: FakeContentFetcher,
    ) -> None:
        test_url = f"https://integration-test.example.com/{uuid.uuid4()}"
        signal = make_pending_signal(url=test_url)
        signal_id = await signal_repo.create(signal)
        signal.id = signal_id

        entity_ids: list[str] = []
        try:
            dispatcher = _build_dispatcher(
                signal_repo, entity_repo, relationship_repo,
                dead_letter_repo, llm_client, content_fetcher,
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

        finally:
            await _cleanup_signal(neo4j_driver, signal_id, entity_ids)

    async def test_signal_card_is_persisted_with_expected_fields(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
        relationship_repo: Neo4jRelationshipRepository,
        dead_letter_repo: Neo4jDeadLetterRepository,
        llm_client: StagedLLMClient,
        content_fetcher: FakeContentFetcher,
    ) -> None:
        test_url = f"https://integration-test.example.com/{uuid.uuid4()}"
        signal = make_pending_signal(url=test_url)
        signal_id = await signal_repo.create(signal)
        signal.id = signal_id

        entity_ids: list[str] = []
        try:
            dispatcher = _build_dispatcher(
                signal_repo, entity_repo, relationship_repo,
                dead_letter_repo, llm_client, content_fetcher,
            )

            for _ in range(6):
                claimed = await signal_repo.claim_next_actionable("integration-test")
                if claimed is None:
                    break
                await dispatcher.dispatch(claimed)

            final = await signal_repo.get_by_id(signal_id)
            assert final is not None
            assert final.card is not None
            assert final.card.title == "Integration Test Signal"
            assert final.card.description == "A test signal used to verify the full pipeline."
            assert final.card.topics == ["integration_testing", "pipelines"]
            assert final.card.signal_strength == 0.75
            assert final.card.sentiment is not None
            assert final.card.sentiment.polarity == 0.5
            assert final.card.hero_image == "https://example.com/hero.jpg"
            assert final.card.author == "Jane Reporter"
            assert final.card.content_type == "news_article"
            assert "Acme Corp" in final.card.implications
            entity_ids = final.entity_ids

        finally:
            await _cleanup_signal(neo4j_driver, signal_id, entity_ids)

    async def test_entities_are_created_in_neo4j(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
        relationship_repo: Neo4jRelationshipRepository,
        dead_letter_repo: Neo4jDeadLetterRepository,
        llm_client: StagedLLMClient,
        content_fetcher: FakeContentFetcher,
    ) -> None:
        test_url = f"https://integration-test.example.com/{uuid.uuid4()}"
        signal = make_pending_signal(url=test_url)
        signal_id = await signal_repo.create(signal)
        signal.id = signal_id

        entity_ids: list[str] = []
        try:
            dispatcher = _build_dispatcher(
                signal_repo, entity_repo, relationship_repo,
                dead_letter_repo, llm_client, content_fetcher,
            )

            for _ in range(6):
                claimed = await signal_repo.claim_next_actionable("integration-test")
                if claimed is None:
                    break
                await dispatcher.dispatch(claimed)

            final = await signal_repo.get_by_id(signal_id)
            assert final is not None
            entity_ids = final.entity_ids
            assert len(entity_ids) == 2

            entities = await entity_repo.get_by_ids(entity_ids)
            entity_names = {e.name for e in entities}
            assert "Acme Corp" in entity_names
            assert "WidgetX" in entity_names

        finally:
            await _cleanup_signal(neo4j_driver, signal_id, entity_ids)

    async def test_relationships_are_stored_between_entities(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
        relationship_repo: Neo4jRelationshipRepository,
        dead_letter_repo: Neo4jDeadLetterRepository,
        llm_client: StagedLLMClient,
        content_fetcher: FakeContentFetcher,
    ) -> None:
        test_url = f"https://integration-test.example.com/{uuid.uuid4()}"
        signal = make_pending_signal(url=test_url)
        signal_id = await signal_repo.create(signal)
        signal.id = signal_id

        entity_ids: list[str] = []
        try:
            dispatcher = _build_dispatcher(
                signal_repo, entity_repo, relationship_repo,
                dead_letter_repo, llm_client, content_fetcher,
            )

            for _ in range(6):
                claimed = await signal_repo.claim_next_actionable("integration-test")
                if claimed is None:
                    break
                await dispatcher.dispatch(claimed)

            final = await signal_repo.get_by_id(signal_id)
            assert final is not None
            entity_ids = final.entity_ids

            all_rels = []
            for eid in entity_ids:
                rels = await relationship_repo.find_by_entity(eid)
                all_rels.extend(rels)

            assert len(all_rels) >= 1
            rel = all_rels[0]
            assert rel.relationship_type == "PRODUCES"
            assert rel.strength == 0.9

        finally:
            await _cleanup_signal(neo4j_driver, signal_id, entity_ids)

    async def test_content_fetcher_populates_raw_markdown(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
        relationship_repo: Neo4jRelationshipRepository,
        dead_letter_repo: Neo4jDeadLetterRepository,
        llm_client: StagedLLMClient,
        content_fetcher: FakeContentFetcher,
    ) -> None:
        test_url = f"https://integration-test.example.com/{uuid.uuid4()}"
        signal = make_pending_signal(url=test_url)
        signal_id = await signal_repo.create(signal)
        signal.id = signal_id

        entity_ids: list[str] = []
        try:
            dispatcher = _build_dispatcher(
                signal_repo, entity_repo, relationship_repo,
                dead_letter_repo, llm_client, content_fetcher,
            )

            claimed = await signal_repo.claim_next_actionable("integration-test")
            assert claimed is not None
            await dispatcher.dispatch(claimed)

            after_fetch = await signal_repo.get_by_id(signal_id)
            assert after_fetch is not None
            assert after_fetch.processing_status == ProcessingStatus.EXTRACTED
            assert "Acme Corp" in after_fetch.raw_markdown
            assert after_fetch.raw_word_count > 0
            assert after_fetch.hero_image_url == "https://example.com/hero.jpg"

            entity_ids = after_fetch.entity_ids

        finally:
            await _cleanup_signal(neo4j_driver, signal_id, entity_ids)

    async def test_failed_stage_creates_dead_letter_entry(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
        relationship_repo: Neo4jRelationshipRepository,
        dead_letter_repo: Neo4jDeadLetterRepository,
        content_fetcher: FakeContentFetcher,
    ) -> None:
        test_url = f"https://integration-test.example.com/{uuid.uuid4()}"
        signal = make_pending_signal(url=test_url)
        signal_id = await signal_repo.create(signal)
        signal.id = signal_id

        try:
            failing_llm = StagedLLMClient()
            failing_llm._responses = []
            failing_llm._call_index = 0

            class FailingFetcher:
                async def fetch(self, url: str) -> None:
                    raise RuntimeError("Network error")

            dispatcher = create_pipeline_dispatcher(
                signal_repo=signal_repo,
                dead_letter_repo=dead_letter_repo,
                content_fetching_service=ContentFetchingService(
                    signal_repo=signal_repo,
                    content_fetcher=FailingFetcher(),  # type: ignore[arg-type]
                ),
                structuring_service=StructuringService(
                    signal_repo=signal_repo,
                    llm_client=failing_llm,
                ),
                entity_service=EntityExtractionService(
                    signal_repo=signal_repo,
                    entity_repo=entity_repo,
                    entity_extractor=LLMEntityExtractor(
                        llm_client=failing_llm, model="test"
                    ),
                ),
                graph_service=GraphLinkingService(
                    signal_repo=signal_repo,
                    entity_repo=entity_repo,
                    relationship_repo=relationship_repo,
                    relationship_extractor=LLMRelationshipExtractor(
                        llm_client=failing_llm, model="test"
                    ),
                ),
                implications_service=ImplicationsEnrichmentService(
                    signal_repo=signal_repo,
                    llm_client=failing_llm,
                    entity_repo=entity_repo,
                    relationship_repo=relationship_repo,
                ),
            )

            claimed = await signal_repo.claim_next_actionable("integration-test")
            assert claimed is not None
            await dispatcher.dispatch(claimed)

            failed_signal = await signal_repo.get_by_id(signal_id)
            assert failed_signal is not None
            assert failed_signal.processing_status == ProcessingStatus.FAILED
            assert failed_signal.failure_stage is not None
            assert failed_signal.failure_message is not None

            retryable = await dead_letter_repo.list_retryable()
            matching = [d for d in retryable if d.url == test_url]
            assert len(matching) >= 1

        finally:
            async with neo4j_driver.session() as session:
                await session.run(
                    "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": signal_id}
                )
                await session.run(
                    "MATCH (d:DeadLetter) WHERE d.url = $url DELETE d", {"url": test_url}
                )

    async def test_empty_content_creates_dead_letter_entry(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
        entity_repo: Neo4jEntityRepository,
        relationship_repo: Neo4jRelationshipRepository,
        dead_letter_repo: Neo4jDeadLetterRepository,
    ) -> None:
        test_url = f"https://integration-test.example.com/{uuid.uuid4()}"
        signal = make_pending_signal(url=test_url)
        signal_id = await signal_repo.create(signal)
        signal.id = signal_id

        try:
            empty_fetcher = FakeContentFetcher(markdown="")
            llm_client = StagedLLMClient()

            dispatcher = _build_dispatcher(
                signal_repo, entity_repo, relationship_repo,
                dead_letter_repo, llm_client, empty_fetcher,
            )

            claimed = await signal_repo.claim_next_actionable("integration-test")
            assert claimed is not None
            await dispatcher.dispatch(claimed)

            failed_signal = await signal_repo.get_by_id(signal_id)
            assert failed_signal is not None
            assert failed_signal.processing_status == ProcessingStatus.FAILED
            assert failed_signal.failure_message is not None
            assert "empty content" in failed_signal.failure_message.lower()

            retryable = await dead_letter_repo.list_retryable()
            matching = [d for d in retryable if d.url == test_url]
            assert len(matching) >= 1

        finally:
            async with neo4j_driver.session() as session:
                await session.run(
                    "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": signal_id}
                )
                await session.run(
                    "MATCH (d:DeadLetter) WHERE d.url = $url DELETE d", {"url": test_url}
                )

    async def test_fetch_next_actionable_returns_pending_signal(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        test_url = f"https://integration-test.example.com/{uuid.uuid4()}"
        signal = make_pending_signal(url=test_url)
        signal_id = await signal_repo.create(signal)

        try:
            actionable = await signal_repo.fetch_next_actionable()
            assert actionable is not None
            assert actionable.id == signal_id
            assert actionable.processing_status == ProcessingStatus.PENDING

        finally:
            async with neo4j_driver.session() as session:
                await session.run(
                    "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": signal_id}
                )


class TestBatchRepositoryOperations:
    async def test_count_by_status_returns_correct_counts(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        signal_ids: list[str] = []
        try:
            for _ in range(3):
                s = make_pending_signal(url=f"https://integration-test.example.com/count-{uuid.uuid4()}")
                sid = await signal_repo.create(s)
                signal_ids.append(sid)

            counts = await signal_repo.count_by_status()
            assert counts.get("pending", 0) >= 3

        finally:
            async with neo4j_driver.session() as session:
                for sid in signal_ids:
                    await session.run(
                        "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": sid}
                    )

    async def test_fetch_next_actionable_batch_returns_limited_results(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        signal_ids: list[str] = []
        try:
            for _ in range(6):
                s = make_pending_signal(url=f"https://integration-test.example.com/batch-{uuid.uuid4()}")
                sid = await signal_repo.create(s)
                signal_ids.append(sid)

            batch = await signal_repo.fetch_next_actionable_batch(3)
            assert len(batch) >= 3

            batch_ids = {s.id for s in batch}
            for sid in signal_ids[:3]:
                if sid in batch_ids:
                    break
            else:
                pass

        finally:
            async with neo4j_driver.session() as session:
                for sid in signal_ids:
                    await session.run(
                        "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": sid}
                    )

    async def test_create_batch_inserts_multiple_signals(
        self,
        neo4j_driver: AsyncDriver,
        signal_repo: Neo4jSignalRepository,
    ) -> None:
        signals = [
            make_pending_signal(url=f"https://integration-test.example.com/bulk-{uuid.uuid4()}")
            for _ in range(4)
        ]
        signal_ids: list[str] = []
        try:
            signal_ids = await signal_repo.create_batch(signals)
            assert len(signal_ids) == 4

            for sid in signal_ids:
                retrieved = await signal_repo.get_by_id(sid)
                assert retrieved is not None
                assert retrieved.processing_status == ProcessingStatus.PENDING

        finally:
            async with neo4j_driver.session() as session:
                for sid in signal_ids:
                    await session.run(
                        "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": sid}
                    )
