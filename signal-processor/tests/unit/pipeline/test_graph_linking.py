from __future__ import annotations

import math

import pytest

from src.models.entity import Entity, EntityRelationship
from src.models.signal import ProcessingStatus
from src.pipeline.graph.service import (
    MINIMUM_RELATIONSHIP_STRENGTH,
    ExtractedRelationship,
    GraphLinkingService,
    deduplicate_bidirectional,
)
from tests.conftest import InMemorySignalRepository, make_signal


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
        results = []
        for entity in self._entities.values():
            if entity.embedding is None:
                continue
            score = _cosine_similarity(embedding, entity.embedding)
            if score >= threshold:
                results.append(entity)
        return results

    async def merge_descriptions(
        self, entity_id: str, new_description: str
    ) -> None:
        pass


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


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _sample_entities() -> tuple[Entity, Entity, Entity]:
    openai = Entity(id="ent-1", name="OpenAI", type="ORGANIZATION")
    gpt5 = Entity(id="ent-2", name="GPT-5", type="TECHNOLOGY")
    altman = Entity(id="ent-3", name="Sam Altman", type="PERSON")
    return openai, gpt5, altman


def _sample_relationships() -> list[ExtractedRelationship]:
    return [
        ExtractedRelationship(
            source_entity_name="OpenAI",
            target_entity_name="GPT-5",
            relationship_type="created",
            strength=0.95,
            reasoning="OpenAI developed GPT-5",
        ),
        ExtractedRelationship(
            source_entity_name="Sam Altman",
            target_entity_name="OpenAI",
            relationship_type="leads",
            strength=0.90,
            reasoning="Sam Altman is CEO of OpenAI",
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
def extractor() -> FakeRelationshipExtractor:
    return FakeRelationshipExtractor(results=_sample_relationships())


@pytest.fixture
async def populated_entity_repo(
    entity_repo: InMemoryEntityRepository,
) -> InMemoryEntityRepository:
    openai, gpt5, altman = _sample_entities()
    entity_repo._entities["ent-1"] = openai
    entity_repo._entities["ent-2"] = gpt5
    entity_repo._entities["ent-3"] = altman
    return entity_repo


@pytest.fixture
def service(
    signal_repo: InMemorySignalRepository,
    populated_entity_repo: InMemoryEntityRepository,
    relationship_repo: InMemoryRelationshipRepository,
    extractor: FakeRelationshipExtractor,
) -> GraphLinkingService:
    return GraphLinkingService(
        signal_repo=signal_repo,
        entity_repo=populated_entity_repo,
        relationship_repo=relationship_repo,
        relationship_extractor=extractor,
    )


class TestGraphLinkingSuccess:
    async def test_updates_signal_status_to_graph_linked(
        self,
        service: GraphLinkingService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.GRAPH_LINKED

    async def test_creates_relationships_in_repository(
        self,
        service: GraphLinkingService,
        signal_repo: InMemorySignalRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(relationship_repo._relationships) == 2

    async def test_creates_relationship_with_correct_entity_ids(
        self,
        service: GraphLinkingService,
        signal_repo: InMemorySignalRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        relationships = list(relationship_repo._relationships.values())
        openai_gpt5 = next(
            r for r in relationships if r.relationship_type == "CREATED"
        )
        assert openai_gpt5.source_entity_id == "ent-1"
        assert openai_gpt5.target_entity_id == "ent-2"
        assert openai_gpt5.strength == 0.95
        assert openai_gpt5.reasoning == "OpenAI developed GPT-5"

    async def test_passes_signal_content_and_entities_to_extractor(
        self,
        service: GraphLinkingService,
        signal_repo: InMemorySignalRepository,
        extractor: FakeRelationshipExtractor,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
            "raw_markdown": "# OpenAI launches GPT-5",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(extractor.calls) == 1
        assert "OpenAI launches GPT-5" in extractor.calls[0]["text"]
        entity_names = {e.name for e in extractor.calls[0]["entities"]}
        assert entity_names == {"OpenAI", "GPT-5", "Sam Altman"}

    async def test_saves_relationship_text_for_search(
        self,
        service: GraphLinkingService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        text = signal_repo._relationship_text_for_search.get(signal_id, "")
        assert "OpenAI" in text
        assert "GPT-5" in text
        assert "Sam Altman" in text
        assert "CREATED" in text
        assert "LEADS" in text

    async def test_does_not_save_relationship_text_when_no_relationships_stored(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        empty_extractor = FakeRelationshipExtractor(results=[])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=empty_extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert signal_id not in signal_repo._relationship_text_for_search


class TestGraphLinkingEntityResolution:
    async def test_skips_relationship_when_source_entity_not_found(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="Unknown Corp",
                target_entity_name="GPT-5",
                relationship_type="uses",
                strength=0.80,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(relationship_repo._relationships) == 0

    async def test_skips_relationship_when_target_entity_not_found(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="Unknown Product",
                relationship_type="created",
                strength=0.85,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(relationship_repo._relationships) == 0


class TestGraphLinkingWithNoRelationships:
    async def test_still_transitions_to_graph_linked_with_no_relationships(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.GRAPH_LINKED

    async def test_still_transitions_with_no_entity_ids(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": [],
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.GRAPH_LINKED


class TestGraphLinkingErrorHandling:
    async def test_raises_when_relationship_extractor_fails(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(
            error=RuntimeError("LLM relationship extraction failed"),
        )
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        await signal_repo.create(signal)

        with pytest.raises(RuntimeError, match="LLM relationship extraction failed"):
            await service.process(signal)


class TestGraphLinkingNormalization:
    async def test_normalizes_relationship_types_to_canonical(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="sued",
                strength=0.85,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        relationships = list(relationship_repo._relationships.values())
        assert len(relationships) == 1
        assert relationships[0].relationship_type == "LEGAL_ACTION"

    async def test_canonical_type_passes_through(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.90,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        relationships = list(relationship_repo._relationships.values())
        assert relationships[0].relationship_type == "CREATED"


class TestGraphLinkingSignalId:
    async def test_stores_signal_id_on_relationships(
        self,
        service: GraphLinkingService,
        signal_repo: InMemorySignalRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        for rel in relationship_repo._relationships.values():
            assert rel.signal_id == signal_id


class TestGraphLinkingDirectionSwap:
    async def test_swaps_reversed_created_relationship(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="GPT-5",
                target_entity_name="OpenAI",
                relationship_type="CREATED",
                strength=0.90,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        relationships = list(relationship_repo._relationships.values())
        assert len(relationships) == 1
        assert relationships[0].source_entity_id == "ent-1"
        assert relationships[0].target_entity_id == "ent-2"
        assert relationships[0].relationship_type == "CREATED"

    async def test_relationship_description_uses_swapped_names_after_direction_swap(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="GPT-5",
                target_entity_name="OpenAI",
                relationship_type="CREATED",
                strength=0.90,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        text = signal_repo._relationship_text_for_search.get(signal_id, "")
        assert "OpenAI CREATED GPT-5" in text


class TestSelfReferentialRelationshipFilter:
    async def test_skips_relationship_where_source_and_target_are_same_entity(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="OpenAI",
                relationship_type="FOUNDED",
                strength=0.90,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(relationship_repo._relationships) == 0

    async def test_keeps_relationship_between_different_entities(
        self,
        service: GraphLinkingService,
        signal_repo: InMemorySignalRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(relationship_repo._relationships) == 2

    async def test_still_transitions_to_graph_linked_when_all_self_referential(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="OpenAI",
                relationship_type="FOUNDED",
                strength=0.90,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.GRAPH_LINKED


class TestGraphLinkingConfidenceThreshold:
    async def test_drops_relationship_below_threshold(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.5,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(relationship_repo._relationships) == 0

    async def test_keeps_relationship_at_threshold(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.6,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(relationship_repo._relationships) == 1

    async def test_keeps_relationship_above_threshold(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.9,
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(relationship_repo._relationships) == 1

    async def test_minimum_relationship_strength_is_point_six(self) -> None:
        assert MINIMUM_RELATIONSHIP_STRENGTH == 0.6


class TestDeduplicateBidirectional:
    def test_removes_reverse_duplicate_keeping_higher_strength(self) -> None:
        relationships = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
            ExtractedRelationship(
                source_entity_name="GPT-5",
                target_entity_name="OpenAI",
                relationship_type="CREATED",
                strength=0.80,
            ),
        ]
        result = deduplicate_bidirectional(relationships)
        assert len(result) == 1
        assert result[0].strength == 0.95

    def test_keeps_different_relationships_between_same_entities(self) -> None:
        relationships = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="LAUNCHED",
                strength=0.80,
            ),
        ]
        result = deduplicate_bidirectional(relationships)
        assert len(result) == 2

    def test_keeps_unrelated_relationships(self) -> None:
        relationships = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
            ExtractedRelationship(
                source_entity_name="Sam Altman",
                target_entity_name="OpenAI",
                relationship_type="LEADS",
                strength=0.90,
            ),
        ]
        result = deduplicate_bidirectional(relationships)
        assert len(result) == 2

    def test_handles_empty_list(self) -> None:
        result = deduplicate_bidirectional([])
        assert result == []

    def test_handles_single_relationship(self) -> None:
        relationships = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
        ]
        result = deduplicate_bidirectional(relationships)
        assert len(result) == 1

    def test_case_insensitive_entity_name_matching(self) -> None:
        relationships = [
            ExtractedRelationship(
                source_entity_name="openai",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
            ExtractedRelationship(
                source_entity_name="GPT-5",
                target_entity_name="OpenAI",
                relationship_type="CREATED",
                strength=0.80,
            ),
        ]
        result = deduplicate_bidirectional(relationships)
        assert len(result) == 1


class FakeCritic:
    def __init__(
        self,
        results: list[ExtractedRelationship] | None = None,
    ) -> None:
        self.calls: list[dict] = []
        self._results = results

    async def critique(
        self,
        entities: list[Entity],
        relationships: list[ExtractedRelationship],
        text: str,
    ) -> list[ExtractedRelationship]:
        self.calls.append({
            "entities": entities,
            "relationships": relationships,
            "text": text,
        })
        if self._results is not None:
            return self._results
        return relationships


class TestGraphLinkingWithCritic:
    async def test_service_applies_critic_before_storing(
        self,
        signal_repo: InMemorySignalRepository,
        populated_entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        extractor = FakeRelationshipExtractor(results=[
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="AFFILIATED_WITH",
                strength=0.90,
            ),
        ])
        critic = FakeCritic(results=[
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
                reasoning="Critic corrected to CREATED",
            ),
        ])
        service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=populated_entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=extractor,
            relationship_critic=critic,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        relationships = list(relationship_repo._relationships.values())
        assert len(relationships) == 1
        assert relationships[0].relationship_type == "CREATED"
        assert relationships[0].reasoning == "Critic corrected to CREATED"

    async def test_service_works_without_critic(
        self,
        service: GraphLinkingService,
        signal_repo: InMemorySignalRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.GRAPH_LINKING,
            "entity_ids": ["ent-1", "ent-2", "ent-3"],
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(relationship_repo._relationships) == 2
