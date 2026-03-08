"""Entity blocklist for filtering overly generic terms from extraction results."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.pipeline.entities.service import ExtractedEntity

GENERIC_ENTITY_BLOCKLIST = frozenset({
    # Hardware
    "sensor", "processor", "device", "chip", "hardware",
    "circuit", "board", "module", "component", "actuator",
    # Software
    "software", "algorithm", "model", "system", "platform",
    "framework", "library", "package", "runtime", "engine",
    "app", "plugin", "widget", "script", "bot", "agent",
    # Generic tech
    "technology", "data", "tool", "application", "service",
    "solution", "product", "method", "technique", "approach",
    "feature", "process", "project", "standard", "specification",
    "architecture", "resource",
    # Biology
    "protein", "molecule", "cell", "gene", "compound",
    "enzyme", "peptide", "receptor", "antibody", "biomarker",
    "bacteria", "bacterium", "fungus", "fungi", "virus",
    "microbe", "microorganism", "pathogen",
    "mice", "mouse", "rat", "primate", "animal", "plant",
    "tissue", "organ", "specimen", "strain",
    # Infrastructure
    "network", "server", "database", "cloud", "pipeline",
    "interface", "protocol", "api", "sdk", "endpoint",
    "node", "cluster", "container", "instance", "volume",
    # People / roles
    "researcher", "scientist", "engineer", "developer", "analyst",
    "user", "customer", "patient", "consumer", "client",
    "author", "editor", "founder", "investor", "expert",
    "professor", "director", "manager", "team",
    # Publications / research
    "study", "paper", "report", "article", "review",
    "experiment", "trial", "test", "survey", "analysis",
    "journal", "publication", "whitepaper", "thesis",
    "manuscript", "blog", "podcast", "newsletter",
    # Geography / governance
    "industry", "market", "sector", "field", "domain",
    "country", "region", "city", "state", "government",
    "continent", "territory", "municipality",
    "agency", "ministry", "department", "bureau",
    # Medical
    "drug", "vaccine", "treatment", "therapy", "medication",
    "symptom", "diagnosis", "surgery", "disorder",
    # Materials / chemistry
    "material", "metal", "polymer", "alloy", "ceramic",
    "plastic", "crystal", "fiber", "substrate",
    # Energy
    "battery", "reactor", "turbine", "generator",
    "panel", "grid", "inverter", "transformer",
    # Business
    "startup", "company", "firm", "enterprise",
    "brand", "subsidiary", "venture", "consortium",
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
