from __future__ import annotations

from datetime import UTC, datetime

import structlog

from src.batch.community_detection import compute_community_profile
from src.llm.json_utils import extract_json
from src.models.entity import Entity, EntityRelationship
from src.models.signal import Signal
from src.prompts.loader import load_prompt
from src.repositories.protocols import (
    CommunityRepository,
    EntityRepository,
    LLMClient,
    RelationshipRepository,
    SignalRepository,
)

logger = structlog.get_logger()

MAX_SIGNAL_CONTEXT = 20


def _format_entities(entities: list[Entity]) -> str:
    if not entities:
        return "No entities."

    lines = []
    for entity in entities:
        lines.append(f"- {entity.name} ({entity.type})")
    return "\n".join(lines)


def _format_relationships(
    relationships: list[EntityRelationship],
    entity_id_to_name: dict[str, str],
) -> str:
    if not relationships:
        return "No relationships identified."

    lines = []
    for rel in relationships:
        source_name = entity_id_to_name.get(rel.source_entity_id, rel.source_entity_id)
        target_name = entity_id_to_name.get(rel.target_entity_id, rel.target_entity_id)
        lines.append(
            f"- {source_name} --[{rel.relationship_type}]--> {target_name}"
        )
    return "\n".join(lines)


def _format_signals(signals: list[Signal], max_count: int = MAX_SIGNAL_CONTEXT) -> str:
    if not signals:
        return "No signals."

    lines = []
    for signal in signals[:max_count]:
        if signal.card is not None:
            topics = ", ".join(signal.card.topics) if signal.card.topics else "N/A"
            lines.append(
                f"- {signal.card.title} ({signal.domain}) [Topics: {topics}]"
            )
        else:
            lines.append(f"- {signal.url} ({signal.domain})")
    return "\n".join(lines)


class CommunityEnrichmentService:
    def __init__(
        self,
        community_repo: CommunityRepository,
        signal_repo: SignalRepository,
        entity_repo: EntityRepository,
        relationship_repo: RelationshipRepository,
        llm_client: LLMClient,
        model: str = "anthropic/claude-sonnet-4-6",
    ) -> None:
        self._community_repo = community_repo
        self._signal_repo = signal_repo
        self._entity_repo = entity_repo
        self._relationship_repo = relationship_repo
        self._llm_client = llm_client
        self._model = model

    async def enrich(self, community_id: str) -> None:
        community = await self._community_repo.get_by_id(community_id)
        if community is None:
            return

        entity_ids = await self._community_repo.get_member_entity_ids(community_id)
        if not entity_ids:
            return

        entities = await self._entity_repo.get_by_ids(entity_ids)
        entity_id_to_name = {e.id: e.name for e in entities if e.id}

        member_entity_id_set = set(entity_ids)
        all_relationships: list[EntityRelationship] = []
        for eid in entity_ids:
            rels = await self._relationship_repo.find_by_entity(eid)
            for rel in rels:
                if (
                    rel.source_entity_id in member_entity_id_set
                    and rel.target_entity_id in member_entity_id_set
                ):
                    all_relationships.append(rel)

        seen_rel_keys: set[tuple[str, str, str]] = set()
        unique_relationships: list[EntityRelationship] = []
        for rel in all_relationships:
            key = (rel.source_entity_id, rel.target_entity_id, rel.relationship_type)
            if key not in seen_rel_keys:
                seen_rel_keys.add(key)
                unique_relationships.append(rel)

        signal_ids = await self._community_repo.get_member_signal_ids(community_id)
        signals: list[Signal] = []
        for sid in signal_ids:
            signal = await self._signal_repo.get_by_id(sid)
            if signal is not None:
                signals.append(signal)

        profiled = compute_community_profile(
            community=community,
            member_signals=signals,
            member_entities=entities,
            member_relationships=unique_relationships,
        )

        messages = [
            {"role": "system", "content": load_prompt("community_descriptions/system.txt")},
            {"role": "user", "content": load_prompt(
                "community_descriptions/user.txt",
                entities=_format_entities(entities),
                relationships=_format_relationships(unique_relationships, entity_id_to_name),
                signals=_format_signals(signals),
            )},
        ]

        response = await self._llm_client.complete(
            model=self._model, messages=messages
        )

        response_data = extract_json(response.content)

        if response_data and isinstance(response_data, dict):
            llm_name = response_data.get("name")
            llm_description = response_data.get("description")

            if llm_name and isinstance(llm_name, str):
                profiled = profiled.model_copy(update={"name": llm_name})
            if llm_description and isinstance(llm_description, str):
                profiled = profiled.model_copy(update={"description": llm_description})
                profiled = profiled.model_copy(
                    update={"description_generated_at": datetime.now(UTC)}
                )

        await self._community_repo.update(profiled)

        logger.info(
            "community_enriched",
            community_id=community_id,
            name=profiled.name,
        )
