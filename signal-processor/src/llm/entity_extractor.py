from __future__ import annotations

import structlog

from src.llm.json_utils import extract_json
from src.pipeline.entities.service import ExtractedEntity
from src.repositories.protocols import LLMClient

logger = structlog.get_logger()

ENTITY_EXTRACTION_PROMPT = """Extract named entities from the following text.

Entity types to extract: {entity_types}

Return a JSON object with a single key "entities" containing an array of objects.
Each object must have: "name" (string), "type" (one of the entity types above), "confidence" (float 0-1).

Only include entities you are confident about (confidence >= 0.7).

Text:
{text}"""


class LLMEntityExtractor:
    def __init__(self, llm_client: LLMClient, model: str) -> None:
        self._llm_client = llm_client
        self._model = model

    async def extract(
        self, text: str, entity_types: list[str]
    ) -> list[ExtractedEntity]:
        prompt = ENTITY_EXTRACTION_PROMPT.format(
            entity_types=", ".join(entity_types),
            text=text,
        )
        messages = [{"role": "user", "content": prompt}]

        response = await self._llm_client.complete(
            model=self._model, messages=messages
        )

        return self._parse_response(response.content)

    def _parse_response(self, content: str) -> list[ExtractedEntity]:
        data = extract_json(content)
        if data is None:
            logger.warning("entity_extraction_parse_failed", content=content[:200])
            return []

        entities_raw = data.get("entities")
        if not isinstance(entities_raw, list):
            return []

        return [
            ExtractedEntity(
                name=entity["name"],
                type=entity["type"],
                confidence=entity["confidence"],
            )
            for entity in entities_raw
            if all(k in entity for k in ("name", "type", "confidence"))
        ]
