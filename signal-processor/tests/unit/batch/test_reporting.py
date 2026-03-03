from __future__ import annotations

from src.batch.reporting import FailureSummary, summarize_failures
from src.models.signal import ProcessingStatus, Signal
from tests.conftest import make_signal


class TestSummarizeFailures:
    def test_empty_list_returns_all_zeros(self) -> None:
        result = summarize_failures([])

        assert result == FailureSummary(
            total_failed=0, by_stage={}, details=[]
        )

    def test_groups_failures_by_stage(self) -> None:
        signals = [
            make_signal({
                "url": "https://example.com/a",
                "processing_status": ProcessingStatus.FAILED,
                "failure_stage": "extracting",
                "failure_message": "Timeout",
            }),
            make_signal({
                "url": "https://example.com/b",
                "processing_status": ProcessingStatus.FAILED,
                "failure_stage": "extracting",
                "failure_message": "404 Not Found",
            }),
            make_signal({
                "url": "https://example.com/c",
                "processing_status": ProcessingStatus.FAILED,
                "failure_stage": "structuring",
                "failure_message": "LLM error",
            }),
        ]

        result = summarize_failures(signals)

        assert result.total_failed == 3
        assert result.by_stage == {"extracting": 2, "structuring": 1}

    def test_details_contain_all_urls_and_messages(self) -> None:
        signals = [
            make_signal({
                "url": "https://example.com/fail1",
                "processing_status": ProcessingStatus.FAILED,
                "failure_stage": "extracting",
                "failure_message": "Connection refused",
            }),
        ]

        result = summarize_failures(signals)

        assert len(result.details) == 1
        assert result.details[0].url == "https://example.com/fail1"
        assert result.details[0].stage == "extracting"
        assert result.details[0].error_message == "Connection refused"
