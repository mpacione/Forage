"""Entity alias detection and deduplication via acronym matching."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.pipeline.entities.service import ExtractedEntity

_SKIP_WORDS = frozenset({
    "of", "and", "the", "de", "la", "for", "in", "on", "at", "to",
    "du", "des", "le", "les", "et",
})


def is_acronym_of(short: str, long: str) -> bool:
    if not short or not long:
        return False

    words = long.split()
    significant_words = [w for w in words if w.lower() not in _SKIP_WORDS]

    if len(significant_words) < 2:
        return False

    initials = "".join(w[0] for w in significant_words).upper()
    return short.upper() == initials


def merge_alias_entities(
    entities: list[ExtractedEntity],
) -> list[ExtractedEntity]:
    if not entities:
        return []

    from src.pipeline.entities.service import ExtractedEntity as _ExtractedEntity

    merged: list[ExtractedEntity] = []
    consumed: set[int] = set()

    for i, entity_a in enumerate(entities):
        if i in consumed:
            continue

        best = entity_a

        for j, entity_b in enumerate(entities):
            if j <= i or j in consumed:
                continue
            if entity_a.type != entity_b.type:
                continue

            a_is_acronym = is_acronym_of(entity_a.name, entity_b.name)
            b_is_acronym = is_acronym_of(entity_b.name, entity_a.name)

            if not a_is_acronym and not b_is_acronym:
                continue

            consumed.add(j)

            short_name = entity_a.name if a_is_acronym else entity_b.name
            max_confidence = max(best.confidence, entity_b.confidence)

            best = _ExtractedEntity(
                name=short_name,
                type=best.type,
                confidence=max_confidence,
            )

        merged.append(best)

    return merged
