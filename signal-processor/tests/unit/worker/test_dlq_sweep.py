from __future__ import annotations

import asyncio

from src.models.dead_letter import ErrorType
from src.models.signal import ProcessingStatus
from src.worker.polling import PollingWorker
from tests.conftest import (
    InMemoryDeadLetterRepository,
    InMemorySignalRepository,
    make_dead_letter_entry,
    make_signal,
)


class FakeDispatcher:
    def __init__(self) -> None:
        self.dispatched: list = []

    async def dispatch(self, signal: object) -> bool:
        self.dispatched.append(signal)
        return False


def _make_worker(
    signal_repo: InMemorySignalRepository,
    dead_letter_repo: InMemoryDeadLetterRepository,
) -> PollingWorker:
    return PollingWorker(
        signal_repo=signal_repo,
        dispatcher=FakeDispatcher(),
        poll_interval=0.01,
        dead_letter_repo=dead_letter_repo,
        dlq_sweep_interval=0.01,
    )


class TestResetForRetry:
    async def test_sets_signal_to_target_status(
        self,
    ) -> None:
        repo = InMemorySignalRepository()
        signal = make_signal({
            "processing_status": ProcessingStatus.FAILED,
            "failure_stage": "structuring",
            "failure_message": "LLM timeout",
        })
        signal_id = await repo.create(signal)

        await repo.reset_for_retry(signal_id, ProcessingStatus.EXTRACTED.value)

        updated = await repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED

    async def test_clears_failure_info(
        self,
    ) -> None:
        repo = InMemorySignalRepository()
        signal = make_signal({
            "processing_status": ProcessingStatus.FAILED,
            "failure_stage": "structuring",
            "failure_message": "LLM timeout",
        })
        signal_id = await repo.create(signal)

        await repo.reset_for_retry(signal_id, ProcessingStatus.EXTRACTED.value)

        updated = await repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.failure_stage is None
        assert updated.failure_message is None


class TestSweepOnce:
    async def test_returns_zero_when_no_retryable_entries(self) -> None:
        signal_repo = InMemorySignalRepository()
        dead_letter_repo = InMemoryDeadLetterRepository()
        worker = _make_worker(signal_repo, dead_letter_repo)

        count = await worker.sweep_once()

        assert count == 0

    async def test_resets_failed_signal_to_pre_failure_status(self) -> None:
        signal_repo = InMemorySignalRepository()
        dead_letter_repo = InMemoryDeadLetterRepository()

        signal = make_signal({
            "url": "https://example.com/failed",
            "processing_status": ProcessingStatus.FAILED,
            "failure_stage": "structuring",
            "failure_message": "LLM timeout",
        })
        await signal_repo.create(signal)

        entry = make_dead_letter_entry({
            "url": "https://example.com/failed",
            "stage": "structuring",
            "error_type": ErrorType.RETRYABLE,
            "retry_count": 0,
        })
        await dead_letter_repo.create(entry)

        worker = _make_worker(signal_repo, dead_letter_repo)
        count = await worker.sweep_once()

        assert count == 1
        updated = await signal_repo.get_by_url("https://example.com/failed")
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED
        assert updated.failure_stage is None
        assert updated.failure_message is None

    async def test_marks_dlq_entry_as_retried(self) -> None:
        signal_repo = InMemorySignalRepository()
        dead_letter_repo = InMemoryDeadLetterRepository()

        signal = make_signal({
            "url": "https://example.com/failed",
            "processing_status": ProcessingStatus.FAILED,
        })
        await signal_repo.create(signal)

        entry = make_dead_letter_entry({
            "url": "https://example.com/failed",
            "stage": "structuring",
            "error_type": ErrorType.RETRYABLE,
            "retry_count": 1,
        })
        entry_id = await dead_letter_repo.create(entry)

        worker = _make_worker(signal_repo, dead_letter_repo)
        await worker.sweep_once()

        updated_entry = dead_letter_repo._entries[entry_id]
        assert updated_entry.retry_count == 2

    async def test_skips_entries_with_unknown_stage(self) -> None:
        signal_repo = InMemorySignalRepository()
        dead_letter_repo = InMemoryDeadLetterRepository()

        entry = make_dead_letter_entry({
            "url": "https://example.com/failed",
            "stage": "unknown_stage",
            "error_type": ErrorType.RETRYABLE,
        })
        await dead_letter_repo.create(entry)

        worker = _make_worker(signal_repo, dead_letter_repo)
        count = await worker.sweep_once()

        assert count == 0

    async def test_skips_entries_when_signal_not_found(self) -> None:
        signal_repo = InMemorySignalRepository()
        dead_letter_repo = InMemoryDeadLetterRepository()

        entry = make_dead_letter_entry({
            "url": "https://example.com/missing",
            "stage": "structuring",
            "error_type": ErrorType.RETRYABLE,
        })
        await dead_letter_repo.create(entry)

        worker = _make_worker(signal_repo, dead_letter_repo)
        count = await worker.sweep_once()

        assert count == 0

    async def test_skips_non_retryable_entries(self) -> None:
        signal_repo = InMemorySignalRepository()
        dead_letter_repo = InMemoryDeadLetterRepository()

        signal = make_signal({
            "url": "https://example.com/auth-fail",
            "processing_status": ProcessingStatus.FAILED,
        })
        await signal_repo.create(signal)

        entry = make_dead_letter_entry({
            "url": "https://example.com/auth-fail",
            "stage": "structuring",
            "error_type": ErrorType.NON_RETRYABLE,
        })
        await dead_letter_repo.create(entry)

        worker = _make_worker(signal_repo, dead_letter_repo)
        count = await worker.sweep_once()

        assert count == 0

        updated = await signal_repo.get_by_url("https://example.com/auth-fail")
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.FAILED

    async def test_handles_multiple_entries(self) -> None:
        signal_repo = InMemorySignalRepository()
        dead_letter_repo = InMemoryDeadLetterRepository()

        for i in range(3):
            url = f"https://example.com/failed-{i}"
            signal = make_signal({
                "url": url,
                "content_fingerprint": f"fp-{i}",
                "processing_status": ProcessingStatus.FAILED,
            })
            await signal_repo.create(signal)

            entry = make_dead_letter_entry({
                "url": url,
                "stage": "structuring",
                "error_type": ErrorType.RETRYABLE,
            })
            await dead_letter_repo.create(entry)

        worker = _make_worker(signal_repo, dead_letter_repo)
        count = await worker.sweep_once()

        assert count == 3


class TestSweepTimerInRunLoop:
    async def test_run_loop_triggers_sweep_after_interval(self) -> None:
        signal_repo = InMemorySignalRepository()
        dead_letter_repo = InMemoryDeadLetterRepository()

        signal = make_signal({
            "url": "https://example.com/retry-me",
            "processing_status": ProcessingStatus.FAILED,
        })
        await signal_repo.create(signal)

        entry = make_dead_letter_entry({
            "url": "https://example.com/retry-me",
            "stage": "structuring",
            "error_type": ErrorType.RETRYABLE,
        })
        entry_id = await dead_letter_repo.create(entry)

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=FakeDispatcher(),
            poll_interval=0.01,
            dead_letter_repo=dead_letter_repo,
            dlq_sweep_interval=0.01,
        )
        worker._last_sweep_time = 0.0

        task = asyncio.create_task(worker.run())

        for _ in range(50):
            await asyncio.sleep(0.01)
            retried_entry = dead_letter_repo._entries[entry_id]
            if retried_entry.retry_count >= 1:
                break

        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=2.0)

        retried_entry = dead_letter_repo._entries[entry_id]
        assert retried_entry.retry_count >= 1
