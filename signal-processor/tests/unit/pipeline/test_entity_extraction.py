from __future__ import annotations

import pytest

from src.models.entity import Entity
from src.models.signal import ProcessingStatus
from src.pipeline.entities.service import EntityExtractionService, ExtractedEntity
from tests.conftest import InMemorySignalRepository, make_signal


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
        return []

    async def merge_descriptions(
        self, entity_id: str, new_description: str
    ) -> None:
        entity = self._entities.get(entity_id)
        if entity is not None:
            if entity.description:
                entity.description = f"{entity.description}|||{new_description}"
            else:
                entity.description = new_description
            entity.mention_count += 1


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
