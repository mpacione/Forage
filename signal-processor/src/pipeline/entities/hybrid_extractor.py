from __future__ import annotations

import asyncio

import structlog

from src.pipeline.entities.service import EntityExtractor, ExtractedEntity

logger = structlog.get_logger()

GLINER_TYPES = frozenset({
    "PERSON", "ORGANIZATION", "LOCATION", "EVENT",
    "PUBLICATION", "ORGANISM", "DISEASE",
})

LLM_TYPES = frozenset({
    "TECHNOLOGY", "CONCEPT", "MATERIAL", "PRODUCT",
})


class HybridEntityExtractor:
    def __init__(
        self,
        gliner_extractor: EntityExtractor,
        llm_extractor: EntityExtractor,
    ) -> None:
        self._gliner = gliner_extractor
        self._llm = llm_extractor

    async def extract(
        self, text: str, entity_types: list[str]
    ) -> list[ExtractedEntity]:
        gliner_types = [t for t in entity_types if t in GLINER_TYPES]
        llm_types = [t for t in entity_types if t in LLM_TYPES]

        gliner_results: list[ExtractedEntity] = []
        llm_results: list[ExtractedEntity] = []

        tasks: list[tuple[str, list[str]]] = []
        if gliner_types:
            tasks.append(("gliner", gliner_types))
        if llm_types:
            tasks.append(("llm", llm_types))

        if not tasks:
            return []

        async def _run_extractor(
            name: str, extractor: EntityExtractor, types: list[str]
        ) -> tuple[str, list[ExtractedEntity]]:
            try:
                return name, await extractor.extract(text, types)
            except Exception:
                logger.warning(f"{name}_extraction_failed", exc_info=True)
                return name, []

        coroutines = []
        for name, types in tasks:
            extractor = self._gliner if name == "gliner" else self._llm
            coroutines.append(_run_extractor(name, extractor, types))

        results = await asyncio.gather(*coroutines)

        for name, entities in results:
            if name == "gliner":
                gliner_results = entities
            else:
                llm_results = entities

        merged = _merge_and_deduplicate(gliner_results, llm_results)

        logger.info(
            "hybrid_extraction_complete",
            gliner_count=len(gliner_results),
            llm_count=len(llm_results),
            merged_count=len(merged),
        )

        return merged


def _merge_and_deduplicate(
    gliner_entities: list[ExtractedEntity],
    llm_entities: list[ExtractedEntity],
) -> list[ExtractedEntity]:
    seen: dict[str, ExtractedEntity] = {}

    for entity in [*gliner_entities, *llm_entities]:
        key = entity.name.lower()
        existing = seen.get(key)
        if existing is None or entity.confidence > existing.confidence:
            seen[key] = entity

    return list(seen.values())
