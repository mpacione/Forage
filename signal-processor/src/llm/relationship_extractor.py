from __future__ import annotations

import structlog

from src.llm.json_utils import extract_json
from src.models.entity import Entity
from src.pipeline.graph.relationship_types import get_canonical_types
from src.pipeline.graph.service import ExtractedRelationship
from src.prompts.loader import load_prompt
from src.repositories.protocols import LLMClient

logger = structlog.get_logger()


class LLMRelationshipExtractor:
    def __init__(self, llm_client: LLMClient, model: str) -> None:
        self._llm_client = llm_client
        self._model = model

    async def extract(
        self, text: str, entities: list[Entity]
    ) -> list[ExtractedRelationship]:
        entity_list = ", ".join(
            f"{entity.name} ({entity.type})" for entity in entities
        )
        canonical_types = ", ".join(get_canonical_types())
        prompt = load_prompt(
            "graph_linking/user.txt",
            entity_list=entity_list,
            canonical_types=canonical_types,
            text=text,
        )
        messages = [{"role": "user", "content": prompt}]

        response = await self._llm_client.complete(
            model=self._model, messages=messages
        )

        return self._parse_response(response.content)

    def _parse_response(self, content: str) -> list[ExtractedRelationship]:
        data = extract_json(content)
        if data is None:
            logger.warning("relationship_extraction_parse_failed", content=content[:200])
            return []

        relationships_raw = data.get("relationships")
        if not isinstance(relationships_raw, list):
            return []

        required_keys = ("source_entity_name", "target_entity_name", "relationship_type", "strength")
        return [
            ExtractedRelationship(
                source_entity_name=rel["source_entity_name"],
                target_entity_name=rel["target_entity_name"],
                relationship_type=rel["relationship_type"],
                strength=rel["strength"],
                reasoning=rel.get("reasoning"),
            )
            for rel in relationships_raw
            if all(k in rel for k in required_keys)
        ]
