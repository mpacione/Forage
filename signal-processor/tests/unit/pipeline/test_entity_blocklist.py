from __future__ import annotations

from src.pipeline.entities.blocklist import (
    GENERIC_ENTITY_BLOCKLIST,
    filter_generic_entities,
)
from src.pipeline.entities.service import ExtractedEntity


class TestGenericEntityBlocklist:
    def test_blocklist_contains_hardware_terms(self) -> None:
        hardware_terms = {"sensor", "processor", "device", "chip", "hardware"}
        assert hardware_terms.issubset(GENERIC_ENTITY_BLOCKLIST)

    def test_blocklist_contains_software_terms(self) -> None:
        software_terms = {"software", "algorithm", "model", "system", "platform", "framework"}
        assert software_terms.issubset(GENERIC_ENTITY_BLOCKLIST)

    def test_blocklist_contains_generic_descriptors(self) -> None:
        descriptors = {"technology", "data", "tool", "application", "service", "solution"}
        assert descriptors.issubset(GENERIC_ENTITY_BLOCKLIST)

    def test_blocklist_contains_generic_science_terms(self) -> None:
        science_terms = {"protein", "molecule", "cell", "gene", "compound"}
        assert science_terms.issubset(GENERIC_ENTITY_BLOCKLIST)

    def test_blocklist_is_frozenset(self) -> None:
        assert isinstance(GENERIC_ENTITY_BLOCKLIST, frozenset)


class TestFilterGenericEntities:
    def test_filters_single_word_generic_entity(self) -> None:
        entities = [
            ExtractedEntity(name="sensor", type="TECHNOLOGY", confidence=0.85),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 1
        assert result[0].name == "OpenAI"

    def test_case_insensitive_matching(self) -> None:
        entities = [
            ExtractedEntity(name="Algorithm", type="CONCEPT", confidence=0.80),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_keeps_multi_word_entities_with_blocked_word(self) -> None:
        entities = [
            ExtractedEntity(name="quantum sensor", type="TECHNOLOGY", confidence=0.85),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 1

    def test_keeps_specific_named_entities(self) -> None:
        entities = [
            ExtractedEntity(name="GPT-4", type="PRODUCT", confidence=0.95),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="Sam Altman", type="PERSON", confidence=0.90),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 3

    def test_filters_multiple_generic_entities(self) -> None:
        entities = [
            ExtractedEntity(name="software", type="TECHNOLOGY", confidence=0.80),
            ExtractedEntity(name="platform", type="PRODUCT", confidence=0.75),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 1
        assert result[0].name == "OpenAI"

    def test_handles_empty_list(self) -> None:
        result = filter_generic_entities([])
        assert result == []

    def test_filters_plural_forms_of_blocked_terms(self) -> None:
        entities = [
            ExtractedEntity(name="sensors", type="TECHNOLOGY", confidence=0.85),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_filters_the_prefixed_generic_term(self) -> None:
        entities = [
            ExtractedEntity(name="the model", type="CONCEPT", confidence=0.80),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_keeps_proper_nouns_that_overlap_with_generic_terms(self) -> None:
        entities = [
            ExtractedEntity(name="The Platform", type="PRODUCT", confidence=0.90),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_filters_single_word_abbreviation_generic(self) -> None:
        entities = [
            ExtractedEntity(name="API", type="TECHNOLOGY", confidence=0.80),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_keeps_two_word_specific_compound(self) -> None:
        entities = [
            ExtractedEntity(name="CRISPR-Cas9", type="TECHNOLOGY", confidence=0.95),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 1
