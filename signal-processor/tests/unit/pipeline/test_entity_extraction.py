from __future__ import annotations

import math

import pytest
import structlog.testing

from src.models.entity import Entity
from src.models.signal import ProcessingStatus, SignalCard
from src.pipeline.entities.service import (
    ENTITY_TYPES,
    MINIMUM_SIGNAL_STRENGTH,
    DegradedContentError,
    EntityExtractionService,
    ExtractedEntity,
    LowStrengthSignalError,
    cap_entities,
    correct_org_product_types,
    disambiguate_product_person,
    filter_author_entities,
    filter_source_publication,
)
from tests.conftest import InMemorySignalRepository, make_signal
from tests.unit.pipeline.test_embedding import FakeEmbeddingService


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
        entity = self._entities.get(entity_id)
        if entity is not None:
            if new_description:
                if entity.description:
                    entity.description = f"{entity.description}|||{new_description}"
                else:
                    entity.description = new_description
            entity.mention_count += 1


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


SAMPLE_MARKDOWN = (
    "# OpenAI launches GPT-5\n\n"
    "Sam Altman announced that OpenAI has released GPT-5."
)


def _sample_entities() -> list[ExtractedEntity]:
    return [
        ExtractedEntity(
            name="OpenAI",
            type="ORGANIZATION",
            confidence=0.95,
        ),
        ExtractedEntity(
            name="GPT-5",
            type="TECHNOLOGY",
            confidence=0.92,
        ),
        ExtractedEntity(
            name="Sam Altman",
            type="PERSON",
            confidence=0.88,
        ),
    ]


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def entity_repo() -> InMemoryEntityRepository:
    return InMemoryEntityRepository()


@pytest.fixture
def extractor() -> FakeEntityExtractor:
    return FakeEntityExtractor(results=_sample_entities())


@pytest.fixture
def service(
    signal_repo: InMemorySignalRepository,
    entity_repo: InMemoryEntityRepository,
    extractor: FakeEntityExtractor,
) -> EntityExtractionService:
    return EntityExtractionService(
        signal_repo=signal_repo,
        entity_repo=entity_repo,
        entity_extractor=extractor,
    )


class TestEntityExtractionSuccess:
    async def test_updates_signal_status_to_entities_resolved(
        self,
        service: EntityExtractionService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.ENTITY_EXTRACTING, "raw_markdown": SAMPLE_MARKDOWN})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.ENTITIES_RESOLVED

    async def test_creates_entities_in_repository(
        self,
        service: EntityExtractionService,
        entity_repo: InMemoryEntityRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.ENTITY_EXTRACTING, "raw_markdown": SAMPLE_MARKDOWN})
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(entity_repo._entities) == 3

    async def test_creates_entity_with_correct_name_and_type(
        self,
        service: EntityExtractionService,
        entity_repo: InMemoryEntityRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.ENTITY_EXTRACTING, "raw_markdown": SAMPLE_MARKDOWN})
        await signal_repo.create(signal)

        await service.process(signal)

        names = {e.name for e in entity_repo._entities.values()}
        types = {e.type for e in entity_repo._entities.values()}
        assert "OpenAI" in names
        assert "GPT-5" in names
        assert "Sam Altman" in names
        assert "ORGANIZATION" in types
        assert "TECHNOLOGY" in types
        assert "PERSON" in types

    async def test_passes_raw_markdown_to_extractor(
        self,
        service: EntityExtractionService,
        signal_repo: InMemorySignalRepository,
        extractor: FakeEntityExtractor,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "# OpenAI launches GPT-5",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(extractor.calls) == 1
        assert "OpenAI launches GPT-5" in extractor.calls[0]

    async def test_populates_entity_ids_on_signal(
        self,
        service: EntityExtractionService,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.ENTITY_EXTRACTING, "raw_markdown": SAMPLE_MARKDOWN})
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(signal.entity_ids) == 3
        for entity_id in signal.entity_ids:
            assert entity_id in entity_repo._entities


class TestLowStrengthSignalTermination:
    async def test_raises_degraded_content_error_when_signal_strength_is_zero(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        extractor: FakeEntityExtractor,
    ) -> None:
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": SAMPLE_MARKDOWN,
            "card": SignalCard(
                title="Not Found",
                source_domain="example.com",
                source_url="https://example.com/404",
                signal_strength=0.0,
            ),
        })
        await signal_repo.create(signal)

        with pytest.raises(DegradedContentError):
            await service.process(signal)

        assert len(extractor.calls) == 0

    async def test_raises_when_signal_strength_below_minimum(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        extractor: FakeEntityExtractor,
    ) -> None:
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": SAMPLE_MARKDOWN,
            "card": SignalCard(
                title="Weak Signal",
                source_domain="example.com",
                source_url="https://example.com/weak",
                signal_strength=0.2,
            ),
        })
        await signal_repo.create(signal)

        with pytest.raises(LowStrengthSignalError):
            await service.process(signal)

        assert len(extractor.calls) == 0

    async def test_degraded_content_error_message_includes_url(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        extractor: FakeEntityExtractor,
    ) -> None:
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": SAMPLE_MARKDOWN,
            "url": "https://example.com/404",
            "card": SignalCard(
                title="Not Found",
                source_domain="example.com",
                source_url="https://example.com/404",
                signal_strength=0.0,
            ),
        })
        await signal_repo.create(signal)

        with pytest.raises(DegradedContentError, match=r"example\.com/404"):
            await service.process(signal)

    async def test_proceeds_when_signal_strength_at_minimum(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        extractor: FakeEntityExtractor,
    ) -> None:
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": SAMPLE_MARKDOWN,
            "card": SignalCard(
                title="Borderline Article",
                source_domain="example.com",
                source_url="https://example.com/article",
                signal_strength=MINIMUM_SIGNAL_STRENGTH,
            ),
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(extractor.calls) == 1

    async def test_raises_degraded_content_when_strength_none_and_no_description(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        extractor: FakeEntityExtractor,
    ) -> None:
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": SAMPLE_MARKDOWN,
            "card": SignalCard(
                title="Not Found",
                source_domain="example.com",
                source_url="https://example.com/404",
                signal_strength=None,
                description=None,
            ),
        })
        await signal_repo.create(signal)

        with pytest.raises(DegradedContentError):
            await service.process(signal)

        assert len(extractor.calls) == 0

    async def test_raises_degraded_content_when_strength_none_and_empty_description(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        extractor: FakeEntityExtractor,
    ) -> None:
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": SAMPLE_MARKDOWN,
            "card": SignalCard(
                title="Not Found",
                source_domain="example.com",
                source_url="https://example.com/404",
                signal_strength=None,
                description="",
            ),
        })
        await signal_repo.create(signal)

        with pytest.raises(DegradedContentError):
            await service.process(signal)

        assert len(extractor.calls) == 0

    async def test_advances_when_strength_none_but_has_description(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        extractor: FakeEntityExtractor,
    ) -> None:
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": SAMPLE_MARKDOWN,
            "card": SignalCard(
                title="Unusual Article",
                source_domain="example.com",
                source_url="https://example.com/article",
                signal_strength=None,
                description="A real article with content but no strength rating.",
            ),
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(extractor.calls) == 0
        assert signal.entity_ids == []

    async def test_proceeds_with_extraction_when_signal_strength_is_positive(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        extractor: FakeEntityExtractor,
    ) -> None:
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": SAMPLE_MARKDOWN,
            "card": SignalCard(
                title="Real Article",
                source_domain="example.com",
                source_url="https://example.com/article",
                signal_strength=0.7,
            ),
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(extractor.calls) == 1

    async def test_proceeds_with_extraction_when_card_is_none(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
        extractor: FakeEntityExtractor,
    ) -> None:
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": SAMPLE_MARKDOWN,
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(extractor.calls) == 1


class TestEntityResolution:
    async def test_merges_with_existing_entity_by_name(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        existing = Entity(name="OpenAI", type="ORGANIZATION", description="AI company")
        await entity_repo.create(existing)

        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ])

        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({"processing_status": ProcessingStatus.ENTITY_EXTRACTING, "raw_markdown": SAMPLE_MARKDOWN})
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(entity_repo._entities) == 1
        entity = next(iter(entity_repo._entities.values()))
        assert entity.mention_count == 2

    async def test_creates_new_entity_when_no_match_found(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        existing = Entity(name="Google", type="ORGANIZATION", description="Search company")
        await entity_repo.create(existing)

        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ])

        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({"processing_status": ProcessingStatus.ENTITY_EXTRACTING, "raw_markdown": SAMPLE_MARKDOWN})
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(entity_repo._entities) == 2
        names = {e.name for e in entity_repo._entities.values()}
        assert "Google" in names
        assert "OpenAI" in names


class TestEntityExtractionWithNoEntities:
    async def test_still_transitions_to_entities_resolved_with_no_entities(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=[])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({"processing_status": ProcessingStatus.ENTITY_EXTRACTING, "raw_markdown": SAMPLE_MARKDOWN})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.ENTITIES_RESOLVED


class TestEntityExtractionErrorHandling:
    async def test_raises_when_extractor_fails(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        extractor = FakeEntityExtractor(error=RuntimeError("GLiNER model failed"))
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({"processing_status": ProcessingStatus.ENTITY_EXTRACTING, "raw_markdown": SAMPLE_MARKDOWN})
        await signal_repo.create(signal)

        with pytest.raises(RuntimeError, match="GLiNER model failed"):
            await service.process(signal)


class TestEntityGroundingIntegration:
    async def test_filters_hallucinated_entities_not_in_source_text(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="Hallucinated Corp", type="ORGANIZATION", confidence=0.70),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "OpenAI released a new model for developers.",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(entity_repo._entities) == 1
        names = {e.name for e in entity_repo._entities.values()}
        assert "OpenAI" in names
        assert "Hallucinated Corp" not in names


class TestPublicationEntityType:
    def test_publication_in_entity_types(self) -> None:
        assert "PUBLICATION" in ENTITY_TYPES

    def test_entity_types_still_contains_original_types(self) -> None:
        for original_type in [
            "PERSON", "ORGANIZATION", "TECHNOLOGY", "CONCEPT",
            "MATERIAL", "PRODUCT", "LOCATION", "EVENT",
        ]:
            assert original_type in ENTITY_TYPES


class TestOrganismAndDiseaseEntityTypes:
    def test_organism_in_entity_types(self) -> None:
        assert "ORGANISM" in ENTITY_TYPES

    def test_disease_in_entity_types(self) -> None:
        assert "DISEASE" in ENTITY_TYPES

    def test_total_entity_type_count(self) -> None:
        assert len(ENTITY_TYPES) == 11


class TestFilterAuthorEntities:
    def test_removes_entity_matching_author(self) -> None:
        entities = [
            ExtractedEntity(name="John Smith", type="PERSON", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_author_entities(entities, "John Smith")
        assert len(result) == 1
        assert result[0].name == "OpenAI"

    def test_case_insensitive_matching(self) -> None:
        entities = [
            ExtractedEntity(name="John Smith", type="PERSON", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_author_entities(entities, "john smith")
        assert len(result) == 1
        assert result[0].name == "OpenAI"

    def test_returns_all_when_author_is_none(self) -> None:
        entities = [
            ExtractedEntity(name="John Smith", type="PERSON", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_author_entities(entities, None)
        assert len(result) == 2

    def test_does_not_filter_non_matching_entities(self) -> None:
        entities = [
            ExtractedEntity(name="Sam Altman", type="PERSON", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_author_entities(entities, "John Smith")
        assert len(result) == 2

    def test_returns_empty_list_when_all_match_author(self) -> None:
        entities = [
            ExtractedEntity(name="John Smith", type="PERSON", confidence=0.90),
        ]
        result = filter_author_entities(entities, "John Smith")
        assert len(result) == 0


class TestCapEntities:
    def test_limits_to_max_count(self) -> None:
        entities = [
            ExtractedEntity(name=f"Entity-{i}", type="CONCEPT", confidence=0.5 + i * 0.01)
            for i in range(30)
        ]
        result = cap_entities(entities, 25)
        assert len(result) == 25

    def test_keeps_highest_confidence_entities(self) -> None:
        entities = [
            ExtractedEntity(name="Low", type="CONCEPT", confidence=0.50),
            ExtractedEntity(name="High", type="CONCEPT", confidence=0.99),
            ExtractedEntity(name="Medium", type="CONCEPT", confidence=0.75),
        ]
        result = cap_entities(entities, 2)
        names = {e.name for e in result}
        assert "High" in names
        assert "Medium" in names
        assert "Low" not in names

    def test_passes_through_unchanged_when_under_limit(self) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="GPT-5", type="TECHNOLOGY", confidence=0.90),
        ]
        result = cap_entities(entities, 25)
        assert len(result) == 2

    def test_passes_through_unchanged_when_at_limit(self) -> None:
        entities = [
            ExtractedEntity(name=f"Entity-{i}", type="CONCEPT", confidence=0.80)
            for i in range(25)
        ]
        result = cap_entities(entities, 25)
        assert len(result) == 25


class TestFilterAuthorPartialMatch:
    def test_filters_person_with_middle_name_added(self) -> None:
        entities = [
            ExtractedEntity(name="Jane Q. Reporter", type="PERSON", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_author_entities(entities, "Jane Reporter")
        assert len(result) == 1
        assert result[0].name == "OpenAI"

    def test_filters_person_with_middle_initial_in_author(self) -> None:
        entities = [
            ExtractedEntity(name="Jane Reporter", type="PERSON", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_author_entities(entities, "Jane Q. Reporter")
        assert len(result) == 1
        assert result[0].name == "OpenAI"

    def test_keeps_different_person_with_same_last_name(self) -> None:
        entities = [
            ExtractedEntity(name="Bob Reporter", type="PERSON", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_author_entities(entities, "Jane Reporter")
        assert len(result) == 2

    def test_keeps_different_person_with_same_first_name(self) -> None:
        entities = [
            ExtractedEntity(name="Jane Smith", type="PERSON", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_author_entities(entities, "Jane Reporter")
        assert len(result) == 2

    def test_partial_match_only_applies_to_person_entities(self) -> None:
        entities = [
            ExtractedEntity(name="Jane Q. Reporter", type="ORGANIZATION", confidence=0.90),
        ]
        result = filter_author_entities(entities, "Jane Reporter")
        assert len(result) == 1

    def test_single_word_author_uses_exact_match_only(self) -> None:
        entities = [
            ExtractedEntity(name="Jane Reuters", type="PERSON", confidence=0.90),
        ]
        result = filter_author_entities(entities, "Reuters")
        assert len(result) == 1

    def test_single_word_entity_uses_exact_match_only(self) -> None:
        entities = [
            ExtractedEntity(name="Reporter", type="PERSON", confidence=0.90),
        ]
        result = filter_author_entities(entities, "Jane Reporter")
        assert len(result) == 1


class TestFilterSourcePublication:
    def test_filters_publication_matching_domain(self) -> None:
        entities = [
            ExtractedEntity(name="The New York Times", type="PUBLICATION", confidence=0.85),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_source_publication(entities, "nytimes.com")
        assert len(result) == 1
        assert result[0].name == "OpenAI"

    def test_filters_exact_domain_match(self) -> None:
        entities = [
            ExtractedEntity(name="Reuters", type="PUBLICATION", confidence=0.85),
        ]
        result = filter_source_publication(entities, "reuters.com")
        assert len(result) == 0

    def test_filters_domain_with_www_prefix(self) -> None:
        entities = [
            ExtractedEntity(name="Ars Technica", type="PUBLICATION", confidence=0.85),
        ]
        result = filter_source_publication(entities, "www.arstechnica.com")
        assert len(result) == 0

    def test_filters_domain_with_country_tld(self) -> None:
        entities = [
            ExtractedEntity(name="BBC News", type="PUBLICATION", confidence=0.85),
        ]
        result = filter_source_publication(entities, "bbc.co.uk")
        assert len(result) == 0

    def test_keeps_non_publication_entities(self) -> None:
        entities = [
            ExtractedEntity(name="Reuters", type="ORGANIZATION", confidence=0.85),
        ]
        result = filter_source_publication(entities, "reuters.com")
        assert len(result) == 1

    def test_keeps_unrelated_publication(self) -> None:
        entities = [
            ExtractedEntity(name="Nature", type="PUBLICATION", confidence=0.90),
        ]
        result = filter_source_publication(entities, "nytimes.com")
        assert len(result) == 1

    def test_returns_all_when_domain_is_empty(self) -> None:
        entities = [
            ExtractedEntity(name="Reuters", type="PUBLICATION", confidence=0.85),
        ]
        result = filter_source_publication(entities, "")
        assert len(result) == 1

    def test_handles_the_verge_domain_match(self) -> None:
        entities = [
            ExtractedEntity(name="The Verge", type="PUBLICATION", confidence=0.85),
        ]
        result = filter_source_publication(entities, "theverge.com")
        assert len(result) == 0

    def test_skips_very_short_domain_slugs(self) -> None:
        entities = [
            ExtractedEntity(name="The Economist", type="PUBLICATION", confidence=0.85),
        ]
        result = filter_source_publication(entities, "t.co")
        assert len(result) == 1


class TestSourcePublicationIntegration:
    async def test_service_excludes_source_publication(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(name="The New York Times", type="PUBLICATION", confidence=0.85),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "The New York Times reports that OpenAI released a new model.",
            "domain": "nytimes.com",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        names = {e.name for e in entity_repo._entities.values()}
        assert "The New York Times" not in names
        assert "OpenAI" in names

    async def test_service_keeps_unrelated_publication(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(name="Nature", type="PUBLICATION", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "Nature published a study on AI, with OpenAI contributing.",
            "domain": "nytimes.com",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        names = {e.name for e in entity_repo._entities.values()}
        assert "Nature" in names
        assert "OpenAI" in names


class TestCorrectOrgProductTypes:
    def test_corrects_product_with_inc_suffix_to_organization(self) -> None:
        entities = [
            ExtractedEntity(name="Acme Inc.", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"
        assert result[0].name == "Acme Inc."

    def test_corrects_product_with_corp_suffix(self) -> None:
        entities = [
            ExtractedEntity(name="Stark Corp", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"

    def test_corrects_product_with_ltd_suffix(self) -> None:
        entities = [
            ExtractedEntity(name="DeepMind Ltd", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"

    def test_corrects_product_with_gmbh_suffix(self) -> None:
        entities = [
            ExtractedEntity(name="Siemens GmbH", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"

    def test_corrects_product_with_partners_suffix(self) -> None:
        entities = [
            ExtractedEntity(name="Sequoia Capital Partners", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"

    def test_corrects_product_with_holdings_suffix(self) -> None:
        entities = [
            ExtractedEntity(name="Alphabet Holdings", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"

    def test_corrects_product_with_foundation_suffix(self) -> None:
        entities = [
            ExtractedEntity(name="Linux Foundation", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"

    def test_corrects_product_with_university_suffix(self) -> None:
        entities = [
            ExtractedEntity(name="Stanford University", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"

    def test_keeps_genuine_product_unchanged(self) -> None:
        entities = [
            ExtractedEntity(name="GPT-4", type="PRODUCT", confidence=0.95),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "PRODUCT"

    def test_keeps_organization_type_unchanged(self) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"

    def test_keeps_non_product_types_unchanged(self) -> None:
        entities = [
            ExtractedEntity(name="Machine Learning", type="CONCEPT", confidence=0.85),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "CONCEPT"

    def test_case_insensitive_suffix_matching(self) -> None:
        entities = [
            ExtractedEntity(name="Acme INC", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"

    def test_preserves_confidence(self) -> None:
        entities = [
            ExtractedEntity(name="Acme Inc.", type="PRODUCT", confidence=0.87),
        ]
        result = correct_org_product_types(entities)
        assert result[0].confidence == 0.87

    def test_handles_empty_list(self) -> None:
        result = correct_org_product_types([])
        assert result == []

    def test_corrects_product_with_llc_suffix(self) -> None:
        entities = [
            ExtractedEntity(name="Acme LLC", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"

    def test_corrects_product_with_group_suffix(self) -> None:
        entities = [
            ExtractedEntity(name="SoftBank Group", type="PRODUCT", confidence=0.90),
        ]
        result = correct_org_product_types(entities)
        assert result[0].type == "ORGANIZATION"


class TestDisambiguateProductPerson:
    def test_corrects_claude_from_person_to_product(self) -> None:
        entities = [
            ExtractedEntity(name="Claude", type="PERSON", confidence=0.85),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "PRODUCT"
        assert result[0].name == "Claude"

    def test_corrects_alexa_from_person_to_product(self) -> None:
        entities = [
            ExtractedEntity(name="Alexa", type="PERSON", confidence=0.80),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "PRODUCT"

    def test_corrects_siri_from_person_to_product(self) -> None:
        entities = [
            ExtractedEntity(name="Siri", type="PERSON", confidence=0.80),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "PRODUCT"

    def test_corrects_cortana_from_person_to_product(self) -> None:
        entities = [
            ExtractedEntity(name="Cortana", type="PERSON", confidence=0.80),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "PRODUCT"

    def test_corrects_gemini_from_person_to_product(self) -> None:
        entities = [
            ExtractedEntity(name="Gemini", type="PERSON", confidence=0.80),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "PRODUCT"

    def test_corrects_copilot_from_person_to_product(self) -> None:
        entities = [
            ExtractedEntity(name="Copilot", type="PERSON", confidence=0.80),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "PRODUCT"

    def test_case_insensitive_matching(self) -> None:
        entities = [
            ExtractedEntity(name="claude", type="PERSON", confidence=0.85),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "PRODUCT"

    def test_keeps_real_person_unchanged(self) -> None:
        entities = [
            ExtractedEntity(name="Elon Musk", type="PERSON", confidence=0.95),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "PERSON"

    def test_keeps_organization_unchanged(self) -> None:
        entities = [
            ExtractedEntity(name="Anthropic", type="ORGANIZATION", confidence=0.95),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "ORGANIZATION"

    def test_keeps_product_already_typed_correctly(self) -> None:
        entities = [
            ExtractedEntity(name="Claude", type="PRODUCT", confidence=0.90),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "PRODUCT"

    def test_preserves_confidence(self) -> None:
        entities = [
            ExtractedEntity(name="Claude", type="PERSON", confidence=0.87),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].confidence == 0.87

    def test_handles_empty_list(self) -> None:
        result = disambiguate_product_person([])
        assert result == []

    def test_handles_mixed_list(self) -> None:
        entities = [
            ExtractedEntity(name="Claude", type="PERSON", confidence=0.85),
            ExtractedEntity(name="Elon Musk", type="PERSON", confidence=0.95),
            ExtractedEntity(name="Anthropic", type="ORGANIZATION", confidence=0.92),
        ]
        result = disambiguate_product_person(entities)
        assert result[0].type == "PRODUCT"
        assert result[0].name == "Claude"
        assert result[1].type == "PERSON"
        assert result[1].name == "Elon Musk"
        assert result[2].type == "ORGANIZATION"
        assert result[2].name == "Anthropic"


class TestDisambiguateProductPersonIntegration:
    async def test_service_disambiguates_ai_product_typed_as_person(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(name="Claude", type="PERSON", confidence=0.85),
            ExtractedEntity(name="Anthropic", type="ORGANIZATION", confidence=0.95),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "Anthropic released Claude, their latest AI assistant.",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        entities = list(entity_repo._entities.values())
        claude_entity = next(e for e in entities if e.name == "Claude")
        assert claude_entity.type == "PRODUCT"


class TestOrgProductCorrectionIntegration:
    async def test_service_corrects_mistyped_companies(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(name="Sequoia Capital", type="PRODUCT", confidence=0.90),
            ExtractedEntity(name="GPT-5", type="PRODUCT", confidence=0.92),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "Sequoia Capital invested in the GPT-5 project.",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        entities = list(entity_repo._entities.values())
        sequoia = next(e for e in entities if e.name == "Sequoia Capital")
        gpt5 = next(e for e in entities if e.name == "GPT-5")
        assert sequoia.type == "ORGANIZATION"
        assert gpt5.type == "PRODUCT"


class TestGenericBlocklistIntegration:
    async def test_service_filters_generic_entities(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(name="sensor", type="TECHNOLOGY", confidence=0.85),
            ExtractedEntity(name="platform", type="PRODUCT", confidence=0.75),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "The sensor platform was built by OpenAI.",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        names = {e.name for e in entity_repo._entities.values()}
        assert "sensor" not in names
        assert "platform" not in names
        assert "OpenAI" in names


class TestAuthorFilteringIntegration:
    async def test_service_excludes_author_entity(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(name="Jane Reporter", type="PERSON", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "Jane Reporter writes about OpenAI and their new model.",
            "author": "Jane Reporter",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        names = {e.name for e in entity_repo._entities.values()}
        assert "Jane Reporter" not in names
        assert "OpenAI" in names


class TestEntityCapIntegration:
    async def test_service_caps_entities_at_max(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        many_entities = [
            ExtractedEntity(
                name=f"Entity{i}",
                type="CONCEPT",
                confidence=0.70 + i * 0.005,
            )
            for i in range(30)
        ]
        text_with_all = " ".join(f"Entity{i}" for i in range(30))

        extractor = FakeEntityExtractor(results=many_entities)
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": text_with_all,
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(entity_repo._entities) == 25


class TestEmbeddingEntityResolution:
    async def test_resolves_entity_by_embedding_when_name_differs(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        entity_repo = InMemoryEntityRepository()
        similar_embedding = [0.9, 0.1, 0.0]
        existing = Entity(
            name="MHD",
            type="CONCEPT",
            description="magnetohydrodynamics",
            embedding=similar_embedding,
        )
        await entity_repo.create(existing)

        embedding_service = FakeEmbeddingService(
            embeddings={"magnetohydrodynamics": [0.89, 0.11, 0.01]}
        )
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(
                name="magnetohydrodynamics",
                type="CONCEPT",
                confidence=0.85,
            ),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
            embedding_service=embedding_service,
            entity_similarity_threshold=0.85,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "Research on magnetohydrodynamics continues to advance.",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(entity_repo._entities) == 1
        entity = next(iter(entity_repo._entities.values()))
        assert entity.mention_count == 2

    async def test_falls_back_to_create_when_no_embedding_match(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        entity_repo = InMemoryEntityRepository()

        embedding_service = FakeEmbeddingService(
            embeddings={"OpenAI": [0.5, 0.5, 0.0]}
        )
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(
                name="OpenAI",
                type="ORGANIZATION",
                confidence=0.95,
            ),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
            embedding_service=embedding_service,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "OpenAI released a new model.",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(entity_repo._entities) == 1
        entity = next(iter(entity_repo._entities.values()))
        assert entity.embedding == [0.5, 0.5, 0.0]

    async def test_skips_embedding_when_service_not_provided(
        self,
        signal_repo: InMemorySignalRepository,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(
                name="OpenAI",
                type="ORGANIZATION",
                confidence=0.95,
            ),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "OpenAI released a new model.",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(entity_repo._entities) == 1
        entity = next(iter(entity_repo._entities.values()))
        assert entity.embedding is None

    async def test_embedding_match_filtered_by_type(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        entity_repo = InMemoryEntityRepository()
        similar_embedding = [0.9, 0.1, 0.0]
        existing = Entity(
            name="MHD",
            type="CONCEPT",
            description="magnetohydrodynamics",
            embedding=similar_embedding,
        )
        await entity_repo.create(existing)

        embedding_service = FakeEmbeddingService(
            embeddings={"MHD Corp": [0.89, 0.11, 0.01]}
        )
        extractor = FakeEntityExtractor(results=[
            ExtractedEntity(
                name="MHD Corp",
                type="ORGANIZATION",
                confidence=0.85,
            ),
        ])
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
            embedding_service=embedding_service,
            entity_similarity_threshold=0.85,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "MHD Corp announced a new partnership.",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(entity_repo._entities) == 2


METRICS_MARKDOWN = (
    "OpenAI launched GPT-5 in partnership with Microsoft. "
    "Sam Altman leads the sensor initiative at Acme Labs Inc."
)


def _metrics_entities() -> list[ExtractedEntity]:
    return [
        ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ExtractedEntity(name="GPT-5", type="TECHNOLOGY", confidence=0.92),
        ExtractedEntity(name="Sam Altman", type="PERSON", confidence=0.88),
        ExtractedEntity(name="Microsoft", type="ORGANIZATION", confidence=0.85),
    ]


def _find_summary_event(captured: list[dict]) -> dict | None:
    return next(
        (log for log in captured if log.get("event") == "entity_extraction_summary"),
        None,
    )


class TestEntityExtractionSummaryMetrics:
    async def test_emits_summary_with_extracted_and_final_counts(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        entities = _metrics_entities()
        extractor = FakeEntityExtractor(results=entities)
        entity_repo = InMemoryEntityRepository()
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": METRICS_MARKDOWN,
            "card": SignalCard(
                title="Test",
                source_domain="example.com",
                source_url="https://example.com/test",
                signal_strength=0.8,
            ),
        })
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await service.process(signal)

        summary = _find_summary_event(captured)
        assert summary is not None
        assert summary["extracted_count"] == 4
        assert summary["final_count"] == 4

    async def test_reports_grounding_rejected_count(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="Anthropic", type="ORGANIZATION", confidence=0.90),
            ExtractedEntity(name="Nonexistent Corp", type="ORGANIZATION", confidence=0.80),
        ]
        extractor = FakeEntityExtractor(results=entities)
        entity_repo = InMemoryEntityRepository()
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "OpenAI released a new model today.",
            "card": SignalCard(
                title="Test",
                source_domain="example.com",
                source_url="https://example.com/test",
                signal_strength=0.8,
            ),
        })
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await service.process(signal)

        summary = _find_summary_event(captured)
        assert summary is not None
        assert summary["grounding_rejected_count"] == 2

    async def test_reports_author_filtered_count(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="Jane Smith", type="PERSON", confidence=0.88),
        ]
        extractor = FakeEntityExtractor(results=entities)
        entity_repo = InMemoryEntityRepository()
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "OpenAI announced by Jane Smith in a new report.",
            "author": "Jane Smith",
            "card": SignalCard(
                title="Test",
                source_domain="example.com",
                source_url="https://example.com/test",
                signal_strength=0.8,
            ),
        })
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await service.process(signal)

        summary = _find_summary_event(captured)
        assert summary is not None
        assert summary["author_filtered_count"] == 1

    async def test_reports_blocklist_filtered_count(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="sensor", type="TECHNOLOGY", confidence=0.80),
        ]
        extractor = FakeEntityExtractor(results=entities)
        entity_repo = InMemoryEntityRepository()
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "OpenAI built a new sensor for detection.",
            "card": SignalCard(
                title="Test",
                source_domain="example.com",
                source_url="https://example.com/test",
                signal_strength=0.8,
            ),
        })
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await service.process(signal)

        summary = _find_summary_event(captured)
        assert summary is not None
        assert summary["blocklist_filtered_count"] == 1

    async def test_reports_type_corrected_count(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        entities = [
            ExtractedEntity(name="Acme Labs Inc", type="PRODUCT", confidence=0.85),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        extractor = FakeEntityExtractor(results=entities)
        entity_repo = InMemoryEntityRepository()
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": "Acme Labs Inc and OpenAI formed a partnership.",
            "card": SignalCard(
                title="Test",
                source_domain="example.com",
                source_url="https://example.com/test",
                signal_strength=0.8,
            ),
        })
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await service.process(signal)

        summary = _find_summary_event(captured)
        assert summary is not None
        assert summary["type_corrected_count"] == 1

    async def test_reports_capped_count_when_exceeding_max_entities(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        names = [f"Entity{i}" for i in range(30)]
        markdown = " ".join(names) + " are all mentioned here."
        entities = [
            ExtractedEntity(name=name, type="ORGANIZATION", confidence=0.9 - i * 0.01)
            for i, name in enumerate(names)
        ]
        extractor = FakeEntityExtractor(results=entities)
        entity_repo = InMemoryEntityRepository()
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": markdown,
            "card": SignalCard(
                title="Test",
                source_domain="example.com",
                source_url="https://example.com/test",
                signal_strength=0.8,
            ),
        })
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await service.process(signal)

        summary = _find_summary_event(captured)
        assert summary is not None
        assert summary["capped_count"] == 5

    async def test_no_summary_for_null_strength_early_return(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=_metrics_entities())
        entity_repo = InMemoryEntityRepository()
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": METRICS_MARKDOWN,
            "card": SignalCard(
                title="Test",
                source_domain="example.com",
                source_url="https://example.com/test",
                signal_strength=None,
                description="Has content so it advances with empty entities.",
            ),
        })
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await service.process(signal)

        summary = _find_summary_event(captured)
        assert summary is None

    async def test_no_summary_for_low_strength_signal(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        extractor = FakeEntityExtractor(results=_metrics_entities())
        entity_repo = InMemoryEntityRepository()
        service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=extractor,
        )
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "raw_markdown": METRICS_MARKDOWN,
            "card": SignalCard(
                title="Test",
                source_domain="example.com",
                source_url="https://example.com/test",
                signal_strength=0.1,
            ),
        })
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            with pytest.raises(LowStrengthSignalError):
                await service.process(signal)

        summary = _find_summary_event(captured)
        assert summary is None
