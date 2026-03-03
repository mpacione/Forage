from __future__ import annotations

from src.batch.progress import BatchProgress, calculate_batch_progress


class TestCalculateBatchProgress:
    def test_empty_counts_returns_all_zeros(self) -> None:
        result = calculate_batch_progress({})

        assert result == BatchProgress(
            counts_by_status={},
            total=0,
            completed=0,
            failed=0,
            in_progress=0,
            pending=0,
            completion_percentage=0.0,
        )

    def test_mixed_statuses_categorized_correctly(self) -> None:
        counts = {
            "pending": 100,
            "extracting": 5,
            "extracted": 20,
            "structuring": 3,
            "structured": 10,
            "implications_enriched": 50,
            "failed": 12,
        }

        result = calculate_batch_progress(counts)

        assert result.total == 200
        assert result.completed == 50
        assert result.failed == 12
        assert result.in_progress == 8
        assert result.pending == 130
        assert result.completion_percentage == 25.0

    def test_all_terminal_returns_100_percent(self) -> None:
        counts = {
            "implications_enriched": 90,
            "failed": 10,
        }

        result = calculate_batch_progress(counts)

        assert result.total == 100
        assert result.completed == 90
        assert result.failed == 10
        assert result.completion_percentage == 90.0
