"""Tests for entity alias/acronym matching and deduplication."""
from __future__ import annotations

from src.pipeline.entities.alias_matching import is_acronym_of, merge_alias_entities
from src.pipeline.entities.service import ExtractedEntity


class TestIsAcronymOf:
    def test_epfl_matches_ecole_polytechnique(self) -> None:
        assert is_acronym_of("EPFL", "Ecole Polytechnique Federale de Lausanne") is True

    def test_mit_matches_massachusetts_institute(self) -> None:
        assert is_acronym_of("MIT", "Massachusetts Institute of Technology") is True

    def test_nasa_matches_full_name(self) -> None:
        assert is_acronym_of("NASA", "National Aeronautics and Space Administration") is True

    def test_non_matching_returns_false(self) -> None:
        assert is_acronym_of("ABC", "OpenAI Research Lab") is False

    def test_case_insensitive_short_name(self) -> None:
        assert is_acronym_of("mit", "Massachusetts Institute of Technology") is True

    def test_single_word_is_not_acronym(self) -> None:
        assert is_acronym_of("AI", "AI") is False

    def test_empty_strings_return_false(self) -> None:
        assert is_acronym_of("", "Something") is False
        assert is_acronym_of("ABC", "") is False

    def test_nih_matches_national_institutes_of_health(self) -> None:
        assert is_acronym_of("NIH", "National Institutes of Health") is True


class TestMergeAliasEntities:
    def test_merges_acronym_pair_into_short_name(self) -> None:
        entities = [
            ExtractedEntity(name="EPFL", type="ORGANIZATION", confidence=0.85),
            ExtractedEntity(name="Ecole Polytechnique Federale de Lausanne", type="ORGANIZATION", confidence=0.90),
        ]
        result = merge_alias_entities(entities)
        assert len(result) == 1
        assert result[0].name == "EPFL"

    def test_takes_max_confidence(self) -> None:
        entities = [
            ExtractedEntity(name="EPFL", type="ORGANIZATION", confidence=0.85),
            ExtractedEntity(name="Ecole Polytechnique Federale de Lausanne", type="ORGANIZATION", confidence=0.95),
        ]
        result = merge_alias_entities(entities)
        assert result[0].confidence == 0.95

    def test_preserves_non_alias_entities(self) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="GPT-5", type="TECHNOLOGY", confidence=0.90),
        ]
        result = merge_alias_entities(entities)
        assert len(result) == 2

    def test_only_merges_same_type(self) -> None:
        entities = [
            ExtractedEntity(name="MIT", type="ORGANIZATION", confidence=0.90),
            ExtractedEntity(name="Massachusetts Institute of Technology", type="LOCATION", confidence=0.85),
        ]
        result = merge_alias_entities(entities)
        assert len(result) == 2

    def test_merges_among_multiple_entities(self) -> None:
        entities = [
            ExtractedEntity(name="EPFL", type="ORGANIZATION", confidence=0.85),
            ExtractedEntity(name="Ecole Polytechnique Federale de Lausanne", type="ORGANIZATION", confidence=0.90),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="GPT-5", type="TECHNOLOGY", confidence=0.88),
        ]
        result = merge_alias_entities(entities)
        assert len(result) == 3
        names = {e.name for e in result}
        assert "EPFL" in names
        assert "OpenAI" in names
        assert "GPT-5" in names

    def test_empty_list_returns_empty(self) -> None:
        result = merge_alias_entities([])
        assert result == []
