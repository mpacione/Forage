"""Tests for corpus-relative foresight metrics."""
from __future__ import annotations

import pytest

from src.batch.foresight_metrics import (
    SIGNAL_CSV_HEADER,
    TOPIC_CSV_HEADER,
    SignalForesightMetrics,
    TopicMetrics,
    build_topic_to_signals_index,
    compute_signal_foresight_metrics,
    compute_signal_novelty,
    compute_topic_metrics,
    format_signal_metrics_as_csv_rows,
    format_topic_metrics_as_csv_rows,
    summarize_foresight_analysis,
)
from src.models.signal import SignalCard
from tests.conftest import make_signal


def _make_card_with_topics(
    title: str,
    topics: list[str],
    signal_strength: float | None = None,
) -> SignalCard:
    return SignalCard(
        title=title,
        source_domain="example.com",
        source_url="https://example.com",
        topics=topics,
        signal_strength=signal_strength,
    )


class TestBuildTopicToSignalsIndex:
    def test_empty_signals_returns_empty_dict(self) -> None:
        result = build_topic_to_signals_index([])
        assert result == {}

    def test_single_signal_with_two_topics(self) -> None:
        signal = make_signal({
            "id": "sig-1",
            "card": _make_card_with_topics("Article A", ["ai", "ml"]),
        })
        result = build_topic_to_signals_index([signal])
        assert result == {
            "ai": ["sig-1"],
            "ml": ["sig-1"],
        }

    def test_two_signals_sharing_topic(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "card": _make_card_with_topics("Article A", ["ai", "robotics"]),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "card": _make_card_with_topics("Article B", ["ai", "ethics"]),
        })
        result = build_topic_to_signals_index([sig_a, sig_b])
        assert result["ai"] == ["sig-1", "sig-2"]
        assert result["robotics"] == ["sig-1"]
        assert result["ethics"] == ["sig-2"]

    def test_signal_without_card_skipped(self) -> None:
        signal = make_signal({"id": "sig-1"})
        result = build_topic_to_signals_index([signal])
        assert result == {}

    def test_signal_without_id_skipped(self) -> None:
        signal = make_signal({
            "card": _make_card_with_topics("Article A", ["ai"]),
        })
        result = build_topic_to_signals_index([signal])
        assert result == {}

    def test_signal_with_empty_topics_skipped(self) -> None:
        signal = make_signal({
            "id": "sig-1",
            "card": _make_card_with_topics("Article A", []),
        })
        result = build_topic_to_signals_index([signal])
        assert result == {}


class TestComputeTopicMetrics:
    def test_empty_index_returns_empty_dict(self) -> None:
        result = compute_topic_metrics({}, {})
        assert result == {}

    def test_single_topic_single_signal(self) -> None:
        sig = make_signal({
            "id": "sig-1",
            "domain": "example.com",
            "card": _make_card_with_topics("Article A", ["ai"], signal_strength=0.8),
        })
        signals_by_id = {"sig-1": sig}
        topic_index = {"ai": ["sig-1"]}

        result = compute_topic_metrics(topic_index, signals_by_id)

        assert result["ai"].signal_count == 1
        assert result["ai"].source_count == 1
        assert result["ai"].source_diversity_ratio == 1.0
        assert result["ai"].avg_signal_strength == 0.8

    def test_same_domain_lowers_diversity(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "domain": "example.com",
            "card": _make_card_with_topics("A", ["ai"]),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "domain": "example.com",
            "card": _make_card_with_topics("B", ["ai"]),
        })
        signals_by_id = {"sig-1": sig_a, "sig-2": sig_b}
        topic_index = {"ai": ["sig-1", "sig-2"]}

        result = compute_topic_metrics(topic_index, signals_by_id)

        assert result["ai"].signal_count == 2
        assert result["ai"].source_count == 1
        assert result["ai"].source_diversity_ratio == 0.5

    def test_different_domains_raises_diversity(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://a.com/article",
            "domain": "a.com",
            "card": _make_card_with_topics("A", ["ai"]),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://b.com/article",
            "domain": "b.com",
            "card": _make_card_with_topics("B", ["ai"]),
        })
        signals_by_id = {"sig-1": sig_a, "sig-2": sig_b}
        topic_index = {"ai": ["sig-1", "sig-2"]}

        result = compute_topic_metrics(topic_index, signals_by_id)

        assert result["ai"].source_count == 2
        assert result["ai"].source_diversity_ratio == 1.0

    def test_avg_strength_from_non_none_values(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "domain": "example.com",
            "card": _make_card_with_topics("A", ["ai"], signal_strength=0.8),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "domain": "example.com",
            "card": _make_card_with_topics("B", ["ai"], signal_strength=0.6),
        })
        sig_c = make_signal({
            "id": "sig-3",
            "url": "https://example.com/c",
            "domain": "example.com",
            "card": _make_card_with_topics("C", ["ai"]),
        })
        signals_by_id = {"sig-1": sig_a, "sig-2": sig_b, "sig-3": sig_c}
        topic_index = {"ai": ["sig-1", "sig-2", "sig-3"]}

        result = compute_topic_metrics(topic_index, signals_by_id)

        assert result["ai"].avg_signal_strength == pytest.approx(0.7)

    def test_all_none_strengths_returns_none(self) -> None:
        sig = make_signal({
            "id": "sig-1",
            "domain": "example.com",
            "card": _make_card_with_topics("A", ["ai"]),
        })
        signals_by_id = {"sig-1": sig}
        topic_index = {"ai": ["sig-1"]}

        result = compute_topic_metrics(topic_index, signals_by_id)

        assert result["ai"].avg_signal_strength is None


class TestComputeSignalNovelty:
    def test_single_signal_has_novelty_one(self) -> None:
        sig = make_signal({
            "id": "sig-1",
            "card": _make_card_with_topics("Article A", ["ai"]),
        })
        result = compute_signal_novelty([sig])
        assert result["sig-1"] == 1.0

    def test_identical_topics_produce_novelty_zero(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "card": _make_card_with_topics("A", ["ai", "ml"]),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "card": _make_card_with_topics("B", ["ai", "ml"]),
        })
        result = compute_signal_novelty([sig_a, sig_b])
        assert result["sig-1"] == 0.0
        assert result["sig-2"] == 0.0

    def test_disjoint_topics_produce_novelty_one(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "card": _make_card_with_topics("A", ["ai"]),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "card": _make_card_with_topics("B", ["finance"]),
        })
        result = compute_signal_novelty([sig_a, sig_b])
        assert result["sig-1"] == 1.0
        assert result["sig-2"] == 1.0

    def test_partial_overlap_produces_intermediate_novelty(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "card": _make_card_with_topics("A", ["ai", "ml"]),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "card": _make_card_with_topics("B", ["ml", "nlp"]),
        })
        result = compute_signal_novelty([sig_a, sig_b])
        # Jaccard of {ai,ml} vs {ml,nlp} = 1/3, novelty = 2/3
        assert result["sig-1"] == pytest.approx(2 / 3)
        assert result["sig-2"] == pytest.approx(2 / 3)

    def test_signals_without_card_excluded(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "card": _make_card_with_topics("A", ["ai"]),
        })
        sig_no_card = make_signal({"id": "sig-2", "url": "https://example.com/b"})
        result = compute_signal_novelty([sig_a, sig_no_card])
        assert "sig-1" in result
        assert "sig-2" not in result


class TestComputeSignalForesightMetrics:
    def test_empty_signals_returns_empty_list(self) -> None:
        result = compute_signal_foresight_metrics([], {})
        assert result == []

    def test_single_signal_computes_all_metrics(self) -> None:
        sig = make_signal({
            "id": "sig-1",
            "domain": "example.com",
            "entity_ids": ["ent-1"],
            "card": _make_card_with_topics("Article A", ["ai", "ml"]),
        })
        entity_to_signals = {"ent-1": ["sig-1"]}

        result = compute_signal_foresight_metrics([sig], entity_to_signals)

        assert len(result) == 1
        assert result[0].signal_id == "sig-1"
        assert result[0].title == "Article A"
        assert result[0].novelty_score == 1.0
        assert result[0].source_diversity_score == 1.0
        assert result[0].entity_overlap_count == 0
        assert result[0].topic_count == 2

    def test_results_sorted_by_novelty_descending(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "domain": "example.com",
            "card": _make_card_with_topics("A", ["ai", "ml"]),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "domain": "example.com",
            "card": _make_card_with_topics("B", ["ai", "ml"]),
        })
        sig_c = make_signal({
            "id": "sig-3",
            "url": "https://example.com/c",
            "domain": "example.com",
            "card": _make_card_with_topics("C", ["finance", "markets"]),
        })

        result = compute_signal_foresight_metrics(
            [sig_a, sig_b, sig_c], {}
        )

        assert len(result) == 3
        assert result[0].novelty_score >= result[1].novelty_score
        assert result[1].novelty_score >= result[2].novelty_score
        # sig_c has disjoint topics from a and b, so highest novelty
        assert result[0].signal_id == "sig-3"

    def test_entity_overlap_reflects_shared_entities(self) -> None:
        sig_a = make_signal({
            "id": "sig-1",
            "url": "https://example.com/a",
            "domain": "example.com",
            "entity_ids": ["ent-shared", "ent-only-a"],
            "card": _make_card_with_topics("A", ["ai"]),
        })
        sig_b = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
            "domain": "example.com",
            "entity_ids": ["ent-shared"],
            "card": _make_card_with_topics("B", ["ai"]),
        })
        entity_to_signals = {
            "ent-shared": ["sig-1", "sig-2"],
            "ent-only-a": ["sig-1"],
        }

        result = compute_signal_foresight_metrics(
            [sig_a, sig_b], entity_to_signals
        )

        metrics_by_id = {m.signal_id: m for m in result}
        assert metrics_by_id["sig-1"].entity_overlap_count == 1
        assert metrics_by_id["sig-2"].entity_overlap_count == 1

    def test_signals_without_card_excluded(self) -> None:
        sig_with = make_signal({
            "id": "sig-1",
            "card": _make_card_with_topics("A", ["ai"]),
        })
        sig_without = make_signal({
            "id": "sig-2",
            "url": "https://example.com/b",
        })

        result = compute_signal_foresight_metrics(
            [sig_with, sig_without], {}
        )

        assert len(result) == 1
        assert result[0].signal_id == "sig-1"


def _make_signal_metrics(
    signal_id: str,
    novelty: float,
) -> SignalForesightMetrics:
    return SignalForesightMetrics(
        signal_id=signal_id,
        title=f"Article {signal_id}",
        novelty_score=novelty,
        source_diversity_score=0.5,
        entity_overlap_count=0,
        topic_count=2,
    )


def _make_topic_metrics(
    topic: str,
    signal_count: int,
    source_diversity_ratio: float = 0.5,
) -> TopicMetrics:
    return TopicMetrics(
        topic=topic,
        signal_count=signal_count,
        source_count=int(signal_count * source_diversity_ratio),
        source_diversity_ratio=source_diversity_ratio,
        avg_signal_strength=0.7,
    )


class TestSummarizeForesightAnalysis:
    def test_empty_metrics_returns_zeroed_summary(self) -> None:
        result = summarize_foresight_analysis([], {})

        assert result.total_signals == 0
        assert result.total_unique_topics == 0
        assert result.avg_novelty == 0.0
        assert result.median_novelty == 0.0
        assert result.top_novel_signals == []
        assert result.top_saturated_topics == []
        assert result.top_diverse_topics == []

    def test_correct_totals_and_averages(self) -> None:
        signal_metrics = [
            _make_signal_metrics("sig-1", 0.2),
            _make_signal_metrics("sig-2", 0.5),
            _make_signal_metrics("sig-3", 0.8),
        ]
        topic_metrics = {
            "ai": _make_topic_metrics("ai", 10),
            "ml": _make_topic_metrics("ml", 5),
            "nlp": _make_topic_metrics("nlp", 3),
        }

        result = summarize_foresight_analysis(signal_metrics, topic_metrics)

        assert result.total_signals == 3
        assert result.total_unique_topics == 3
        assert result.avg_novelty == pytest.approx(0.5)
        assert result.median_novelty == pytest.approx(0.5)

    def test_top_lists_capped_at_ten(self) -> None:
        signal_metrics = [
            _make_signal_metrics(f"sig-{i}", i / 15.0)
            for i in range(15)
        ]
        topic_metrics = {
            f"topic-{i}": _make_topic_metrics(f"topic-{i}", i + 1)
            for i in range(15)
        }

        result = summarize_foresight_analysis(signal_metrics, topic_metrics)

        assert len(result.top_novel_signals) == 10
        assert len(result.top_saturated_topics) == 10
        assert len(result.top_diverse_topics) == 10


class TestFormatSignalMetricsAsCsvRows:
    def test_empty_returns_header_only(self) -> None:
        result = format_signal_metrics_as_csv_rows([])
        assert len(result) == 1
        assert result[0] == SIGNAL_CSV_HEADER

    def test_includes_header_and_data_rows(self) -> None:
        metrics = [
            SignalForesightMetrics(
                signal_id="sig-1",
                title="Article A",
                novelty_score=0.85,
                source_diversity_score=0.67,
                entity_overlap_count=3,
                topic_count=4,
            )
        ]

        result = format_signal_metrics_as_csv_rows(metrics)

        assert len(result) == 2
        assert result[0] == SIGNAL_CSV_HEADER
        assert result[1] == [
            "sig-1", "Article A", "0.85", "0.67", "3", "4",
        ]


class TestFormatTopicMetricsAsCsvRows:
    def test_empty_returns_header_only(self) -> None:
        result = format_topic_metrics_as_csv_rows({})
        assert len(result) == 1
        assert result[0] == TOPIC_CSV_HEADER

    def test_includes_header_and_data_sorted_by_signal_count(self) -> None:
        metrics = {
            "ai": TopicMetrics(
                topic="ai",
                signal_count=10,
                source_count=5,
                source_diversity_ratio=0.5,
                avg_signal_strength=0.7,
            ),
            "ml": TopicMetrics(
                topic="ml",
                signal_count=20,
                source_count=15,
                source_diversity_ratio=0.75,
                avg_signal_strength=0.8,
            ),
        }

        result = format_topic_metrics_as_csv_rows(metrics)

        assert len(result) == 3
        assert result[0] == TOPIC_CSV_HEADER
        # ml has higher signal_count, so comes first
        assert result[1][0] == "ml"
        assert result[2][0] == "ai"

    def test_none_avg_strength_renders_as_empty_string(self) -> None:
        metrics = {
            "ai": TopicMetrics(
                topic="ai",
                signal_count=1,
                source_count=1,
                source_diversity_ratio=1.0,
                avg_signal_strength=None,
            ),
        }

        result = format_topic_metrics_as_csv_rows(metrics)

        assert result[1][-1] == ""
