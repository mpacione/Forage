"""Entity blocklist for filtering overly generic terms from extraction results."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.pipeline.entities.service import ExtractedEntity

GENERIC_ENTITY_BLOCKLIST = frozenset({
    "sensor", "processor", "device", "chip", "hardware",
    "circuit", "board", "module", "component", "actuator",
    "software", "algorithm", "model", "system", "platform",
    "framework", "library", "package", "runtime", "engine",
    "technology", "data", "tool", "application", "service",
    "solution", "product", "method", "technique", "approach",
    "protein", "molecule", "cell", "gene", "compound",
    "enzyme", "peptide", "receptor", "antibody", "biomarker",
    "network", "server", "database", "cloud", "pipeline",
    "interface", "protocol", "api", "sdk", "endpoint",
    "researcher", "scientist", "engineer", "developer", "analyst",
    "user", "customer", "patient", "consumer", "client",
    "study", "paper", "report", "article", "review",
    "experiment", "trial", "test", "survey", "analysis",
    "industry", "market", "sector", "field", "domain",
    "country", "region", "city", "state", "government",
})

PRONOUN_BLOCKLIST = frozenset({
    "i", "me", "my", "mine", "myself",
    "we", "us", "our", "ours", "ourselves",
    "you", "your", "yours", "yourself", "yourselves",
    "he", "him", "his", "himself",
    "she", "her", "hers", "herself",
    "it", "its", "itself",
    "they", "them", "their", "theirs", "themselves",
})

DETERMINER_PREFIXES = (
    "a ", "an ", "some ", "any ",
    "the ", "this ", "that ", "these ", "those ",
    "every ", "each ", "no ",
)

_BLOCKED_PLURALS_SUFFIX = "s"


def _normalize_for_blocklist(name: str) -> str:
    normalized = name.lower().strip()
    if normalized.startswith("the "):
        normalized = normalized[4:]
    return normalized


def _has_determiner_prefix(normalized: str) -> bool:
    return any(normalized.startswith(prefix) for prefix in DETERMINER_PREFIXES)


def _is_generic_entity(name: str) -> bool:
    normalized = _normalize_for_blocklist(name)

    if normalized in PRONOUN_BLOCKLIST:
        return True

    if _has_determiner_prefix(normalized):
        return True

    if " " in normalized:
        return False

    if normalized in GENERIC_ENTITY_BLOCKLIST:
        return True

    if normalized.endswith(_BLOCKED_PLURALS_SUFFIX) and len(normalized) > 2:
        singular = normalized[:-1]
        if singular in GENERIC_ENTITY_BLOCKLIST:
            return True

    return False


def filter_generic_entities(
    entities: list[ExtractedEntity],
) -> list[ExtractedEntity]:
    return [e for e in entities if not _is_generic_entity(e.name)]
