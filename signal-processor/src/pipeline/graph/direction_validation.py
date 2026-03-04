"""Relationship direction validation — swap reversed entity pairs."""
from __future__ import annotations

from dataclasses import dataclass

_VALID_SOURCE_TYPES = frozenset({"PERSON", "ORGANIZATION"})
_VALID_CREATOR_TARGETS = frozenset({"PRODUCT", "TECHNOLOGY", "CONCEPT", "ORGANIZATION"})
_VALID_LAUNCHER_TARGETS = frozenset({"PRODUCT", "TECHNOLOGY"})
_VALID_INVESTMENT_TARGETS = frozenset({"PERSON", "ORGANIZATION", "PRODUCT", "TECHNOLOGY"})
_VALID_ACQUISITION_TARGETS = frozenset({"ORGANIZATION", "PRODUCT", "TECHNOLOGY"})
_VALID_IS_A_SOURCES = frozenset({"PRODUCT", "TECHNOLOGY", "ORGANIZATION", "MATERIAL"})
_VALID_IS_A_TARGETS = frozenset({"CONCEPT", "TECHNOLOGY"})


@dataclass(frozen=True)
class DirectionResult:
    source_type: str
    target_type: str
    swapped: bool


_VALID_PORTFOLIO_TARGETS = frozenset({"ORGANIZATION", "PRODUCT", "TECHNOLOGY"})

_DIRECTION_RULES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "CREATED": (_VALID_SOURCE_TYPES, _VALID_CREATOR_TARGETS),
    "FOUNDED": (frozenset({"PERSON"}), frozenset({"ORGANIZATION"})),
    "LEADS": (frozenset({"PERSON"}), frozenset({"ORGANIZATION"})),
    "LAUNCHED": (_VALID_SOURCE_TYPES, _VALID_LAUNCHER_TARGETS),
    "EMPLOYS": (frozenset({"ORGANIZATION"}), frozenset({"PERSON"})),
    "INVESTED_IN": (_VALID_SOURCE_TYPES, _VALID_INVESTMENT_TARGETS),
    "ACQUIRED": (_VALID_SOURCE_TYPES, _VALID_ACQUISITION_TARGETS),
    "IS_A": (_VALID_IS_A_SOURCES, _VALID_IS_A_TARGETS),
    "PORTFOLIO_OF": (frozenset({"ORGANIZATION"}), _VALID_PORTFOLIO_TARGETS),
}


def validate_relationship_direction(
    relationship_type: str,
    source_type: str,
    target_type: str,
) -> DirectionResult:
    rule = _DIRECTION_RULES.get(relationship_type)

    if rule is None:
        return DirectionResult(
            source_type=source_type, target_type=target_type, swapped=False
        )

    valid_sources, valid_targets = rule

    if source_type in valid_sources and target_type in valid_targets:
        return DirectionResult(
            source_type=source_type, target_type=target_type, swapped=False
        )

    if target_type in valid_sources and source_type in valid_targets:
        return DirectionResult(
            source_type=target_type, target_type=source_type, swapped=True
        )

    return DirectionResult(
        source_type=source_type, target_type=target_type, swapped=False
    )
