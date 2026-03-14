from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

import structlog

from src.models.entity import Entity, EntityRelationship
from src.models.signal import ProcessingStatus, Signal
from src.pipeline.graph.direction_validation import validate_relationship_direction
from src.pipeline.graph.relationship_types import normalize_relationship_type
from src.repositories.protocols import (
    EntityRepository,
    RelationshipRepository,
    SignalRepository,
)

if TYPE_CHECKING:
    from src.pipeline.graph.critic import RelationshipCritic

logger = structlog.get_logger()

MINIMUM_RELATIONSHIP_STRENGTH = 0.6


def deduplicate_bidirectional(
    relationships: list[ExtractedRelationship],
) -> list[ExtractedRelationship]:
    seen: dict[tuple[str, str, str], ExtractedRelationship] = {}

    for rel in relationships:
        source_lower = rel.source_entity_name.lower()
        target_lower = rel.target_entity_name.lower()
        rel_type = rel.relationship_type

        pair = tuple(sorted((source_lower, target_lower)))
        key = (pair[0], pair[1], rel_type)

        existing = seen.get(key)
        if existing is None or rel.strength > existing.strength:
            seen[key] = rel

    return list(seen.values())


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
        relationship_critic: RelationshipCritic | None = None,
    ) -> None:
        self._signal_repo = signal_repo
        self._entity_repo = entity_repo
        self._relationship_repo = relationship_repo
        self._relationship_extractor = relationship_extractor
        self._critic = relationship_critic

    async def process(self, signal: Signal) -> None:
        entities = await self._entity_repo.get_by_ids(signal.entity_ids)

        if entities:
            extracted = await self._relationship_extractor.extract(
                signal.raw_markdown, entities
            )
            if self._critic is not None:
                extracted = await self._critic.critique(
                    entities, extracted, signal.raw_markdown
                )
            extracted = deduplicate_bidirectional(extracted)
            await self._store_relationships(extracted, entities, signal.id)

        await self._signal_repo.update_status(
            signal.id, ProcessingStatus.GRAPH_LINKED.value
        )
        signal.processing_status = ProcessingStatus.GRAPH_LINKED

    async def _store_relationships(
        self,
        extracted: list[ExtractedRelationship],
        entities: list[Entity],
        signal_id: str,
    ) -> None:
        name_to_id = {
            entity.name.lower(): entity.id
            for entity in entities
            if entity.id is not None
        }
        name_to_type = {
            entity.name.lower(): entity.type
            for entity in entities
        }

        stored_count = 0
        skipped_count = 0
        relationship_descriptions: list[str] = []

        for rel in extracted:
            if rel.strength < MINIMUM_RELATIONSHIP_STRENGTH:
                skipped_count += 1
                continue

            source_id = name_to_id.get(rel.source_entity_name.lower())
            target_id = name_to_id.get(rel.target_entity_name.lower())

            if source_id is None or target_id is None:
                skipped_count += 1
                logger.warning(
                    "relationship_entity_not_found",
                    signal_id=signal_id,
                    source_name=rel.source_entity_name,
                    target_name=rel.target_entity_name,
                    source_found=source_id is not None,
                    target_found=target_id is not None,
                    available_names=sorted(name_to_id.keys()),
                )
                continue

            if source_id == target_id:
                skipped_count += 1
                logger.warning(
                    "self_referential_relationship_skipped",
                    signal_id=signal_id,
                    entity_name=rel.source_entity_name,
                    relationship_type=rel.relationship_type,
                )
                continue

            normalized_type = normalize_relationship_type(rel.relationship_type)

            source_entity_type = name_to_type.get(rel.source_entity_name.lower(), "")
            target_entity_type = name_to_type.get(rel.target_entity_name.lower(), "")

            direction = validate_relationship_direction(
                normalized_type, source_entity_type, target_entity_type
            )

            if direction.swapped:
                source_id, target_id = target_id, source_id

            relationship = EntityRelationship(
                source_entity_id=source_id,
                target_entity_id=target_id,
                relationship_type=normalized_type,
                strength=rel.strength,
                reasoning=rel.reasoning,
                signal_id=signal_id,
            )
            await self._relationship_repo.create(relationship)
            stored_count += 1

            if direction.swapped:
                description_source = rel.target_entity_name
                description_target = rel.source_entity_name
            else:
                description_source = rel.source_entity_name
                description_target = rel.target_entity_name
            relationship_descriptions.append(
                f"{description_source} {normalized_type} {description_target}"
            )

        if relationship_descriptions:
            await self._signal_repo.save_relationship_text(
                signal_id, ", ".join(relationship_descriptions)
            )

        logger.info(
            "graph_linking_complete",
            signal_id=signal_id,
            extracted_count=len(extracted),
            stored_count=stored_count,
            skipped_count=skipped_count,
        )
