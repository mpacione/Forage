from __future__ import annotations

import re
from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from src.pipeline.entities.service import ExtractedEntity

logger = structlog.get_logger()


def _is_single_word(name: str) -> bool:
    return len(name.split()) == 1


def _entity_found_in_text(entity_name: str, normalized_text: str) -> bool:
    normalized_name = entity_name.lower()

    if _is_single_word(entity_name):
        pattern = rf"\b{re.escape(normalized_name)}\b"
        return bool(re.search(pattern, normalized_text))

    if normalized_name in normalized_text:
        return True

    last_word = entity_name.split()[-1].lower()
    pattern = rf"\b{re.escape(last_word)}\b"
    return bool(re.search(pattern, normalized_text))


def ground_entities(
    extracted: list[ExtractedEntity], text: str
) -> list[ExtractedEntity]:
    normalized_text = text.lower()
    grounded: list[ExtractedEntity] = []

    for entity in extracted:
        if _entity_found_in_text(entity.name, normalized_text):
            grounded.append(entity)
        else:
            logger.warning(
                "entity_grounding_rejected",
                entity_name=entity.name,
                entity_type=entity.type,
            )

    return grounded
