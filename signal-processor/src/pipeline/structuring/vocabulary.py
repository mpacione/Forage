"""Controlled vocabulary for structuring pipeline fields."""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

CANONICAL_MATURITIES = frozenset({
    "nascent",
    "emerging",
    "growth",
    "mature",
    "declining",
})

_MATURITY_SYNONYMS: dict[str, str] = {
    "early_stage": "nascent",
    "pre_product": "nascent",
    "conceptual": "nascent",
    "early_market": "emerging",
    "early_adoption": "emerging",
    "developing": "emerging",
    "scaling": "growth",
    "rapid_growth": "growth",
    "expanding": "growth",
    "established": "mature",
    "mainstream": "mature",
    "widespread": "mature",
    "legacy": "declining",
    "obsolescent": "declining",
    "sunset": "declining",
}

CANONICAL_HORIZONS = frozenset({
    "weak_signal",
    "emerging_pattern",
    "trend",
    "established",
    "megatrend",
})

_HORIZON_SYNONYMS: dict[str, str] = {
    "early_signal": "weak_signal",
    "noise": "weak_signal",
    "emerging_trend": "emerging_pattern",
    "developing_pattern": "emerging_pattern",
    "confirmed": "established",
    "established_trend": "established",
    "macro_trend": "megatrend",
    "mega_trend": "megatrend",
    "structural_shift": "megatrend",
}

CANONICAL_TOPICS = frozenset({
    "artificial_intelligence",
    "machine_learning",
    "natural_language_processing",
    "computer_vision",
    "robotics",
    "autonomous_vehicles",
    "electric_vehicles",
    "biotechnology",
    "genomics",
    "healthcare",
    "pharmaceuticals",
    "climate_tech",
    "renewable_energy",
    "nuclear_energy",
    "quantum_computing",
    "cybersecurity",
    "blockchain",
    "fintech",
    "space_technology",
    "semiconductors",
    "cloud_computing",
    "edge_computing",
    "telecommunications",
    "internet_of_things",
    "augmented_reality",
    "virtual_reality",
    "3d_printing",
    "materials_science",
    "nanotechnology",
    "defense_technology",
    "agriculture_tech",
    "food_technology",
    "education_technology",
    "regulation_policy",
    "venture_capital",
    "mergers_acquisitions",
    "startups",
    "open_source",
    "data_privacy",
    "ethics_ai",
    "supply_chain",
    "manufacturing",
    "energy_storage",
})

_TOPIC_SYNONYMS: dict[str, str] = {
    "ai": "artificial_intelligence",
    "ml": "machine_learning",
    "nlp": "natural_language_processing",
    "cv": "computer_vision",
    "biotech": "biotechnology",
    "pharma": "pharmaceuticals",
    "cleantech": "climate_tech",
    "clean_tech": "climate_tech",
    "green_energy": "renewable_energy",
    "solar": "renewable_energy",
    "wind_energy": "renewable_energy",
    "quantum": "quantum_computing",
    "crypto": "blockchain",
    "cryptocurrency": "blockchain",
    "defi": "blockchain",
    "web3": "blockchain",
    "space": "space_technology",
    "aerospace": "space_technology",
    "chips": "semiconductors",
    "cloud": "cloud_computing",
    "iot": "internet_of_things",
    "ar": "augmented_reality",
    "vr": "virtual_reality",
    "xr": "virtual_reality",
    "nanotech": "nanotechnology",
    "defense": "defense_technology",
    "agtech": "agriculture_tech",
    "ag_tech": "agriculture_tech",
    "foodtech": "food_technology",
    "food_tech": "food_technology",
    "edtech": "education_technology",
    "ed_tech": "education_technology",
    "regulation": "regulation_policy",
    "policy": "regulation_policy",
    "vc": "venture_capital",
    "m_a": "mergers_acquisitions",
    "privacy": "data_privacy",
    "gdpr": "data_privacy",
    "ai_ethics": "ethics_ai",
    "responsible_ai": "ethics_ai",
    "ev": "electric_vehicles",
    "self_driving": "autonomous_vehicles",
    "autonomous_driving": "autonomous_vehicles",
    "battery": "energy_storage",
    "batteries": "energy_storage",
    "large_language_models": "artificial_intelligence",
    "llm": "artificial_intelligence",
    "llms": "artificial_intelligence",
    "deep_learning": "machine_learning",
    "neural_networks": "machine_learning",
    "generative_ai": "artificial_intelligence",
    "gen_ai": "artificial_intelligence",
    "5g": "telecommunications",
    "6g": "telecommunications",
    "telecom": "telecommunications",
}


def normalize_maturity(value: str | None) -> str | None:
    if value is None:
        return None

    normalized = value.strip().lower()

    if normalized in CANONICAL_MATURITIES:
        return normalized

    canonical = _MATURITY_SYNONYMS.get(normalized)
    if canonical is None and normalized:
        logger.warning("Unrecognized maturity value dropped: %s", value)
    return canonical


def normalize_horizon(value: str | None) -> str | None:
    if value is None:
        return None

    normalized = value.strip().lower()

    if normalized in CANONICAL_HORIZONS:
        return normalized

    canonical = _HORIZON_SYNONYMS.get(normalized)
    if canonical is None and normalized:
        logger.warning("Unrecognized horizon value dropped: %s", value)
    return canonical


def normalize_topics(topics: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []

    for topic in topics:
        normalized = topic.strip().lower().replace(" ", "_")
        canonical = _TOPIC_SYNONYMS.get(normalized, normalized)

        if canonical not in seen:
            seen.add(canonical)
            result.append(canonical)

    return result
