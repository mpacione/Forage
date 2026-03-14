from __future__ import annotations

from datetime import UTC, datetime

from src.llm.json_utils import extract_json
from src.models.entity import Entity, EntityRelationship
from src.models.signal import ProcessingStatus, Signal
from src.prompts.loader import load_prompt
from src.repositories.protocols import (
    EntityRepository,
    LLMClient,
    RelationshipRepository,
    SignalRepository,
)


def _format_entities(entities: list[Entity]) -> str:
    if not entities:
        return "No entities extracted."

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
            f"- {source_name} --[{rel.relationship_type}]--> "
            f"{target_name} (strength: {rel.strength})"
        )
    return "\n".join(lines)


def _build_user_prompt(
    signal: Signal,
    entities: list[Entity],
    relationships: list[EntityRelationship],
    entity_id_to_name: dict[str, str],
) -> str:
    card_context = ""
    if signal.card is not None:
        card_context = (
            f"Title: {signal.card.title}\n"
            f"Description: {signal.card.description or 'N/A'}\n"
            f"Topics: {', '.join(signal.card.topics)}\n"
        )

    return load_prompt(
        "implications/user.txt",
        card_context=card_context,
        entities=_format_entities(entities),
        relationships=_format_relationships(relationships, entity_id_to_name),
        url=signal.url,
        domain=signal.domain,
    )


class ImplicationsEnrichmentService:
    def __init__(
        self,
        signal_repo: SignalRepository,
        llm_client: LLMClient,
        entity_repo: EntityRepository,
        relationship_repo: RelationshipRepository,
        model: str = "anthropic/claude-sonnet-4-6",
    ) -> None:
        self._signal_repo = signal_repo
        self._llm_client = llm_client
        self._entity_repo = entity_repo
        self._relationship_repo = relationship_repo
        self._model = model

    async def process(self, signal: Signal) -> None:
        entities = await self._entity_repo.get_by_ids(signal.entity_ids)
        entity_id_to_name = {e.id: e.name for e in entities if e.id}

        relationships = await self._relationship_repo.find_by_signal(signal.id)

        messages = [
            {"role": "system", "content": load_prompt("implications/system.txt")},
            {"role": "user", "content": _build_user_prompt(
                signal, entities, relationships, entity_id_to_name
            )},
        ]

        response = await self._llm_client.complete(
            model=self._model, messages=messages
        )

        response_data = extract_json(response.content)
        enriched_implications = response_data.get("implications") if response_data else None

        updated_card = signal.card
        if signal.card is not None and enriched_implications:
            updated_card = signal.card.model_copy(
                update={"implications": enriched_implications}
            )

        if updated_card is not None:
            await self._signal_repo.save_card(signal.id, updated_card)
        await self._signal_repo.update_status(
            signal.id, ProcessingStatus.IMPLICATIONS_ENRICHED.value
        )

        signal.card = updated_card
        signal.completed_at = datetime.now(UTC)
        signal.processing_status = ProcessingStatus.IMPLICATIONS_ENRICHED

