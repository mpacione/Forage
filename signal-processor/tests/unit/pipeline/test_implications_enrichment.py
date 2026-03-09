from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from src.models.entity import Entity, EntityRelationship
from src.models.signal import ProcessingStatus, Sentiment, SignalCard
from src.pipeline.implications.service import ImplicationsEnrichmentService
from src.repositories.protocols import LLMResponse
from tests.conftest import FakeLLMClient, InMemorySignalRepository, make_signal

KNOWN_SIGNAL_ID = "sig-implications-test"

ENRICHED_IMPLICATIONS = (
    "This announcement signals a major shift in the AI landscape. "
    "OpenAI's GPT-5 could reshape competitive dynamics among AI providers. "
    "Enterprise adoption may accelerate as reasoning capabilities improve."
)


class DefaultImplicationsLLMClient(FakeLLMClient):
    def __init__(self, response_text: str | None = None) -> None:
        content = json.dumps({
            "implications": response_text or ENRICHED_IMPLICATIONS,
        })
        self._default_response = LLMResponse(content=content, model="test-model")
        super().__init__()

    async def complete(
        self,
        model: str,
        messages: list[dict],
        response_format: type | None = None,
    ) -> LLMResponse:
        self.calls.append({"model": model, "messages": messages})
        return self._default_response


class InMemoryEntityRepository:
    def __init__(self) -> None:
        self._entities: dict[str, Entity] = {}

    async def create(self, entity: Entity) -> str:
        entity_id = entity.id or f"ent-{len(self._entities) + 1}"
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
        return None

    async def find_similar_by_embedding(
        self, embedding: list[float], threshold: float
    ) -> list[Entity]:
        return []

    async def merge_descriptions(
        self, entity_id: str, new_description: str
    ) -> None:
        pass


class InMemoryRelationshipRepository:
    def __init__(self) -> None:
        self._relationships: dict[str, EntityRelationship] = {}

    async def create(self, relationship: EntityRelationship) -> str:
        rel_id = f"rel-{len(self._relationships) + 1}"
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


def _make_structured_signal(overrides: dict | None = None) -> dict:
    defaults: dict = {
        "id": KNOWN_SIGNAL_ID,
        "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHING,
        "entity_ids": ["ent-1", "ent-2"],
        "card": SignalCard(
            title="GPT-5 Announced with Breakthrough Reasoning",
            subtitle="OpenAI reveals next-generation model",
            source_domain="techcrunch.com",
            source_url="https://techcrunch.com/2026/02/28/gpt-5",
            description="OpenAI announced GPT-5 with significant advances in reasoning.",
            implications="Initial implications from structuring.",
            topics=["artificial_intelligence", "large_language_models"],
            sentiment=Sentiment(polarity=0.6, confidence=0.85),
            signal_strength=0.8,
        ),
    }
    if overrides:
        defaults.update(overrides)
    return defaults


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def llm_client() -> DefaultImplicationsLLMClient:
    return DefaultImplicationsLLMClient()


@pytest.fixture
def entity_repo() -> InMemoryEntityRepository:
    repo = InMemoryEntityRepository()
    repo._entities["ent-1"] = Entity(
        id="ent-1", name="OpenAI", type="ORGANIZATION"
    )
    repo._entities["ent-2"] = Entity(
        id="ent-2", name="GPT-5", type="TECHNOLOGY"
    )
    return repo


@pytest.fixture
def relationship_repo() -> InMemoryRelationshipRepository:
    repo = InMemoryRelationshipRepository()
    repo._relationships["rel-1"] = EntityRelationship(
        source_entity_id="ent-1",
        target_entity_id="ent-2",
        relationship_type="created",
        strength=0.95,
        reasoning="OpenAI developed GPT-5",
        signal_id=KNOWN_SIGNAL_ID,
    )
    return repo


@pytest.fixture
def service(
    signal_repo: InMemorySignalRepository,
    llm_client: DefaultImplicationsLLMClient,
    entity_repo: InMemoryEntityRepository,
    relationship_repo: InMemoryRelationshipRepository,
) -> ImplicationsEnrichmentService:
    return ImplicationsEnrichmentService(
        signal_repo=signal_repo,
        llm_client=llm_client,
        entity_repo=entity_repo,
        relationship_repo=relationship_repo,
    )


class TestImplicationsEnrichmentSuccess:
    async def test_updates_signal_status_to_implications_enriched(
        self,
        service: ImplicationsEnrichmentService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal(_make_structured_signal())
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.IMPLICATIONS_ENRICHED

    async def test_populates_card_implications_with_enriched_text(
        self,
        service: ImplicationsEnrichmentService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal(_make_structured_signal())
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.implications == ENRICHED_IMPLICATIONS

    async def test_sets_completed_at_timestamp(
        self,
        service: ImplicationsEnrichmentService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal(_make_structured_signal())
        signal_id = await signal_repo.create(signal)
        before = datetime.now(UTC)

        await service.process(signal)

        after = datetime.now(UTC)
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.completed_at is not None
        assert before <= updated.completed_at <= after

    async def test_preserves_existing_card_fields(
        self,
        service: ImplicationsEnrichmentService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal(_make_structured_signal())
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.title == "GPT-5 Announced with Breakthrough Reasoning"
        assert updated.card.description == "OpenAI announced GPT-5 with significant advances in reasoning."
        assert updated.card.topics == ["artificial_intelligence", "large_language_models"]
        assert updated.card.signal_strength == 0.8


class TestImplicationsLLMInteraction:
    async def test_uses_injected_model(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        llm_client = DefaultImplicationsLLMClient()
        service = ImplicationsEnrichmentService(
            signal_repo=signal_repo,
            llm_client=llm_client,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            model="anthropic/claude-sonnet-4-6",
        )

        signal = make_signal(_make_structured_signal())
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        assert llm_client.calls[0]["model"] == "anthropic/claude-sonnet-4-6"

    async def test_sends_signal_context_to_llm(
        self,
        service: ImplicationsEnrichmentService,
        signal_repo: InMemorySignalRepository,
        llm_client: DefaultImplicationsLLMClient,
    ) -> None:
        signal = make_signal(_make_structured_signal({
            "raw_markdown": "# OpenAI launches GPT-5\n\nBreakthrough in reasoning.",
        }))
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        messages = llm_client.calls[0]["messages"]
        user_message = next(m for m in messages if m["role"] == "user")
        assert "GPT-5 Announced with Breakthrough Reasoning" in user_message["content"]

    async def test_includes_entity_and_relationship_context(
        self,
        service: ImplicationsEnrichmentService,
        signal_repo: InMemorySignalRepository,
        llm_client: DefaultImplicationsLLMClient,
    ) -> None:
        signal = make_signal(_make_structured_signal())
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        messages = llm_client.calls[0]["messages"]
        user_message = next(m for m in messages if m["role"] == "user")
        assert "OpenAI" in user_message["content"]
        assert "GPT-5" in user_message["content"]
        assert "created" in user_message["content"]

    async def test_relationship_formatting_uses_entity_names_not_ids(
        self,
        service: ImplicationsEnrichmentService,
        signal_repo: InMemorySignalRepository,
        llm_client: DefaultImplicationsLLMClient,
    ) -> None:
        signal = make_signal(_make_structured_signal())
        await signal_repo.create(signal)

        await service.process(signal)

        messages = llm_client.calls[0]["messages"]
        user_message = next(m for m in messages if m["role"] == "user")
        assert "OpenAI --[created]--> GPT-5" in user_message["content"]
        assert "ent-1" not in user_message["content"]
        assert "ent-2" not in user_message["content"]

    async def test_relationship_formatting_falls_back_to_id_when_name_missing(
        self,
        signal_repo: InMemorySignalRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        empty_entity_repo = InMemoryEntityRepository()
        llm_client = DefaultImplicationsLLMClient()
        service = ImplicationsEnrichmentService(
            signal_repo=signal_repo,
            llm_client=llm_client,
            entity_repo=empty_entity_repo,
            relationship_repo=relationship_repo,
        )

        signal = make_signal(_make_structured_signal())
        await signal_repo.create(signal)

        await service.process(signal)

        messages = llm_client.calls[0]["messages"]
        user_message = next(m for m in messages if m["role"] == "user")
        assert "ent-1 --[created]--> ent-2" in user_message["content"]

    async def test_includes_system_prompt(
        self,
        service: ImplicationsEnrichmentService,
        signal_repo: InMemorySignalRepository,
        llm_client: DefaultImplicationsLLMClient,
    ) -> None:
        signal = make_signal(_make_structured_signal())
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        messages = llm_client.calls[0]["messages"]
        system_message = next(m for m in messages if m["role"] == "system")
        assert "implication" in system_message["content"].lower()


class TestImplicationsEnrichmentErrorHandling:
    async def test_advances_without_implications_on_invalid_json_from_llm(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        llm_client = DefaultImplicationsLLMClient()
        llm_client._default_response = LLMResponse(
            content="not valid json {{{", model="test-model"
        )

        service = ImplicationsEnrichmentService(
            signal_repo=signal_repo,
            llm_client=llm_client,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
        )

        signal = make_signal(_make_structured_signal())
        await signal_repo.create(signal)

        await service.process(signal)

        assert signal.processing_status == ProcessingStatus.IMPLICATIONS_ENRICHED
        assert signal.card is not None
        assert signal.card.implications == "Initial implications from structuring."

    async def test_raises_when_llm_call_fails(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        llm_client = DefaultImplicationsLLMClient()

        async def failing_complete(
            model: str,
            messages: list[dict],
            response_format: type | None = None,
        ) -> LLMResponse:
            raise RuntimeError("LLM service unavailable")

        llm_client.complete = failing_complete  # type: ignore[assignment]

        service = ImplicationsEnrichmentService(
            signal_repo=signal_repo,
            llm_client=llm_client,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
        )

        signal = make_signal(_make_structured_signal())
        await signal_repo.create(signal)

        with pytest.raises(RuntimeError, match="LLM service unavailable"):
            await service.process(signal)
