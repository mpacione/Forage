"""TDD tests for entity hallucination audit."""
from __future__ import annotations

from src.batch.entity_audit import (
    CSV_HEADER,
    EntitySignalMatch,
    MatchCategory,
    build_entity_signal_matches,
    categorize_match,
    format_matches_as_csv_rows,
    summarize_audit,
)
from tests.conftest import make_entity, make_signal


class TestCategorizeMatchSingleWord:
    def test_single_word_at_word_boundary_returns_exact(self) -> None:
        result = categorize_match("OpenAI", "OpenAI released a new model.")
        assert result == MatchCategory.EXACT

    def test_single_word_case_insensitive_returns_exact(self) -> None:
        result = categorize_match("OpenAI", "openai is leading AI research.")
        assert result == MatchCategory.EXACT

    def test_single_word_not_in_text_returns_no_match(self) -> None:
        result = categorize_match("Anthropic", "OpenAI released a new model.")
        assert result == MatchCategory.NO_MATCH

    def test_single_word_as_substring_of_larger_word_returns_no_match(self) -> None:
        result = categorize_match("AI", "She SAID something about technology.")
        assert result == MatchCategory.NO_MATCH


class TestCategorizeMatchMultiWord:
    def test_full_name_found_returns_exact(self) -> None:
        result = categorize_match("Sam Altman", "Sam Altman announced the release.")
        assert result == MatchCategory.EXACT

    def test_full_name_case_insensitive_returns_exact(self) -> None:
        result = categorize_match("Sam Altman", "sam altman presented today.")
        assert result == MatchCategory.EXACT


class TestCategorizeMatchSurnameFallback:
    def test_only_surname_found_returns_surname_fallback(self) -> None:
        result = categorize_match("Sam Altman", "Altman spoke at the conference.")
        assert result == MatchCategory.SURNAME_FALLBACK

    def test_surname_case_insensitive_returns_surname_fallback(self) -> None:
        result = categorize_match("Sam Altman", "altman spoke at the conference.")
        assert result == MatchCategory.SURNAME_FALLBACK

    def test_neither_full_name_nor_surname_returns_no_match(self) -> None:
        result = categorize_match("Sam Altman", "The CEO made a speech.")
        assert result == MatchCategory.NO_MATCH


class TestBuildEntitySignalMatches:
    def test_produces_match_for_each_entity_signal_pair(self) -> None:
        signal = make_signal({
            "id": "sig-1",
            "raw_markdown": "OpenAI released GPT-5 today.",
        })
        entities = [
            make_entity({"id": "ent-1", "name": "OpenAI", "type": "ORGANIZATION"}),
            make_entity({"id": "ent-2", "name": "GPT-5", "type": "TECHNOLOGY"}),
        ]

        result = build_entity_signal_matches([(signal, entities)])

        assert len(result) == 2
        assert result[0].match_category == MatchCategory.EXACT
        assert result[1].match_category == MatchCategory.EXACT

    def test_empty_input_returns_empty_list(self) -> None:
        result = build_entity_signal_matches([])
        assert result == []

    def test_entity_not_in_signal_returns_no_match(self) -> None:
        signal = make_signal({
            "id": "sig-1",
            "raw_markdown": "Anthropic is growing rapidly.",
        })
        entity = make_entity({"id": "ent-1", "name": "OpenAI", "type": "ORGANIZATION"})

        result = build_entity_signal_matches([(signal, [entity])])

        assert len(result) == 1
        assert result[0].match_category == MatchCategory.NO_MATCH
        assert result[0].signal_id == "sig-1"
        assert result[0].entity_name == "OpenAI"


class TestSummarizeAudit:
    def test_empty_matches_returns_zeroed_summary(self) -> None:
        result = summarize_audit([], [])
        assert result.total_pairs == 0
        assert result.grounded_percentage == 0.0
        assert result.entities_with_no_match == []

    def test_counts_each_category_correctly(self) -> None:
        matches = [
            EntitySignalMatch(
                entity_id="e1", entity_name="OpenAI", entity_type="ORGANIZATION",
                signal_id="s1", signal_url="http://a.com", match_category=MatchCategory.EXACT,
            ),
            EntitySignalMatch(
                entity_id="e2", entity_name="Sam Altman", entity_type="PERSON",
                signal_id="s1", signal_url="http://a.com", match_category=MatchCategory.SURNAME_FALLBACK,
            ),
            EntitySignalMatch(
                entity_id="e3", entity_name="Phantom Corp", entity_type="ORGANIZATION",
                signal_id="s1", signal_url="http://a.com", match_category=MatchCategory.NO_MATCH,
            ),
        ]

        result = summarize_audit(matches, [])

        assert result.total_pairs == 3
        assert result.exact_count == 1
        assert result.surname_fallback_count == 1
        assert result.no_match_count == 1
        assert result.grounded_percentage == 66.7
        assert result.entities_with_no_match == ["Phantom Corp"]


class TestSummarizeAuditHighMentionGaps:
    def test_detects_high_mention_entity_missing_in_some_signals(self) -> None:
        entity = make_entity({"id": "e1", "name": "OpenAI", "type": "ORGANIZATION", "mention_count": 5})
        matches = [
            EntitySignalMatch(
                entity_id="e1", entity_name="OpenAI", entity_type="ORGANIZATION",
                signal_id="s1", signal_url="http://a.com", match_category=MatchCategory.EXACT,
            ),
            EntitySignalMatch(
                entity_id="e1", entity_name="OpenAI", entity_type="ORGANIZATION",
                signal_id="s2", signal_url="http://b.com", match_category=MatchCategory.NO_MATCH,
            ),
        ]

        result = summarize_audit(matches, [entity], mention_count_threshold=3)

        assert len(result.high_mention_entities_with_gaps) == 1
        gap = result.high_mention_entities_with_gaps[0]
        assert gap.entity_name == "OpenAI"
        assert gap.total_signals == 2
        assert gap.grounded_signals == 1
        assert gap.ungrounded_signal_ids == ["s2"]

    def test_ignores_low_mention_entities_for_gap_detection(self) -> None:
        entity = make_entity({"id": "e1", "name": "OpenAI", "type": "ORGANIZATION", "mention_count": 1})
        matches = [
            EntitySignalMatch(
                entity_id="e1", entity_name="OpenAI", entity_type="ORGANIZATION",
                signal_id="s1", signal_url="http://a.com", match_category=MatchCategory.NO_MATCH,
            ),
        ]

        result = summarize_audit(matches, [entity], mention_count_threshold=3)

        assert result.high_mention_entities_with_gaps == []


class TestFormatMatchesAsCsvRows:
    def test_includes_header_and_data_rows(self) -> None:
        matches = [
            EntitySignalMatch(
                entity_id="e1", entity_name="OpenAI", entity_type="ORGANIZATION",
                signal_id="s1", signal_url="http://a.com", match_category=MatchCategory.EXACT,
            ),
        ]

        rows = format_matches_as_csv_rows(matches)

        assert len(rows) == 2
        assert rows[0] == CSV_HEADER
        assert rows[1] == ["e1", "OpenAI", "ORGANIZATION", "s1", "http://a.com", "exact"]

    def test_empty_matches_returns_header_only(self) -> None:
        rows = format_matches_as_csv_rows([])
        assert len(rows) == 1
        assert rows[0] == CSV_HEADER
