"""Corpus-relative foresight metrics — pure analysis functions."""
from __future__ import annotations

from dataclasses import dataclass
from statistics import median as _median

from src.batch.signal_relationships import compute_jaccard_strength
from src.models.signal import Signal


@dataclass(frozen=True)
class TopicMetrics:
    topic: str
    signal_count: int
    source_count: int
    source_diversity_ratio: float
    avg_signal_strength: float | None


def build_topic_to_signals_index(
    signals: list[Signal],
) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for signal in signals:
        if signal.id is None or signal.card is None:
            continue
        if not signal.card.topics:
            continue
        for topic in signal.card.topics:
            index.setdefault(topic, []).append(signal.id)
    return index


def compute_topic_metrics(
    topic_to_signal_ids: dict[str, list[str]],
    signals_by_id: dict[str, Signal],
) -> dict[str, TopicMetrics]:
    if not topic_to_signal_ids:
        return {}

    result: dict[str, TopicMetrics] = {}
    for topic, signal_ids in topic_to_signal_ids.items():
        domains: set[str] = set()
        strengths: list[float] = []

        for signal_id in signal_ids:
            signal = signals_by_id.get(signal_id)
            if signal is None:
                continue
            domains.add(signal.domain)
            if signal.card is not None and signal.card.signal_strength is not None:
                strengths.append(signal.card.signal_strength)

        signal_count = len(signal_ids)
        source_count = len(domains)
        avg_strength = (
            sum(strengths) / len(strengths) if strengths else None
        )

        result[topic] = TopicMetrics(
            topic=topic,
            signal_count=signal_count,
            source_count=source_count,
            source_diversity_ratio=source_count / signal_count,
            avg_signal_strength=avg_strength,
        )

    return result


def compute_signal_novelty(
    signals: list[Signal],
) -> dict[str, float]:
    qualifying = [
        s for s in signals
        if s.id is not None and s.card is not None and s.card.topics
    ]

    if not qualifying:
        return {}

    topic_sets = {
        s.id: set(s.card.topics)
        for s in qualifying
        if s.id is not None and s.card is not None
    }

    novelty: dict[str, float] = {}
    for sig_id, topics in topic_sets.items():
        max_similarity = 0.0
        for other_id, other_topics in topic_sets.items():
            if other_id == sig_id:
                continue
            similarity = compute_jaccard_strength(topics, other_topics)
            if similarity > max_similarity:
                max_similarity = similarity
        novelty[sig_id] = 1.0 - max_similarity

    return novelty


@dataclass(frozen=True)
class SignalForesightMetrics:
    signal_id: str
    title: str
    novelty_score: float
    source_diversity_score: float
    entity_overlap_count: int
    topic_count: int


def _compute_source_diversity_scores(
    signals: list[Signal],
    topic_metrics: dict[str, TopicMetrics],
) -> dict[str, float]:
    result: dict[str, float] = {}
    for signal in signals:
        if signal.id is None or signal.card is None or not signal.card.topics:
            continue
        ratios = [
            topic_metrics[t].source_diversity_ratio
            for t in signal.card.topics
            if t in topic_metrics
        ]
        result[signal.id] = sum(ratios) / len(ratios) if ratios else 0.0
    return result


def _compute_entity_overlap_counts(
    signals: list[Signal],
    entity_to_signals: dict[str, list[str]],
) -> dict[str, int]:
    result: dict[str, int] = {}
    for signal in signals:
        if signal.id is None or signal.card is None or not signal.card.topics:
            continue
        overlap = 0
        for entity_id in signal.entity_ids or []:
            signal_ids = entity_to_signals.get(entity_id, [])
            if len(signal_ids) > 1:
                overlap += 1
        result[signal.id] = overlap
    return result


def compute_signal_foresight_metrics(
    signals: list[Signal],
    entity_to_signals: dict[str, list[str]],
) -> list[SignalForesightMetrics]:
    qualifying = [
        s for s in signals
        if s.id is not None and s.card is not None and s.card.topics
    ]

    if not qualifying:
        return []

    signals_by_id = {s.id: s for s in qualifying if s.id is not None}

    topic_index = build_topic_to_signals_index(qualifying)
    topic_metrics = compute_topic_metrics(topic_index, signals_by_id)

    novelty_scores = compute_signal_novelty(qualifying)
    diversity_scores = _compute_source_diversity_scores(qualifying, topic_metrics)
    overlap_counts = _compute_entity_overlap_counts(qualifying, entity_to_signals)

    results: list[SignalForesightMetrics] = []
    for signal in qualifying:
        sig_id = signal.id
        if sig_id is None or signal.card is None:
            continue
        results.append(SignalForesightMetrics(
            signal_id=sig_id,
            title=signal.card.title,
            novelty_score=novelty_scores.get(sig_id, 1.0),
            source_diversity_score=diversity_scores.get(sig_id, 0.0),
            entity_overlap_count=overlap_counts.get(sig_id, 0),
            topic_count=len(signal.card.topics),
        ))

    results.sort(key=lambda m: -m.novelty_score)
    return results


@dataclass(frozen=True)
class ForesightAnalysisSummary:
    total_signals: int
    total_unique_topics: int
    avg_novelty: float
    median_novelty: float
    top_novel_signals: list[SignalForesightMetrics]
    top_saturated_topics: list[TopicMetrics]
    top_diverse_topics: list[TopicMetrics]


def summarize_foresight_analysis(
    signal_metrics: list[SignalForesightMetrics],
    topic_metrics: dict[str, TopicMetrics],
) -> ForesightAnalysisSummary:
    if not signal_metrics:
        return ForesightAnalysisSummary(
            total_signals=0,
            total_unique_topics=0,
            avg_novelty=0.0,
            median_novelty=0.0,
            top_novel_signals=[],
            top_saturated_topics=[],
            top_diverse_topics=[],
        )

    novelty_values = [m.novelty_score for m in signal_metrics]
    avg_novelty = sum(novelty_values) / len(novelty_values)
    median_novelty = _median(novelty_values)

    top_novel = sorted(
        signal_metrics, key=lambda m: -m.novelty_score
    )[:10]

    topic_list = list(topic_metrics.values())
    top_saturated = sorted(
        topic_list, key=lambda t: -t.signal_count
    )[:10]
    top_diverse = sorted(
        topic_list, key=lambda t: -t.source_diversity_ratio
    )[:10]

    return ForesightAnalysisSummary(
        total_signals=len(signal_metrics),
        total_unique_topics=len(topic_metrics),
        avg_novelty=avg_novelty,
        median_novelty=median_novelty,
        top_novel_signals=top_novel,
        top_saturated_topics=top_saturated,
        top_diverse_topics=top_diverse,
    )


SIGNAL_CSV_HEADER = [
    "signal_id", "title", "novelty_score",
    "source_diversity_score", "entity_overlap_count", "topic_count",
]


def format_signal_metrics_as_csv_rows(
    metrics: list[SignalForesightMetrics],
) -> list[list[str]]:
    rows: list[list[str]] = [SIGNAL_CSV_HEADER]
    for m in metrics:
        rows.append([
            m.signal_id,
            m.title,
            f"{m.novelty_score:.2f}",
            f"{m.source_diversity_score:.2f}",
            str(m.entity_overlap_count),
            str(m.topic_count),
        ])
    return rows


TOPIC_CSV_HEADER = [
    "topic", "signal_count", "source_count",
    "source_diversity_ratio", "avg_signal_strength",
]


def format_topic_metrics_as_csv_rows(
    metrics: dict[str, TopicMetrics],
) -> list[list[str]]:
    rows: list[list[str]] = [TOPIC_CSV_HEADER]
    sorted_topics = sorted(
        metrics.values(), key=lambda t: -t.signal_count
    )
    for t in sorted_topics:
        rows.append([
            t.topic,
            str(t.signal_count),
            str(t.source_count),
            f"{t.source_diversity_ratio:.2f}",
            f"{t.avg_signal_strength:.2f}" if t.avg_signal_strength is not None else "",
        ])
    return rows
