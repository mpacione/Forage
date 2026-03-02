from __future__ import annotations

from datetime import UTC, datetime

from src.llm.json_utils import extract_json
from src.models.entity import Entity, EntityRelationship
from src.models.signal import ProcessingStatus, Signal
from src.repositories.protocols import (
    EntityRepository,
    LLMClient,
    RelationshipRepository,
    SignalRepository,
)

IMPLICATIONS_MODEL = "claude-sonnet-4-20250514"

SYSTEM_PROMPT = (
    "You are a strategic intelligence analyst generating implications "
    "from web signals for a knowledge system.\n\n"
    "Given a signal's content, extracted entities, and their relationships, "
    "generate a concise implication analysis.\n\n"
    "Output ONLY valid JSON matching this schema:\n"
    "{\n"
    '  "implications": string (2-4 sentences on strategic implications)\n'
    "}\n\n"
    "Focus on:\n"
    "- What this means for the broader landscape\n"
    "- Competitive dynamics and market shifts\n"
    "- Potential downstream effects\n"
    "- Who is most affected and how\n\n"
    "Be specific and grounded in the provided context. "
    "Do NOT speculate beyond what the evidence supports. "
    "Output ONLY valid JSON."
)


def _format_entities(entities: list[Entity]) -> str:
    if not entities:
        return "No entities extracted."

    lines = []
    for entity in entities:
        lines.append(f"- {entity.name} ({entity.type})")
    return "\n".join(lines)


def _format_relationships(relationships: list[EntityRelationship]) -> str:
    if not relationships:
        return "No relationships identified."

    lines = []
    for rel in relationships:
        lines.append(
            f"- {rel.source_entity_id} --[{rel.relationship_type}]--> "
            f"{rel.target_entity_id} (strength: {rel.strength})"
        )
    return "\n".join(lines)


def _build_user_prompt(
    signal: Signal,
    entities: list[Entity],
    relationships: list[EntityRelationship],
) -> str:
    card_context = ""
    if signal.card is not None:
        card_context = (
            f"Title: {signal.card.title}\n"
            f"Description: {signal.card.description or 'N/A'}\n"
            f"Topics: {', '.join(signal.card.topics)}\n"
        )

    return (
        f"Signal Context:\n{card_context}\n"
        f"Entities:\n{_format_entities(entities)}\n\n"
        f"Relationships:\n{_format_relationships(relationships)}\n\n"
        f"Source: {signal.url}\n"
        f"Domain: {signal.domain}"
    )


class ImplicationsEnrichmentService:
    def __init__(
        self,
        signal_repo: SignalRepository,
        llm_client: LLMClient,
        entity_repo: EntityRepository,
        relationship_repo: RelationshipRepository,
    ) -> None:
        self._signal_repo = signal_repo
        self._llm_client = llm_client
        self._entity_repo = entity_repo
        self._relationship_repo = relationship_repo

    async def process(self, signal: Signal) -> None:
        entities = await self._entity_repo.get_by_ids(signal.entity_ids)

        relationships = await self._gather_relationships(entities)

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(
                signal, entities, relationships
            )},
        ]

        response = await self._llm_client.complete(
            model=IMPLICATIONS_MODEL, messages=messages
        )

        response_data = extract_json(response.content)
        enriched_implications = response_data.get("implications") if response_data else None

        if signal.card is not None and enriched_implications:
            signal.card.implications = enriched_implications

        signal.completed_at = datetime.now(UTC)
        signal.processing_status = ProcessingStatus.IMPLICATIONS_ENRICHED

        if signal.card is not None:
            await self._signal_repo.save_card(signal.id, signal.card)
        await self._signal_repo.update_status(
            signal.id, ProcessingStatus.IMPLICATIONS_ENRICHED.value
        )

    async def _gather_relationships(
        self, entities: list[Entity]
    ) -> list[EntityRelationship]:
        all_relationships: list[EntityRelationship] = []
        seen_pairs: set[tuple[str, str]] = set()

        for entity in entities:
            if entity.id is None:
                continue
            rels = await self._relationship_repo.find_by_entity(entity.id)
            for rel in rels:
                pair = (rel.source_entity_id, rel.target_entity_id)
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    all_relationships.append(rel)

        return all_relationships
