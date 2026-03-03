from __future__ import annotations

import pytest

from src.batch.ingestion import IngestionResult, ingest_urls
from src.batch.parser import SlackUrlEntry
from src.models.signal import ProcessingStatus
from tests.conftest import InMemorySignalRepository


def _entry(
    url: str = "https://example.com/article",
    channel: str = "test-channel",
    posted_by: str = "@U123",
    posted_at: str = "2025-01-01 10:00",
    context: str = "Some context",
) -> SlackUrlEntry:
    return SlackUrlEntry(
        url=url,
        channel=channel,
        posted_by=posted_by,
        posted_at=posted_at,
        context=context,
    )


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


class TestIngestUrls:
    async def test_empty_entries_returns_all_zero_counts(
        self, signal_repo: InMemorySignalRepository
    ) -> None:
        result = await ingest_urls([], signal_repo)

        assert result == IngestionResult(
            total_parsed=0, created=0, skipped_duplicate=0, skipped_invalid=0
        )

    async def test_creates_signals_with_pending_status(
        self, signal_repo: InMemorySignalRepository
    ) -> None:
        entries = [
            _entry(url="https://example.com/a"),
            _entry(url="https://example.com/b"),
            _entry(url="https://example.com/c"),
        ]

        result = await ingest_urls(entries, signal_repo)

        assert result.created == 3
        assert result.total_parsed == 3

        for url in ["https://example.com/a", "https://example.com/b", "https://example.com/c"]:
            signal = await signal_repo.get_by_url(url)
            assert signal is not None
            assert signal.processing_status == ProcessingStatus.PENDING

    async def test_skips_duplicate_urls_within_batch(
        self, signal_repo: InMemorySignalRepository
    ) -> None:
        entries = [
            _entry(url="https://example.com/same"),
            _entry(url="https://example.com/same"),
        ]

        result = await ingest_urls(entries, signal_repo)

        assert result.created == 1
        assert result.skipped_duplicate == 1

    async def test_skips_invalid_urls(
        self, signal_repo: InMemorySignalRepository
    ) -> None:
        entries = [
            _entry(url="not-a-url"),
            _entry(url="ftp://wrong.protocol.com"),
            _entry(url="https://valid.com/article"),
        ]

        result = await ingest_urls(entries, signal_repo)

        assert result.created == 1
        assert result.skipped_invalid == 2

    async def test_normalizes_urls_before_creation(
        self, signal_repo: InMemorySignalRepository
    ) -> None:
        entries = [
            _entry(url="https://example.com/article?utm_source=twitter&utm_medium=social"),
        ]

        result = await ingest_urls(entries, signal_repo)

        assert result.created == 1
        signal = await signal_repo.get_by_url("https://example.com/article")
        assert signal is not None

    async def test_normalized_duplicates_caught(
        self, signal_repo: InMemorySignalRepository
    ) -> None:
        entries = [
            _entry(url="https://example.com/article"),
            _entry(url="https://example.com/article?utm_source=twitter"),
        ]

        result = await ingest_urls(entries, signal_repo)

        assert result.created == 1
        assert result.skipped_duplicate == 1

    async def test_skips_urls_already_in_repo(
        self, signal_repo: InMemorySignalRepository
    ) -> None:
        from tests.conftest import make_signal

        existing = make_signal({
            "url": "https://example.com/existing",
            "processing_status": ProcessingStatus.EXTRACTED,
        })
        await signal_repo.create(existing)

        entries = [
            _entry(url="https://example.com/existing"),
            _entry(url="https://example.com/new-one"),
        ]

        result = await ingest_urls(entries, signal_repo)

        assert result.created == 1
        assert result.skipped_duplicate == 1

    async def test_sets_source_type_to_slack_import(
        self, signal_repo: InMemorySignalRepository
    ) -> None:
        entries = [_entry(url="https://example.com/slack-url")]

        await ingest_urls(entries, signal_repo)

        signal = await signal_repo.get_by_url("https://example.com/slack-url")
        assert signal is not None
        assert signal.source_type == "slack_import"
