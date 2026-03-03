from __future__ import annotations

import structlog.testing

from src.pipeline.entities.grounding import ground_entities
from src.pipeline.entities.service import ExtractedEntity


class TestGroundEntitiesBasicMatching:
    def test_returns_entities_whose_names_appear_in_text(self) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="GPT-5", type="TECHNOLOGY", confidence=0.92),
        ]
        text = "OpenAI has released GPT-5 with major improvements."

        result = ground_entities(entities, text)

        assert len(result) == 2
        names = {e.name for e in result}
        assert names == {"OpenAI", "GPT-5"}

    def test_filters_out_entities_not_found_in_text(self) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="Anthropic", type="ORGANIZATION", confidence=0.80),
        ]
        text = "OpenAI has released a new model."

        result = ground_entities(entities, text)

        assert len(result) == 1
        assert result[0].name == "OpenAI"

    def test_matches_entity_names_case_insensitively(self) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        text = "openai is leading the AI race."

        result = ground_entities(entities, text)

        assert len(result) == 1
        assert result[0].name == "OpenAI"


class TestGroundEntitiesSingleWordBoundary:
    def test_rejects_single_word_entity_that_is_substring_of_larger_word(
        self,
    ) -> None:
        entities = [
            ExtractedEntity(name="AI", type="CONCEPT", confidence=0.90),
        ]
        text = "She SAID something about technology."

        result = ground_entities(entities, text)

        assert len(result) == 0

    def test_accepts_single_word_entity_at_word_boundary(self) -> None:
        entities = [
            ExtractedEntity(name="AI", type="CONCEPT", confidence=0.90),
        ]
        text = "AI is transforming industries worldwide."

        result = ground_entities(entities, text)

        assert len(result) == 1
        assert result[0].name == "AI"


class TestGroundEntitiesMultiWordNames:
    def test_matches_multi_word_name_as_substring(self) -> None:
        entities = [
            ExtractedEntity(name="Sam Altman", type="PERSON", confidence=0.88),
        ]
        text = "Sam Altman announced the new model at the event."

        result = ground_entities(entities, text)

        assert len(result) == 1
        assert result[0].name == "Sam Altman"

    def test_matches_multi_word_name_when_only_surname_appears(self) -> None:
        entities = [
            ExtractedEntity(name="Sam Altman", type="PERSON", confidence=0.88),
        ]
        text = "Altman spoke at the conference about AI safety."

        result = ground_entities(entities, text)

        assert len(result) == 1
        assert result[0].name == "Sam Altman"

    def test_rejects_multi_word_name_when_neither_full_name_nor_surname_appears(
        self,
    ) -> None:
        entities = [
            ExtractedEntity(name="Sam Altman", type="PERSON", confidence=0.88),
        ]
        text = "The CEO made an announcement about new products."

        result = ground_entities(entities, text)

        assert len(result) == 0


class TestGroundEntitiesCompoundAndHyphenated:
    def test_matches_compound_word_entity(self) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]
        text = "The OpenAI team released new research."

        result = ground_entities(entities, text)

        assert len(result) == 1

    def test_matches_hyphenated_name_in_text(self) -> None:
        entities = [
            ExtractedEntity(name="Jean-Pierre", type="PERSON", confidence=0.85),
        ]
        text = "Jean-Pierre presented the research findings."

        result = ground_entities(entities, text)

        assert len(result) == 1

    def test_matches_hyphenated_surname_fallback_for_multi_word(self) -> None:
        entities = [
            ExtractedEntity(
                name="Jean-Pierre Dupont", type="PERSON", confidence=0.85
            ),
        ]
        text = "Dupont led the team to a breakthrough."

        result = ground_entities(entities, text)

        assert len(result) == 1


class TestGroundEntitiesEdgeCases:
    def test_returns_empty_list_for_empty_entity_list(self) -> None:
        result = ground_entities([], "Some text about technology.")

        assert result == []

    def test_returns_empty_list_for_empty_text(self) -> None:
        entities = [
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ]

        result = ground_entities(entities, "")

        assert result == []

    def test_matches_acronym_at_word_boundary(self) -> None:
        entities = [
            ExtractedEntity(name="NASA", type="ORGANIZATION", confidence=0.90),
        ]
        text = "NASA launched a new satellite into orbit."

        result = ground_entities(entities, text)

        assert len(result) == 1


class TestGroundEntitiesLogging:
    def test_logs_warning_for_rejected_entities(self) -> None:
        entities = [
            ExtractedEntity(
                name="Hallucinated Corp", type="ORGANIZATION", confidence=0.70
            ),
        ]
        text = "Nothing relevant here."

        with structlog.testing.capture_logs() as captured:
            ground_entities(entities, text)

        warning_logs = [
            log for log in captured if log.get("log_level") == "warning"
        ]
        assert len(warning_logs) == 1
        assert warning_logs[0]["entity_name"] == "Hallucinated Corp"
