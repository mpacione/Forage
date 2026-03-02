from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.models.entity import Entity
from src.models.signal import ProcessingStatus, Signal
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

        for extracted_entity in extracted:
            await self._resolve_entity(extracted_entity)

        signal.processing_status = ProcessingStatus.ENTITIES_RESOLVED
        await self._signal_repo.update_status(
            signal.id, ProcessingStatus.ENTITIES_RESOLVED.value
        )

    async def _resolve_entity(self, extracted_entity: ExtractedEntity) -> None:
        existing = await self._entity_repo.find_by_name(extracted_entity.name)

        if existing is not None and existing.id is not None:
            await self._entity_repo.merge_descriptions(
                existing.id, extracted_entity.name
            )
            return

        new_entity = Entity(
            name=extracted_entity.name,
            type=extracted_entity.type,
        )
        await self._entity_repo.create(new_entity)
