"""Tests for structuring controlled vocabulary."""
from __future__ import annotations

from src.pipeline.structuring.vocabulary import (
    CANONICAL_HORIZONS,
    CANONICAL_MATURITIES,
    CANONICAL_TOPICS,
    normalize_horizon,
    normalize_maturity,
    normalize_topics,
)


class TestCanonicalMaturities:
    def test_contains_expected_lifecycle_stages(self) -> None:
        expected = {"nascent", "emerging", "growth", "mature", "declining"}
        assert expected == CANONICAL_MATURITIES

    def test_is_frozenset(self) -> None:
        assert isinstance(CANONICAL_MATURITIES, frozenset)


class TestCanonicalHorizons:
    def test_contains_expected_horizon_types(self) -> None:
        expected = {
            "weak_signal",
            "emerging_pattern",
            "trend",
            "established",
            "megatrend",
        }
        assert expected == CANONICAL_HORIZONS

    def test_is_frozenset(self) -> None:
        assert isinstance(CANONICAL_HORIZONS, frozenset)


class TestCanonicalTopics:
    def test_contains_ai_topics(self) -> None:
        ai_topics = {
            "artificial_intelligence",
            "machine_learning",
            "natural_language_processing",
            "computer_vision",
        }
        assert ai_topics.issubset(CANONICAL_TOPICS)

    def test_contains_biotech_topics(self) -> None:
        bio_topics = {"biotechnology", "genomics", "healthcare"}
        assert bio_topics.issubset(CANONICAL_TOPICS)

    def test_contains_energy_topics(self) -> None:
        energy_topics = {"renewable_energy", "climate_tech", "nuclear_energy"}
        assert energy_topics.issubset(CANONICAL_TOPICS)

    def test_is_frozenset(self) -> None:
        assert isinstance(CANONICAL_TOPICS, frozenset)


class TestNormalizeMaturity:
    def test_passes_through_canonical_value(self) -> None:
        assert normalize_maturity("emerging") == "emerging"

    def test_normalizes_case_insensitive(self) -> None:
        assert normalize_maturity("Emerging") == "emerging"

    def test_normalizes_synonym_early_stage(self) -> None:
        assert normalize_maturity("early_stage") == "nascent"

    def test_normalizes_synonym_early_market(self) -> None:
        assert normalize_maturity("early_market") == "emerging"

    def test_normalizes_synonym_established(self) -> None:
        assert normalize_maturity("established") == "mature"

    def test_normalizes_synonym_mainstream(self) -> None:
        assert normalize_maturity("mainstream") == "mature"

    def test_normalizes_synonym_legacy(self) -> None:
        assert normalize_maturity("legacy") == "declining"

    def test_returns_none_for_unknown_value(self) -> None:
        assert normalize_maturity("totally_unknown_value") is None

    def test_returns_none_for_none_input(self) -> None:
        assert normalize_maturity(None) is None

    def test_strips_whitespace(self) -> None:
        assert normalize_maturity("  growth  ") == "growth"


class TestNormalizeHorizon:
    def test_passes_through_canonical_value(self) -> None:
        assert normalize_horizon("weak_signal") == "weak_signal"

    def test_normalizes_case_insensitive(self) -> None:
        assert normalize_horizon("Weak_Signal") == "weak_signal"

    def test_normalizes_synonym_early_signal(self) -> None:
        assert normalize_horizon("early_signal") == "weak_signal"

    def test_normalizes_synonym_emerging_trend(self) -> None:
        assert normalize_horizon("emerging_trend") == "emerging_pattern"

    def test_normalizes_synonym_macro_trend(self) -> None:
        assert normalize_horizon("macro_trend") == "megatrend"

    def test_normalizes_synonym_confirmed(self) -> None:
        assert normalize_horizon("confirmed") == "established"

    def test_returns_none_for_unknown_value(self) -> None:
        assert normalize_horizon("totally_unknown_value") is None

    def test_returns_none_for_none_input(self) -> None:
        assert normalize_horizon(None) is None

    def test_strips_whitespace(self) -> None:
        assert normalize_horizon("  trend  ") == "trend"


class TestNormalizeTopics:
    def test_passes_through_canonical_topics(self) -> None:
        topics = ["artificial_intelligence", "biotechnology"]
        result = normalize_topics(topics)
        assert result == ["artificial_intelligence", "biotechnology"]

    def test_normalizes_synonym_to_canonical(self) -> None:
        topics = ["ai", "biotech"]
        result = normalize_topics(topics)
        assert "artificial_intelligence" in result
        assert "biotechnology" in result

    def test_normalizes_case_insensitive(self) -> None:
        topics = ["Artificial_Intelligence"]
        result = normalize_topics(topics)
        assert result == ["artificial_intelligence"]

    def test_replaces_spaces_with_underscores(self) -> None:
        topics = ["machine learning"]
        result = normalize_topics(topics)
        assert result == ["machine_learning"]

    def test_deduplicates_after_normalization(self) -> None:
        topics = ["ai", "artificial_intelligence", "AI"]
        result = normalize_topics(topics)
        assert result == ["artificial_intelligence"]

    def test_keeps_non_canonical_topics(self) -> None:
        topics = ["some_niche_topic"]
        result = normalize_topics(topics)
        assert result == ["some_niche_topic"]

    def test_handles_empty_list(self) -> None:
        assert normalize_topics([]) == []

    def test_normalizes_common_llm_abbreviation(self) -> None:
        topics = ["nlp"]
        result = normalize_topics(topics)
        assert result == ["natural_language_processing"]

    def test_normalizes_mixed_canonical_and_synonym(self) -> None:
        topics = ["robotics", "ev", "quantum_computing"]
        result = normalize_topics(topics)
        assert "robotics" in result
        assert "electric_vehicles" in result
        assert "quantum_computing" in result

    def test_preserves_order_with_dedup(self) -> None:
        topics = ["robotics", "ai", "artificial_intelligence", "healthcare"]
        result = normalize_topics(topics)
        assert result == ["robotics", "artificial_intelligence", "healthcare"]
