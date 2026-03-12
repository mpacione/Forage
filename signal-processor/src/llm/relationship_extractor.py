from __future__ import annotations

import structlog

from src.llm.json_utils import extract_json
from src.models.entity import Entity
from src.pipeline.graph.relationship_types import get_canonical_types
from src.pipeline.graph.service import ExtractedRelationship, deduplicate_bidirectional
from src.prompts.loader import load_prompt
from src.repositories.protocols import LLMClient
from src.utils.text import split_into_chunks

logger = structlog.get_logger()

DEFAULT_CHUNK_SIZE_WORDS = 15000
DEFAULT_CHUNK_OVERLAP_WORDS = 500


class LLMRelationshipExtractor:
    def __init__(
        self,
        llm_client: LLMClient,
        model: str,
        chunk_size_words: int = DEFAULT_CHUNK_SIZE_WORDS,
        chunk_overlap_words: int = DEFAULT_CHUNK_OVERLAP_WORDS,
    ) -> None:
        self._llm_client = llm_client
        self._model = model
        self._chunk_size_words = chunk_size_words
        self._chunk_overlap_words = chunk_overlap_words

    async def extract(
        self, text: str, entities: list[Entity]
    ) -> list[ExtractedRelationship]:
        chunks = split_into_chunks(
            text, self._chunk_size_words, self._chunk_overlap_words
        )

        if len(chunks) > 1:
            logger.info(
                "relationship_extraction_chunked",
                chunk_count=len(chunks),
                total_words=len(text.split()),
            )

        all_relationships: list[ExtractedRelationship] = []
        for chunk in chunks:
            relationships = await self._extract_chunk(chunk, entities)
            all_relationships.extend(relationships)

        if len(chunks) > 1:
            all_relationships = deduplicate_bidirectional(all_relationships)

        return all_relationships

    async def _extract_chunk(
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
