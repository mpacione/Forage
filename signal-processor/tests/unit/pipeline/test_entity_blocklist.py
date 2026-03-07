from __future__ import annotations

from src.pipeline.entities.blocklist import (
    GENERIC_ENTITY_BLOCKLIST,
    PRONOUN_BLOCKLIST,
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


class TestPronounBlocklist:
    def test_blocklist_contains_common_subject_pronouns(self) -> None:
        subject_pronouns = {"i", "we", "they", "he", "she", "it", "you"}
        assert subject_pronouns.issubset(PRONOUN_BLOCKLIST)

    def test_blocklist_contains_object_pronouns(self) -> None:
        object_pronouns = {"me", "us", "them", "him", "her"}
        assert object_pronouns.issubset(PRONOUN_BLOCKLIST)

    def test_blocklist_contains_possessives(self) -> None:
        possessives = {"my", "our", "their", "his", "its", "your"}
        assert possessives.issubset(PRONOUN_BLOCKLIST)

    def test_blocklist_contains_reflexive_pronouns(self) -> None:
        reflexives = {"myself", "ourselves", "themselves"}
        assert reflexives.issubset(PRONOUN_BLOCKLIST)

    def test_blocklist_is_frozenset(self) -> None:
        assert isinstance(PRONOUN_BLOCKLIST, frozenset)


class TestFilterPronouns:
    def test_filters_pronoun_i(self) -> None:
        entities = [
            ExtractedEntity(name="I", type="PERSON", confidence=0.80),
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 1
        assert result[0].name == "OpenAI"

    def test_filters_pronoun_we_case_insensitive(self) -> None:
        entities = [
            ExtractedEntity(name="We", type="PERSON", confidence=0.80),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_filters_pronoun_they(self) -> None:
        entities = [
            ExtractedEntity(name="They", type="PERSON", confidence=0.80),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0


class TestFilterDeterminerPrefixes:
    def test_filters_entity_starting_with_a(self) -> None:
        entities = [
            ExtractedEntity(name="a parallelization tool", type="TECHNOLOGY", confidence=0.75),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_filters_entity_starting_with_an(self) -> None:
        entities = [
            ExtractedEntity(name="an autonomous loop", type="TECHNOLOGY", confidence=0.75),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_filters_entity_starting_with_some(self) -> None:
        entities = [
            ExtractedEntity(name="some engineers", type="PERSON", confidence=0.70),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_filters_entity_starting_with_any(self) -> None:
        entities = [
            ExtractedEntity(name="any browser", type="TECHNOLOGY", confidence=0.70),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_filters_entity_starting_with_this(self) -> None:
        entities = [
            ExtractedEntity(name="this approach", type="CONCEPT", confidence=0.70),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_filters_entity_starting_with_that(self) -> None:
        entities = [
            ExtractedEntity(name="that system", type="TECHNOLOGY", confidence=0.70),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_filters_entity_starting_with_these(self) -> None:
        entities = [
            ExtractedEntity(name="these agents", type="TECHNOLOGY", confidence=0.70),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_filters_entity_starting_with_those(self) -> None:
        entities = [
            ExtractedEntity(name="those systems", type="TECHNOLOGY", confidence=0.70),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 0

    def test_keeps_proper_nouns_starting_with_a(self) -> None:
        entities = [
            ExtractedEntity(name="Amazon Web Services", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 1

    def test_keeps_proper_nouns_starting_with_an(self) -> None:
        entities = [
            ExtractedEntity(name="Anthropic", type="ORGANIZATION", confidence=0.95),
        ]
        result = filter_generic_entities(entities)
        assert len(result) == 1
