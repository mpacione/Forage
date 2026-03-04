"""Tests for signal-to-signal relationship discovery."""
from __future__ import annotations

import pytest

from src.batch.signal_relationships import (
    CSV_HEADER,
    SignalRelationship,
    build_entity_to_signals_index,
    compute_jaccard_strength,
    discover_relationships,
    format_relationships_as_csv_rows,
    group_by_signal,
    summarize_discovery,
)
from src.models.signal import SignalCard
from tests.conftest import make_entity, make_signal


class TestBuildEntityToSignalsIndex:
    def test_empty_signals_returns_empty_dict(self) -> None:
        result = build_entity_to_signals_index([])
        assert result == {}

    def test_single_signal_with_entities(self) -> None:
        signal = make_signal({
            "id": "sig-1",
            "entity_ids": ["ent-a", "ent-b"],
        })
        result = build_entity_to_signals_index([signal])
        assert result == {
            "ent-a": ["sig-1"],
            "ent-b": ["sig-1"],
        }

    def test_two_signals_sharing_entity(self) -> None:
        signal_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "entity_ids": ["ent-shared", "ent-only-a"],
        })
        signal_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "entity_ids": ["ent-shared", "ent-only-b"],
        })
        result = build_entity_to_signals_index([signal_a, signal_b])
        assert result["ent-shared"] == ["sig-1", "sig-2"]
        assert result["ent-only-a"] == ["sig-1"]
        assert result["ent-only-b"] == ["sig-2"]

    def test_signal_with_no_entity_ids_skipped(self) -> None:
        signal = make_signal({"id": "sig-1", "entity_ids": []})
        result = build_entity_to_signals_index([signal])
        assert result == {}


class TestComputeJaccardStrength:
    def test_both_empty_returns_zero(self) -> None:
        assert compute_jaccard_strength(set(), set()) == 0.0

    def test_identical_sets_returns_one(self) -> None:
        assert compute_jaccard_strength({"a", "b"}, {"a", "b"}) == 1.0

    def test_disjoint_sets_returns_zero(self) -> None:
        assert compute_jaccard_strength({"a", "b"}, {"c", "d"}) == 0.0

    def test_partial_overlap(self) -> None:
        result = compute_jaccard_strength({"a", "b"}, {"b", "c"})
        assert result == pytest.approx(1 / 3)


def _make_card(title: str) -> SignalCard:
    return SignalCard(
        title=title,
        source_domain="example.com",
        source_url="https://example.com",
    )


class TestDiscoverRelationshipsBasicPairDiscovery:
    def test_two_signals_sharing_entity_produces_one_relationship(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "entity_ids": ["ent-shared"],
            "card": _make_card("Article A"),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "entity_ids": ["ent-shared"],
            "card": _make_card("Article B"),
        })
        entities = {"ent-shared": make_entity({"id": "ent-shared", "name": "OpenAI"})}

        result = discover_relationships([sig_a, sig_b], entities)

        assert len(result) == 1
        assert result[0].source_signal_id == "sig-1"
        assert result[0].target_signal_id == "sig-2"
        assert result[0].relationship_type == "shared_entities"

    def test_no_shared_entities_returns_empty(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "entity_ids": ["ent-a"],
            "card": _make_card("Article A"),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "entity_ids": ["ent-b"],
            "card": _make_card("Article B"),
        })
        entities = {
            "ent-a": make_entity({"id": "ent-a", "name": "A"}),
            "ent-b": make_entity({"id": "ent-b", "name": "B"}),
        }

        result = discover_relationships([sig_a, sig_b], entities)
        assert result == []

    def test_empty_signals_returns_empty(self) -> None:
        result = discover_relationships([], {})
        assert result == []

    def test_three_signals_only_two_share_entity(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "entity_ids": ["ent-shared"],
            "card": _make_card("Article A"),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "entity_ids": ["ent-shared"],
            "card": _make_card("Article B"),
        })
        sig_c = make_signal({
            "id": "sig-3",
            "url": "https://example.com/c",
            "entity_ids": ["ent-other"],
            "card": _make_card("Article C"),
        })
        entities = {
            "ent-shared": make_entity({"id": "ent-shared", "name": "OpenAI"}),
            "ent-other": make_entity({"id": "ent-other", "name": "Other"}),
        }

        result = discover_relationships([sig_a, sig_b, sig_c], entities)
        assert len(result) == 1
        assert result[0].source_signal_id == "sig-1"
        assert result[0].target_signal_id == "sig-2"


class TestDiscoverRelationshipsStrengthAndNames:
    def test_shared_entity_names_populated(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "entity_ids": ["ent-1", "ent-2"],
            "card": _make_card("Article A"),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "entity_ids": ["ent-1", "ent-2"],
            "card": _make_card("Article B"),
        })
        entities = {
            "ent-1": make_entity({"id": "ent-1", "name": "OpenAI"}),
            "ent-2": make_entity({"id": "ent-2", "name": "GPT-4"}),
        }

        result = discover_relationships([sig_a, sig_b], entities)

        assert len(result) == 1
        assert sorted(result[0].shared_entity_names) == ["GPT-4", "OpenAI"]

    def test_strength_reflects_jaccard_similarity(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "entity_ids": ["ent-shared-1", "ent-shared-2", "ent-only-a"],
            "card": _make_card("Article A"),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "entity_ids": ["ent-shared-1", "ent-shared-2", "ent-only-b"],
            "card": _make_card("Article B"),
        })
        entities = {
            "ent-shared-1": make_entity({"id": "ent-shared-1", "name": "A"}),
            "ent-shared-2": make_entity({"id": "ent-shared-2", "name": "B"}),
            "ent-only-a": make_entity({"id": "ent-only-a", "name": "C"}),
            "ent-only-b": make_entity({"id": "ent-only-b", "name": "D"}),
        }

        result = discover_relationships([sig_a, sig_b], entities)

        assert len(result) == 1
        assert result[0].strength == pytest.approx(2 / 4)

    def test_min_shared_entities_filters_weak_pairs(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "entity_ids": ["ent-shared", "ent-only-a"],
            "card": _make_card("Article A"),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "entity_ids": ["ent-shared", "ent-only-b"],
            "card": _make_card("Article B"),
        })
        entities = {
            "ent-shared": make_entity({"id": "ent-shared", "name": "OpenAI"}),
            "ent-only-a": make_entity({"id": "ent-only-a", "name": "A"}),
            "ent-only-b": make_entity({"id": "ent-only-b", "name": "B"}),
        }

        result = discover_relationships(
            [sig_a, sig_b], entities, min_shared_entities=2
        )
        assert result == []


class TestGroupBySignal:
    def test_single_pair_produces_entries_for_both_signals(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "card": _make_card("Article A"),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "card": _make_card("Article B"),
        })
        signals_by_id = {"sig-1": sig_a, "sig-2": sig_b}

        relationships = [
            SignalRelationship(
                source_signal_id="sig-1",
                target_signal_id="sig-2",
                target_title="Article B",
                relationship_type="shared_entities",
                strength=0.5,
                shared_entity_names=["OpenAI"],
            )
        ]

        result = group_by_signal(relationships, signals_by_id)

        assert "sig-1" in result
        assert "sig-2" in result
        assert len(result["sig-1"]) == 1
        assert len(result["sig-2"]) == 1
        assert result["sig-1"][0].signal_id == "sig-2"
        assert result["sig-1"][0].title == "Article B"
        assert result["sig-2"][0].signal_id == "sig-1"
        assert result["sig-2"][0].title == "Article A"
        assert result["sig-2"][0].strength == 0.5
        assert result["sig-2"][0].shared_entities == ["OpenAI"]

    def test_empty_relationships_returns_empty_dict(self) -> None:
        result = group_by_signal([], {})
        assert result == {}


class TestSummarizeDiscovery:
    def test_empty_relationships_returns_zeroes(self) -> None:
        result = summarize_discovery([], total_signal_count=0)

        assert result.total_signals == 0
        assert result.signals_with_relationships == 0
        assert result.total_relationship_pairs == 0
        assert result.avg_relationships_per_connected_signal == 0.0
        assert result.strongest_pair_strength == 0.0

    def test_multiple_pairs_produces_correct_counts(self) -> None:
        relationships = [
            SignalRelationship(
                source_signal_id="sig-1",
                target_signal_id="sig-2",
                target_title="B",
                relationship_type="shared_entities",
                strength=0.8,
                shared_entity_names=["OpenAI"],
            ),
            SignalRelationship(
                source_signal_id="sig-1",
                target_signal_id="sig-3",
                target_title="C",
                relationship_type="shared_entities",
                strength=0.3,
                shared_entity_names=["GPT-4"],
            ),
        ]

        result = summarize_discovery(relationships, total_signal_count=5)

        assert result.total_signals == 5
        assert result.signals_with_relationships == 3
        assert result.total_relationship_pairs == 2
        assert result.avg_relationships_per_connected_signal == pytest.approx(4 / 3)
        assert result.strongest_pair_strength == 0.8


class TestFormatRelationshipsAsCsvRows:
    def test_empty_returns_header_only(self) -> None:
        result = format_relationships_as_csv_rows([])
        assert len(result) == 1
        assert result[0] == CSV_HEADER

    def test_includes_header_and_data_rows(self) -> None:
        relationships = [
            SignalRelationship(
                source_signal_id="sig-1",
                target_signal_id="sig-2",
                target_title="Article B",
                relationship_type="shared_entities",
                strength=0.75,
                shared_entity_names=["OpenAI", "GPT-4"],
            )
        ]

        result = format_relationships_as_csv_rows(relationships)

        assert len(result) == 2
        assert result[0] == CSV_HEADER
        assert result[1] == [
            "sig-1", "sig-2", "Article B",
            "shared_entities", "0.75", "OpenAI;GPT-4",
        ]
