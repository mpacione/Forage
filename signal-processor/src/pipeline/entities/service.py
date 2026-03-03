from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.models.entity import Entity
from src.models.signal import ProcessingStatus, Signal
from src.pipeline.entities.grounding import ground_entities
from src.repositories.protocols import EntityRepository, SignalRepository

ENTITY_TYPES = [
    "PERSON",
    "ORGANIZATION",
    "TECHNOLOGY",
    "CONCEPT",
    "MATERIAL",
    "PRODUCT",
    "LOCATION",
    "EVENT",
]


@dataclass(frozen=True)
class ExtractedEntity:
    name: str
    type: str
    confidence: float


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
    ) -> None:
        self._signal_repo = signal_repo
        self._entity_repo = entity_repo
        self._entity_extractor = entity_extractor

    async def process(self, signal: Signal) -> None:
        extracted = await self._entity_extractor.extract(
            signal.raw_markdown, ENTITY_TYPES
        )

        grounded = ground_entities(extracted, signal.raw_markdown)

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

        new_entity = Entity(
            name=extracted_entity.name,
            type=extracted_entity.type,
        )
        return await self._entity_repo.create(new_entity)
