from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from src.llm.exceptions import LLMAuthError, LLMBadRequestError
from src.models.dead_letter import ErrorType
from src.models.entity import Entity, EntityRelationship
from src.models.signal import ProcessingStatus, SignalCard
from src.pipeline.entities.service import EntityExtractionService, ExtractedEntity
from src.pipeline.graph.service import ExtractedRelationship, GraphLinkingService
from src.pipeline.image_generation.generator import ImageResult
from src.pipeline.image_generation.service import ImageGenerationService
from src.pipeline.implications.service import ImplicationsEnrichmentService
from src.pipeline.structuring.service import StructuringService
from src.repositories.protocols import LLMResponse
from src.worker.dispatcher import PipelineDispatcher
from tests.conftest import (
    FakeLLMClient,
    InMemoryDeadLetterRepository,
    InMemorySignalRepository,
    make_signal,
)


class InMemoryEntityRepository:
    def __init__(self) -> None:
        self._entities: dict[str, Entity] = {}
        self._counter = 0

    async def create(self, entity: Entity) -> str:
        self._counter += 1
        entity_id = f"ent-{self._counter}"
        entity.id = entity_id
        self._entities[entity_id] = entity
        return entity_id

    async def get_by_ids(self, entity_ids: list[str]) -> list[Entity]:
        return [
            self._entities[eid]
            for eid in entity_ids
            if eid in self._entities
        ]

    async def find_by_name(self, name: str) -> Entity | None:
        return next(
            (e for e in self._entities.values() if e.name.lower() == name.lower()),
            None,
        )

    async def find_similar_by_embedding(
        self, embedding: list[float], threshold: float
    ) -> list[Entity]:
        return []

    async def merge_descriptions(
        self, entity_id: str, new_description: str
    ) -> None:
        entity = self._entities.get(entity_id)
        if entity is not None:
            entity.mention_count += 1


class InMemoryRelationshipRepository:
    def __init__(self) -> None:
        self._relationships: dict[str, EntityRelationship] = {}
        self._counter = 0

    async def create(self, relationship: EntityRelationship) -> str:
        self._counter += 1
        rel_id = f"rel-{self._counter}"
        self._relationships[rel_id] = relationship
        return rel_id

    async def find_by_entity(
        self, entity_id: str
    ) -> list[EntityRelationship]:
        return [
            r
            for r in self._relationships.values()
            if r.source_entity_id == entity_id or r.target_entity_id == entity_id
        ]

    async def find_by_signal(
        self, signal_id: str
    ) -> list[EntityRelationship]:
        return [
            r
            for r in self._relationships.values()
            if r.signal_id == signal_id
        ]


class FakeImageGenerator:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def generate(self, prompt: str) -> ImageResult | None:
        self.calls.append(prompt)
        return ImageResult(
            data=b"\x89PNG\r\n\x1a\n fake image data",
            mime_type="image/png",
        )


class FailingImageGenerator:
    async def generate(self, prompt: str) -> ImageResult | None:
        raise RuntimeError("Gemini API unavailable")


class FakeEntityExtractor:
    def __init__(
        self,
        results: list[ExtractedEntity] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.calls: list[str] = []
        self._results = results or []
        self._error = error

    async def extract(
        self, text: str, entity_types: list[str]
    ) -> list[ExtractedEntity]:
        self.calls.append(text)
        if self._error is not None:
            raise self._error
        return self._results


class FakeRelationshipExtractor:
    def __init__(
        self,
        results: list[ExtractedRelationship] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.calls: list[dict] = []
        self._results = results or []
        self._error = error

    async def extract(
        self, text: str, entities: list[Entity]
    ) -> list[ExtractedRelationship]:
        self.calls.append({"text": text, "entities": entities})
        if self._error is not None:
            raise self._error
        return self._results


@dataclass
class SaveCardCall:
    signal_id: str
    card: SignalCard


@dataclass
class SaveEntityIdsCall:
    signal_id: str
    entity_ids: list[str]
    entity_names: list[str] | None = None


class SpySignalRepository:
    def __init__(self, delegate: InMemorySignalRepository) -> None:
        self._delegate = delegate
        self.save_card_calls: list[SaveCardCall] = []
        self.save_entity_ids_calls: list[SaveEntityIdsCall] = []

    async def create(self, signal):  # type: ignore[no-untyped-def]
        return await self._delegate.create(signal)

    async def get_by_id(self, signal_id):  # type: ignore[no-untyped-def]
        return await self._delegate.get_by_id(signal_id)

    async def get_by_url(self, url):  # type: ignore[no-untyped-def]
        return await self._delegate.get_by_url(url)

    async def get_by_content_fingerprint(self, fingerprint):  # type: ignore[no-untyped-def]
        return await self._delegate.get_by_content_fingerprint(fingerprint)

    async def update_status(self, signal_id, status):  # type: ignore[no-untyped-def]
        return await self._delegate.update_status(signal_id, status)

    async def save_card(self, signal_id: str, card: SignalCard) -> None:
        self.save_card_calls.append(SaveCardCall(signal_id=signal_id, card=card))
        await self._delegate.save_card(signal_id, card)

    async def save_entity_ids(
        self, signal_id: str, entity_ids: list[str],
        entity_names: list[str] | None = None,
    ) -> None:
        self.save_entity_ids_calls.append(
            SaveEntityIdsCall(
                signal_id=signal_id,
                entity_ids=entity_ids,
                entity_names=entity_names,
            )
        )
        await self._delegate.save_entity_ids(
            signal_id, entity_ids, entity_names=entity_names
        )

    async def save_relationship_text(self, signal_id: str, text: str) -> None:
        await self._delegate.save_relationship_text(signal_id, text)

    async def set_failure_info(self, signal_id, failure_stage, failure_message):  # type: ignore[no-untyped-def]
        return await self._delegate.set_failure_info(
            signal_id, failure_stage, failure_message
        )

    async def list_signals(self, filters):  # type: ignore[no-untyped-def]
        return await self._delegate.list_signals(filters)

    async def claim_next_actionable(self, worker_id):  # type: ignore[no-untyped-def]
        return await self._delegate.claim_next_actionable(worker_id)

    async def claim_by_id(self, signal_id, worker_id):  # type: ignore[no-untyped-def]
        return await self._delegate.claim_by_id(signal_id, worker_id)

    async def compare_and_swap_status(self, signal_id, expected_status, new_status):  # type: ignore[no-untyped-def]
        return await self._delegate.compare_and_swap_status(
            signal_id, expected_status, new_status
        )


STRUCTURING_RESPONSE = json.dumps({
    "title": "Test Signal Title",
    "description": "A test signal about AI developments.",
    "topics": ["artificial-intelligence", "technology"],
    "sentiment": {"polarity": 0.6, "confidence": 0.85},
    "signal_strength": 0.7,
})

IMPLICATIONS_RESPONSE = json.dumps({
    "implications": "This signal suggests major shifts in the AI landscape.",
})

SAMPLE_MARKDOWN = (
    "# OpenAI launches GPT-5\n\n"
    "OpenAI has released GPT-5, their latest model."
)

SAMPLE_ENTITIES = [
    ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
    ExtractedEntity(name="GPT-5", type="TECHNOLOGY", confidence=0.92),
]

SAMPLE_RELATIONSHIPS = [
    ExtractedRelationship(
        source_entity_name="OpenAI",
        target_entity_name="GPT-5",
        relationship_type="created",
        strength=0.95,
        reasoning="OpenAI developed GPT-5",
    ),
]


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def entity_repo() -> InMemoryEntityRepository:
    return InMemoryEntityRepository()


@pytest.fixture
def relationship_repo() -> InMemoryRelationshipRepository:
    return InMemoryRelationshipRepository()


@pytest.fixture
def dead_letter_repo() -> InMemoryDeadLetterRepository:
    return InMemoryDeadLetterRepository()


@pytest.fixture
def llm_client() -> FakeLLMClient:
    client = FakeLLMClient()
    client._default_response = LLMResponse(
        content=STRUCTURING_RESPONSE,
        model="test-model",
    )
    return client


@pytest.fixture
def entity_extractor() -> FakeEntityExtractor:
    return FakeEntityExtractor(results=SAMPLE_ENTITIES)


@pytest.fixture
def relationship_extractor() -> FakeRelationshipExtractor:
    return FakeRelationshipExtractor(results=SAMPLE_RELATIONSHIPS)


@pytest.fixture
def dispatcher(
    signal_repo: InMemorySignalRepository,
    dead_letter_repo: InMemoryDeadLetterRepository,
    entity_repo: InMemoryEntityRepository,
    relationship_repo: InMemoryRelationshipRepository,
    llm_client: FakeLLMClient,
    entity_extractor: FakeEntityExtractor,
    relationship_extractor: FakeRelationshipExtractor,
    tmp_path: Path,
) -> PipelineDispatcher:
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
    )
    image_generation_service = ImageGenerationService(
        signal_repo=signal_repo,
        image_generator=FakeImageGenerator(),
        output_dir=tmp_path / "hero-images",
        llm_client=llm_client,
    )

    return PipelineDispatcher(
        signal_repo=signal_repo,
        dead_letter_repo=dead_letter_repo,
        stage_functions={
            ProcessingStatus.EXTRACTED: structuring_service.process,
            ProcessingStatus.STRUCTURED: entity_service.process,
            ProcessingStatus.ENTITIES_RESOLVED: graph_service.process,
            ProcessingStatus.GRAPH_LINKED: implications_service.process,
            ProcessingStatus.IMPLICATIONS_ENRICHED: image_generation_service.process,
        },
    )


async def _claim_and_dispatch(
    signal_repo: InMemorySignalRepository,
    dispatcher: PipelineDispatcher,
) -> bool:
    claimed = await signal_repo.claim_next_actionable("test-worker")
    if claimed is None:
        return False
    await dispatcher.dispatch(claimed)
    return True


class TestFullPipelineFlow:
    async def test_signal_reaches_completed_after_five_dispatches(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        for _ in range(5):
            await _claim_and_dispatch(signal_repo, dispatcher)

        final = await signal_repo.get_by_id(signal_id)
        assert final is not None
        assert final.processing_status == ProcessingStatus.COMPLETED

    async def test_signal_has_card_after_full_pipeline(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        for _ in range(5):
            await _claim_and_dispatch(signal_repo, dispatcher)

        final = await signal_repo.get_by_id(signal_id)
        assert final is not None
        assert final.card is not None
        assert final.card.title == "Test Signal Title"

    async def test_signal_has_entity_ids_after_full_pipeline(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED, "raw_markdown": SAMPLE_MARKDOWN})
        signal_id = await signal_repo.create(signal)

        for _ in range(5):
            await _claim_and_dispatch(signal_repo, dispatcher)

        final = await signal_repo.get_by_id(signal_id)
        assert final is not None
        assert len(final.entity_ids) == 2

    async def test_card_has_implications_after_full_pipeline(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        llm_client: FakeLLMClient,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        for i in range(5):
            if i == 3:
                llm_client._default_response = LLMResponse(
                    content=IMPLICATIONS_RESPONSE,
                    model="test-model",
                )
            await _claim_and_dispatch(signal_repo, dispatcher)

        final = await signal_repo.get_by_id(signal_id)
        assert final is not None
        assert final.card is not None
        assert final.card.implications is not None
        assert "AI landscape" in final.card.implications


class TestPipelinePersistence:
    async def test_card_persisted_after_structuring_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        await _claim_and_dispatch(signal_repo, dispatcher)

        persisted = await signal_repo.get_by_id(signal_id)
        assert persisted is not None
        assert persisted.card is not None
        assert persisted.card.title == "Test Signal Title"
        assert persisted.card.source_url == signal.url
        assert persisted.card.source_domain == signal.domain

    async def test_entity_ids_persisted_after_entity_extraction_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED, "raw_markdown": SAMPLE_MARKDOWN})
        signal_id = await signal_repo.create(signal)

        for _ in range(2):
            await _claim_and_dispatch(signal_repo, dispatcher)

        persisted = await signal_repo.get_by_id(signal_id)
        assert persisted is not None
        assert len(persisted.entity_ids) == 2

    async def test_entities_created_in_entity_repo(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED, "raw_markdown": SAMPLE_MARKDOWN})
        await signal_repo.create(signal)

        for _ in range(2):
            await _claim_and_dispatch(signal_repo, dispatcher)

        assert len(entity_repo._entities) == 2
        names = {e.name for e in entity_repo._entities.values()}
        assert "OpenAI" in names
        assert "GPT-5" in names

    async def test_relationships_created_in_relationship_repo(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED, "raw_markdown": SAMPLE_MARKDOWN})
        await signal_repo.create(signal)

        for _ in range(3):
            await _claim_and_dispatch(signal_repo, dispatcher)

        assert len(relationship_repo._relationships) == 1
        rel = list(relationship_repo._relationships.values())[0]
        assert rel.relationship_type == "CREATED"
        assert rel.strength == 0.95


class TestPipelineErrorRecovery:
    async def test_stage_failure_marks_signal_as_failed(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        relationship_extractor: FakeRelationshipExtractor,
    ) -> None:
        failing_llm = FakeLLMClient()
        failing_llm._default_response = LLMResponse(
            content="not valid json at all",
            model="test-model",
        )

        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=failing_llm,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        await _claim_and_dispatch(signal_repo, dispatcher)

        failed = await signal_repo.get_by_id(signal_id)
        assert failed is not None
        assert failed.processing_status == ProcessingStatus.FAILED

    async def test_stage_failure_creates_dead_letter_entry(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_llm = FakeLLMClient()
        failing_llm._default_response = LLMResponse(
            content="not valid json at all",
            model="test-model",
        )

        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=failing_llm,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        await _claim_and_dispatch(signal_repo, dispatcher)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1
        assert entries[0].stage == "structuring"
        assert entries[0].error_type == ErrorType.RETRYABLE

    async def test_failed_signal_does_not_block_subsequent_signals(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
        llm_client: FakeLLMClient,
    ) -> None:
        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
            },
        )

        bad_llm = FakeLLMClient()
        bad_llm._default_response = LLMResponse(
            content="broken", model="test-model"
        )
        bad_structuring = StructuringService(
            signal_repo=signal_repo, llm_client=bad_llm
        )
        bad_dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: bad_structuring.process,
            },
        )

        signal_a = make_signal({
            "processing_status": ProcessingStatus.EXTRACTED,
            "url": "https://example.com/article-a",
        })
        signal_b = make_signal({
            "processing_status": ProcessingStatus.EXTRACTED,
            "url": "https://example.com/article-b",
        })
        id_a = await signal_repo.create(signal_a)
        id_b = await signal_repo.create(signal_b)

        claimed_a = await signal_repo.claim_next_actionable("test-worker")
        assert claimed_a is not None
        await bad_dispatcher.dispatch(claimed_a)

        claimed_b = await signal_repo.claim_next_actionable("test-worker")
        assert claimed_b is not None
        await dispatcher.dispatch(claimed_b)

        failed = await signal_repo.get_by_id(id_a)
        assert failed is not None
        assert failed.processing_status == ProcessingStatus.FAILED

        succeeded = await signal_repo.get_by_id(id_b)
        assert succeeded is not None
        assert succeeded.processing_status == ProcessingStatus.STRUCTURED


class TestAuthErrorClassification:
    async def test_auth_error_creates_non_retryable_dead_letter(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        auth_error = LLMAuthError(
            "Invalid API key", provider="anthropic", model="claude-haiku"
        )
        failing_llm = FakeLLMClient(error=auth_error)

        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=failing_llm,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        claimed = await signal_repo.claim_next_actionable("test-worker")
        assert claimed is not None
        await dispatcher.dispatch(claimed)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1
        assert entries[0].error_type == ErrorType.NON_RETRYABLE

    async def test_auth_error_dispatch_returns_true(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        auth_error = LLMAuthError(
            "Invalid API key", provider="anthropic", model="claude-haiku"
        )
        failing_llm = FakeLLMClient(error=auth_error)

        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=failing_llm,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        claimed = await signal_repo.claim_next_actionable("test-worker")
        assert claimed is not None
        should_halt = await dispatcher.dispatch(claimed)

        assert should_halt is True

    async def test_auth_error_marks_signal_as_failed(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        auth_error = LLMAuthError(
            "Invalid API key", provider="anthropic", model="claude-haiku"
        )
        failing_llm = FakeLLMClient(error=auth_error)

        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=failing_llm,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        claimed = await signal_repo.claim_next_actionable("test-worker")
        assert claimed is not None
        await dispatcher.dispatch(claimed)

        failed = await signal_repo.get_by_id(signal_id)
        assert failed is not None
        assert failed.processing_status == ProcessingStatus.FAILED

    async def test_bad_request_error_creates_non_retryable_dead_letter(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        bad_request_error = LLMBadRequestError(
            "Invalid prompt", provider="anthropic", model="claude-haiku"
        )
        failing_llm = FakeLLMClient(error=bad_request_error)

        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=failing_llm,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        claimed = await signal_repo.claim_next_actionable("test-worker")
        assert claimed is not None
        await dispatcher.dispatch(claimed)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1
        assert entries[0].error_type == ErrorType.NON_RETRYABLE

    async def test_bad_request_error_dispatch_returns_false(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        bad_request_error = LLMBadRequestError(
            "Invalid prompt", provider="anthropic", model="claude-haiku"
        )
        failing_llm = FakeLLMClient(error=bad_request_error)

        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=failing_llm,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        claimed = await signal_repo.claim_next_actionable("test-worker")
        assert claimed is not None
        should_halt = await dispatcher.dispatch(claimed)

        assert should_halt is False

    async def test_retryable_error_dispatch_returns_false(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_llm = FakeLLMClient()
        failing_llm._default_response = LLMResponse(
            content="not valid json at all",
            model="test-model",
        )

        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=failing_llm,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        claimed = await signal_repo.claim_next_actionable("test-worker")
        assert claimed is not None
        should_halt = await dispatcher.dispatch(claimed)

        assert should_halt is False

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1
        assert entries[0].error_type == ErrorType.RETRYABLE


class TestCrossSignalEntityDeduplication:
    async def test_shared_entity_is_reused_across_signals(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        shared_entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="GPT-5", type="TECHNOLOGY", confidence=0.92),
        ]
        extractor = FakeEntityExtractor(results=shared_entities)

        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal_a = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "url": "https://example.com/article-a",
            "raw_markdown": SAMPLE_MARKDOWN,
        })
        signal_b = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "url": "https://example.com/article-b",
            "raw_markdown": SAMPLE_MARKDOWN,
        })
        await signal_repo.create(signal_a)
        await signal_repo.create(signal_b)

        await service.process(signal_a)
        await service.process(signal_b)

        assert len(entity_repo._entities) == 2

    async def test_shared_entity_ids_match_across_signals(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        shared_entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        extractor = FakeEntityExtractor(results=shared_entities)

        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal_a = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "url": "https://example.com/article-a",
            "raw_markdown": SAMPLE_MARKDOWN,
        })
        signal_b = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "url": "https://example.com/article-b",
            "raw_markdown": SAMPLE_MARKDOWN,
        })
        await signal_repo.create(signal_a)
        await signal_repo.create(signal_b)

        await service.process(signal_a)
        await service.process(signal_b)

        assert signal_a.entity_ids == signal_b.entity_ids

    async def test_shared_entity_mention_count_incremented(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        shared_entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        extractor = FakeEntityExtractor(results=shared_entities)

        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal_a = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "url": "https://example.com/article-a",
            "raw_markdown": SAMPLE_MARKDOWN,
        })
        signal_b = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "url": "https://example.com/article-b",
            "raw_markdown": SAMPLE_MARKDOWN,
        })
        await signal_repo.create(signal_a)
        await signal_repo.create(signal_b)

        await service.process(signal_a)
        await service.process(signal_b)

        entity = list(entity_repo._entities.values())[0]
        assert entity.mention_count == 2


class TestPersistenceCallsVerification:
    async def test_structuring_calls_save_card(
        self,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
        llm_client: FakeLLMClient,
        entity_extractor: FakeEntityExtractor,
        relationship_extractor: FakeRelationshipExtractor,
    ) -> None:
        inner_repo = InMemorySignalRepository()
        spy_repo = SpySignalRepository(inner_repo)

        structuring_service = StructuringService(
            signal_repo=spy_repo,
            llm_client=llm_client,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=spy_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await spy_repo.create(signal)

        claimed = await spy_repo.claim_next_actionable("test-worker")
        assert claimed is not None
        await dispatcher.dispatch(claimed)

        assert len(spy_repo.save_card_calls) == 1
        assert spy_repo.save_card_calls[0].signal_id == signal_id
        assert spy_repo.save_card_calls[0].card.title == "Test Signal Title"

    async def test_entity_extraction_calls_save_entity_ids(
        self,
        entity_repo: InMemoryEntityRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
        entity_extractor: FakeEntityExtractor,
    ) -> None:
        inner_repo = InMemorySignalRepository()
        spy_repo = SpySignalRepository(inner_repo)

        entity_service = EntityExtractionService(
            signal_repo=spy_repo,
            entity_repo=entity_repo,
            entity_extractor=entity_extractor,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=spy_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.STRUCTURED: entity_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURED, "raw_markdown": SAMPLE_MARKDOWN})
        signal_id = await spy_repo.create(signal)

        claimed = await spy_repo.claim_next_actionable("test-worker")
        assert claimed is not None
        await dispatcher.dispatch(claimed)

        assert len(spy_repo.save_entity_ids_calls) == 1
        assert spy_repo.save_entity_ids_calls[0].signal_id == signal_id
        assert len(spy_repo.save_entity_ids_calls[0].entity_ids) == 2

    async def test_implications_calls_save_card_with_updated_implications(
        self,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        inner_repo = InMemorySignalRepository()
        spy_repo = SpySignalRepository(inner_repo)

        implications_llm = FakeLLMClient()
        implications_llm._default_response = LLMResponse(
            content=IMPLICATIONS_RESPONSE,
            model="test-model",
        )

        implications_service = ImplicationsEnrichmentService(
            signal_repo=spy_repo,
            llm_client=implications_llm,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=spy_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.GRAPH_LINKED: implications_service.process,
            },
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKED,
            "entity_ids": [],
        })
        signal.card = SignalCard(
            title="Existing Card",
            source_domain="example.com",
            source_url="https://example.com/article",
            topics=["ai"],
        )
        await spy_repo.create(signal)

        claimed = await spy_repo.claim_next_actionable("test-worker")
        assert claimed is not None
        await dispatcher.dispatch(claimed)

        assert len(spy_repo.save_card_calls) == 1
        saved_card = spy_repo.save_card_calls[0].card
        assert saved_card.implications is not None
        assert "AI landscape" in saved_card.implications


class TestImageGenerationResilience:
    async def test_signal_reaches_completed_when_image_generator_fails(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        llm_client: FakeLLMClient,
        entity_extractor: FakeEntityExtractor,
        relationship_extractor: FakeRelationshipExtractor,
        tmp_path: Path,
    ) -> None:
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
        )
        image_generation_service = ImageGenerationService(
            signal_repo=signal_repo,
            image_generator=FailingImageGenerator(),
            output_dir=tmp_path / "hero-images",
            llm_client=llm_client,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
                ProcessingStatus.STRUCTURED: entity_service.process,
                ProcessingStatus.ENTITIES_RESOLVED: graph_service.process,
                ProcessingStatus.GRAPH_LINKED: implications_service.process,
                ProcessingStatus.IMPLICATIONS_ENRICHED: image_generation_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        for _ in range(5):
            await _claim_and_dispatch(signal_repo, dispatcher)

        final = await signal_repo.get_by_id(signal_id)
        assert final is not None
        assert final.processing_status == ProcessingStatus.COMPLETED

    async def test_no_dead_letter_when_image_generator_fails(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        llm_client: FakeLLMClient,
        entity_extractor: FakeEntityExtractor,
        relationship_extractor: FakeRelationshipExtractor,
        tmp_path: Path,
    ) -> None:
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
        )
        image_generation_service = ImageGenerationService(
            signal_repo=signal_repo,
            image_generator=FailingImageGenerator(),
            output_dir=tmp_path / "hero-images",
            llm_client=llm_client,
        )

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: structuring_service.process,
                ProcessingStatus.STRUCTURED: entity_service.process,
                ProcessingStatus.ENTITIES_RESOLVED: graph_service.process,
                ProcessingStatus.GRAPH_LINKED: implications_service.process,
                ProcessingStatus.IMPLICATIONS_ENRICHED: image_generation_service.process,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        for _ in range(5):
            await _claim_and_dispatch(signal_repo, dispatcher)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 0
