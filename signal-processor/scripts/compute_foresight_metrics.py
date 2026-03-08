#!/usr/bin/env python3
"""Compute corpus-relative foresight metrics and persist to signal cards."""
from __future__ import annotations

import argparse
import asyncio
import csv
from pathlib import Path

from src.batch.foresight_metrics import (
    build_topic_to_signals_index,
    compute_signal_foresight_metrics,
    compute_topic_metrics,
    format_signal_metrics_as_csv_rows,
    format_topic_metrics_as_csv_rows,
    summarize_foresight_analysis,
)
from src.batch.signal_relationships import build_entity_to_signals_index
from src.config.settings import Settings
from src.models.signal import Signal
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.repositories.protocols import SignalFilters

COMPLETED_STATUSES = [
    "entities_resolved",
    "graph_linking",
    "graph_linked",
    "implications_enriching",
    "implications_enriched",
    "image_generating",
    "completed",
]


async def _fetch_signals(
    signal_repo: Neo4jSignalRepository,
) -> list[Signal]:
    page_size = 100
    all_signals: list[Signal] = []

    for status in COMPLETED_STATUSES:
        offset = 0
        while True:
            result = await signal_repo.list_signals(
                SignalFilters(status=status, limit=page_size, offset=offset)
            )
            if not result.items:
                break
            all_signals.extend(result.items)
            if offset + page_size >= result.total:
                break
            offset += page_size

    return all_signals


async def _run(
    signal_output: Path,
    topic_output: Path,
    quiet: bool,
) -> None:
    settings = Settings()
    driver = create_async_driver(settings.neo4j)

    try:
        signal_repo = Neo4jSignalRepository(driver)

        if not quiet:
            print("Fetching signals...")
        signals = await _fetch_signals(signal_repo)
        if not quiet:
            print(f"Loaded {len(signals)} signals")

        entity_to_signals = build_entity_to_signals_index(signals)

        if not quiet:
            print("Computing foresight metrics...")
        signal_metrics = compute_signal_foresight_metrics(
            signals, entity_to_signals
        )

        qualifying = [
            s for s in signals
            if s.id is not None and s.card is not None and s.card.topics
        ]
        signals_by_id = {s.id: s for s in qualifying if s.id is not None}
        topic_index = build_topic_to_signals_index(qualifying)
        topic_metrics = compute_topic_metrics(topic_index, signals_by_id)

        signal_rows = format_signal_metrics_as_csv_rows(signal_metrics)
        with open(signal_output, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerows(signal_rows)
        if not quiet:
            print(f"Signal CSV written to {signal_output}")

        topic_rows = format_topic_metrics_as_csv_rows(topic_metrics)
        with open(topic_output, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerows(topic_rows)
        if not quiet:
            print(f"Topic CSV written to {topic_output}")

        if not quiet:
            summary = summarize_foresight_analysis(signal_metrics, topic_metrics)
            print("\n--- Foresight Analysis Summary ---")
            print(f"Total signals:        {summary.total_signals}")
            print(f"Total unique topics:  {summary.total_unique_topics}")
            print(f"Avg novelty:          {summary.avg_novelty:.3f}")
            print(f"Median novelty:       {summary.median_novelty:.3f}")

            if summary.top_novel_signals:
                print("\nTop 10 most novel signals:")
                for m in summary.top_novel_signals:
                    print(
                        f"  [{m.novelty_score:.3f}] {m.title} "
                        f"(diversity={m.source_diversity_score:.2f}, "
                        f"overlap={m.entity_overlap_count})"
                    )

            if summary.top_saturated_topics:
                print("\nTop 10 most saturated topics:")
                for t in summary.top_saturated_topics:
                    print(
                        f"  {t.topic}: {t.signal_count} signals, "
                        f"diversity={t.source_diversity_ratio:.2f}"
                    )

            if summary.top_diverse_topics:
                print("\nTop 10 most diverse topics:")
                for t in summary.top_diverse_topics:
                    print(
                        f"  {t.topic}: diversity={t.source_diversity_ratio:.2f}, "
                        f"{t.signal_count} signals"
                    )

        if signal_metrics:
            if not quiet:
                print("\nPersisting novelty_score and source_diversity_score to signal cards...")
            persisted_count = 0
            for m in signal_metrics:
                signal = signals_by_id.get(m.signal_id)
                if signal is None or signal.card is None:
                    continue
                signal.card.novelty_score = m.novelty_score
                signal.card.source_diversity_score = m.source_diversity_score
                await signal_repo.save_card(m.signal_id, signal.card)
                persisted_count += 1
            if not quiet:
                print(f"Updated {persisted_count} signal cards")

    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compute corpus-relative foresight metrics"
    )
    parser.add_argument(
        "--signal-output",
        type=Path,
        default=Path("foresight_signal_metrics.csv"),
        help="Signal metrics CSV path (default: foresight_signal_metrics.csv)",
    )
    parser.add_argument(
        "--topic-output",
        type=Path,
        default=Path("foresight_topic_metrics.csv"),
        help="Topic metrics CSV path (default: foresight_topic_metrics.csv)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress console output (for cron/automated runs)",
    )
    args = parser.parse_args()
    asyncio.run(_run(args.signal_output, args.topic_output, args.quiet))


if __name__ == "__main__":
    main()
