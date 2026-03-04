from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from src.models.entity import Entity
from src.models.signal import ProcessingStatus, Signal
from src.pipeline.entities.alias_matching import merge_alias_entities
from src.pipeline.entities.grounding import ground_entities
from src.repositories.protocols import EntityRepository, SignalRepository

if TYPE_CHECKING:
    from src.pipeline.entities.embedding import EmbeddingService

ENTITY_TYPES = [
    "PERSON",
    "ORGANIZATION",
    "TECHNOLOGY",
    "CONCEPT",
    "MATERIAL",
    "PRODUCT",
    "LOCATION",
    "EVENT",
    "PUBLICATION",
]

MAX_ENTITIES = 25


@dataclass(frozen=True)
class ExtractedEntity:
    name: str
    type: str
    confidence: float


def filter_author_entities(
    entities: list[ExtractedEntity], author: str | None
) -> list[ExtractedEntity]:
    if author is None:
        return entities
    author_lower = author.lower()
    return [e for e in entities if e.name.lower() != author_lower]


def cap_entities(
    entities: list[ExtractedEntity], max_count: int
) -> list[ExtractedEntity]:
    if len(entities) <= max_count:
        return entities
    return sorted(entities, key=lambda e: e.confidence, reverse=True)[:max_count]


class EntityExtractor(Protocol):
    async def extract(
        self, text: str, entity_types: list[str]
    ) -> list[ExtractedEntity]: ...


class EntityExtractionService:
    def __init__(
        self,
        signal_repo: SignalRepository,
        entity_repo: EntityRepository,
        entity_extractor: EntityExtractor,
        embedding_service: EmbeddingService | None = None,
        entity_similarity_threshold: float = 0.85,
    ) -> None:
        self._signal_repo = signal_repo
        self._entity_repo = entity_repo
        self._entity_extractor = entity_extractor
        self._embedding_service = embedding_service
        self._entity_similarity_threshold = entity_similarity_threshold

    async def process(self, signal: Signal) -> None:
        extracted = await self._entity_extractor.extract(
            signal.raw_markdown, ENTITY_TYPES
        )

        grounded = ground_entities(extracted, signal.raw_markdown)
        grounded = filter_author_entities(grounded, signal.author)
        grounded = cap_entities(grounded, MAX_ENTITIES)
        grounded = merge_alias_entities(grounded)

        entity_ids: list[str] = []
        for extracted_entity in grounded:
            entity_id = await self._resolve_entity(extracted_entity)
            entity_ids.append(entity_id)

        signal.entity_ids = entity_ids
        signal.processing_status = ProcessingStatus.ENTITIES_RESOLVED

        await self._signal_repo.save_entity_ids(signal.id, entity_ids)
        await self._signal_repo.update_status(
            signal.id, ProcessingStatus.ENTITIES_RESOLVED.value
        )

    async def _resolve_entity(self, extracted_entity: ExtractedEntity) -> str:
        existing = await self._entity_repo.find_by_name(extracted_entity.name)

        if existing is not None and existing.id is not None:
            await self._entity_repo.merge_descriptions(
                existing.id, extracted_entity.name
            )
            return existing.id

        if self._embedding_service is not None:
            embedding = await self._embedding_service.embed(extracted_entity.name)
            similar = await self._entity_repo.find_similar_by_embedding(
                embedding, self._entity_similarity_threshold
            )
            same_type_matches = [
                e for e in similar if e.type == extracted_entity.type
            ]
            if same_type_matches and same_type_matches[0].id is not None:
                await self._entity_repo.merge_descriptions(
                    same_type_matches[0].id, extracted_entity.name
                )
                return same_type_matches[0].id

            new_entity = Entity(
                name=extracted_entity.name,
                type=extracted_entity.type,
                embedding=embedding,
            )
            return await self._entity_repo.create(new_entity)

        new_entity = Entity(
            name=extracted_entity.name,
            type=extracted_entity.type,
        )
        return await self._entity_repo.create(new_entity)
