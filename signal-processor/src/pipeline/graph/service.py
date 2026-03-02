from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.models.entity import Entity, EntityRelationship
from src.models.signal import ProcessingStatus, Signal
from src.repositories.protocols import (
    EntityRepository,
    RelationshipRepository,
    SignalRepository,
)


@dataclass(frozen=True)
class ExtractedRelationship:
    source_entity_name: str
    target_entity_name: str
    relationship_type: str
    strength: float
    reasoning: str | None = None


class RelationshipExtractor(Protocol):
    async def extract(
        self, text: str, entities: list[Entity]
    ) -> list[ExtractedRelationship]: ...


class GraphLinkingService:
    def __init__(
        self,
        signal_repo: SignalRepository,
        entity_repo: EntityRepository,
        relationship_repo: RelationshipRepository,
        relationship_extractor: RelationshipExtractor,
    ) -> None:
        self._signal_repo = signal_repo
        self._entity_repo = entity_repo
        self._relationship_repo = relationship_repo
        self._relationship_extractor = relationship_extractor

    async def process(self, signal: Signal) -> None:
        entities = await self._entity_repo.get_by_ids(signal.entity_ids)

        if entities:
            extracted = await self._relationship_extractor.extract(
                signal.raw_markdown, entities
            )
            await self._store_relationships(extracted, entities)

        signal.processing_status = ProcessingStatus.GRAPH_LINKED
        await self._signal_repo.update_status(
            signal.id, ProcessingStatus.GRAPH_LINKED.value
        )

    async def _store_relationships(
        self,
        extracted: list[ExtractedRelationship],
        entities: list[Entity],
    ) -> None:
        name_to_id = {
            entity.name.lower(): entity.id
            for entity in entities
            if entity.id is not None
        }

        for rel in extracted:
            source_id = name_to_id.get(rel.source_entity_name.lower())
            target_id = name_to_id.get(rel.target_entity_name.lower())

            if source_id is None or target_id is None:
                continue

            relationship = EntityRelationship(
                source_entity_id=source_id,
                target_entity_id=target_id,
                relationship_type=rel.relationship_type,
                strength=rel.strength,
                reasoning=rel.reasoning,
            )
            await self._relationship_repo.create(relationship)
