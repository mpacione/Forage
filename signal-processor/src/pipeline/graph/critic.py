from __future__ import annotations

import json

import structlog

from src.llm.json_utils import extract_json
from src.models.entity import Entity
from src.pipeline.graph.service import ExtractedRelationship
from src.prompts.loader import load_prompt
from src.repositories.protocols import LLMClient

logger = structlog.get_logger()

CRITIC_TEXT_LIMIT = 2000


class RelationshipCritic:
    def __init__(self, llm_client: LLMClient, model: str) -> None:
        self._llm_client = llm_client
        self._model = model

    async def critique(
        self,
        entities: list[Entity],
        relationships: list[ExtractedRelationship],
        text: str,
    ) -> list[ExtractedRelationship]:
        if not relationships:
            return []

        entity_list = ", ".join(
            f"{entity.name} ({entity.type})" for entity in entities
        )
        relationship_json = json.dumps(
            [
                {
                    "source_entity_name": r.source_entity_name,
                    "target_entity_name": r.target_entity_name,
                    "relationship_type": r.relationship_type,
                    "strength": r.strength,
                    "reasoning": r.reasoning,
                }
                for r in relationships
            ],
            indent=2,
        )

        prompt = load_prompt(
            "graph_critic/user.txt",
            entity_list=entity_list,
            relationship_json=relationship_json,
            text=text[:CRITIC_TEXT_LIMIT],
        )

        response = await self._llm_client.complete(
            model=self._model, messages=[{"role": "user", "content": prompt}]
        )

        entity_names = frozenset(e.name.lower() for e in entities)
        return self._parse_response(response.content, relationships, entity_names)

    def _parse_response(
        self,
        content: str,
        originals: list[ExtractedRelationship],
        entity_names: frozenset[str] | None = None,
    ) -> list[ExtractedRelationship]:
        data = extract_json(content)
        if data is None:
            logger.warning("critic_parse_failed", content=content[:200])
            return originals

        relationships_raw = data.get("relationships")
        if not isinstance(relationships_raw, list):
            return originals

        required_keys = (
            "source_entity_name",
            "target_entity_name",
            "relationship_type",
            "strength",
        )
        parsed: list[ExtractedRelationship] = []
        for rel in relationships_raw:
            if not all(k in rel for k in required_keys):
                continue

            strength = rel["strength"]
            if not isinstance(strength, (int, float)) or strength < 0 or strength > 1:
                logger.warning(
                    "critic_invalid_strength",
                    strength=strength,
                )
                continue

            if entity_names is not None:
                source_lower = rel["source_entity_name"].lower()
                target_lower = rel["target_entity_name"].lower()
                if source_lower not in entity_names or target_lower not in entity_names:
                    logger.warning(
                        "critic_unknown_entity",
                        source=rel["source_entity_name"],
                        target=rel["target_entity_name"],
                    )
                    continue

            parsed.append(
                ExtractedRelationship(
                    source_entity_name=rel["source_entity_name"],
                    target_entity_name=rel["target_entity_name"],
                    relationship_type=rel["relationship_type"],
                    strength=float(strength),
                    reasoning=rel.get("reasoning"),
                )
            )

        if not parsed:
            return originals

        return parsed
