from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from src.models.signal import ProcessingStatus, Signal
from src.worker.polling import PollingWorker
from tests.conftest import (
    InMemorySignalRepository,
    make_signal,
)


class FakeDispatcher:
    def __init__(
        self, error: Exception | None = None, should_halt: bool = False
    ) -> None:
        self.dispatched: list[Signal] = []
        self._error = error
        self._should_halt = should_halt
        self.dispatched_event: asyncio.Event = asyncio.Event()

    async def dispatch(self, signal: Signal) -> bool:
        self.dispatched.append(signal)
        self.dispatched_event.set()
        if self._error is not None:
            raise self._error
        return self._should_halt


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def dispatcher() -> FakeDispatcher:
    return FakeDispatcher()


def _make_worker(
    signal_repo: InMemorySignalRepository,
    dispatcher: FakeDispatcher,
    poll_interval: float = 0.01,
) -> PollingWorker:
    return PollingWorker(
        signal_repo=signal_repo,
        dispatcher=dispatcher,
        poll_interval=poll_interval,
    )


class TestPollingWorkerProcessesSignals:
    async def test_dispatches_actionable_signal(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        worker = _make_worker(signal_repo, dispatcher)
        await worker.poll_once()

        assert len(dispatcher.dispatched) == 1
        assert dispatcher.dispatched[0].id == signal.id

    async def test_processes_multiple_signals_in_sequence(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        s1 = make_signal({
            "processing_status": ProcessingStatus.EXTRACTED,
            "url": "https://example.com/a",
            "content_fingerprint": "fp-a",
        })
        s2 = make_signal({
            "processing_status": ProcessingStatus.STRUCTURED,
            "url": "https://example.com/b",
            "content_fingerprint": "fp-b",
        })
        await signal_repo.create(s1)
        await signal_repo.create(s2)

        worker = _make_worker(signal_repo, dispatcher)
        await worker.poll_once()
        await worker.poll_once()

        assert len(dispatcher.dispatched) == 2

    async def test_does_nothing_when_no_actionable_signals(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        worker = _make_worker(signal_repo, dispatcher)
        await worker.poll_once()

        assert len(dispatcher.dispatched) == 0

    async def test_skips_signals_in_terminal_status(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.COMPLETED,
        })
        await signal_repo.create(signal)

        worker = _make_worker(signal_repo, dispatcher)
        await worker.poll_once()

        assert len(dispatcher.dispatched) == 0

    async def test_skips_signals_in_progress(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
        })
        await signal_repo.create(signal)

        worker = _make_worker(signal_repo, dispatcher)
        await worker.poll_once()

        assert len(dispatcher.dispatched) == 0


class TestPollingWorkerRunLoop:
    async def test_run_loop_stops_when_shutdown_requested(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        worker = _make_worker(signal_repo, dispatcher, poll_interval=0.01)

        task = asyncio.create_task(worker.run())
        await asyncio.sleep(0.02)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=2.0)

        assert task.done()

    async def test_run_loop_processes_signal_then_continues(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        worker = _make_worker(signal_repo, dispatcher, poll_interval=0.01)

        task = asyncio.create_task(worker.run())
        await asyncio.wait_for(dispatcher.dispatched_event.wait(), timeout=2.0)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=2.0)

        assert len(dispatcher.dispatched) >= 1


class TestPollingWorkerErrorResilience:
    async def test_continues_polling_after_dispatch_error(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        failing_dispatcher = FakeDispatcher(error=RuntimeError("stage failed"))

        s1 = make_signal({
            "processing_status": ProcessingStatus.EXTRACTED,
            "url": "https://example.com/fail",
            "content_fingerprint": "fp-fail",
        })
        await signal_repo.create(s1)

        worker = _make_worker(signal_repo, failing_dispatcher, poll_interval=0.01)

        task = asyncio.create_task(worker.run())
        await asyncio.wait_for(failing_dispatcher.dispatched_event.wait(), timeout=2.0)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=2.0)

        assert task.done()

    async def test_poll_once_does_not_raise_on_dispatch_error(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        failing_dispatcher = FakeDispatcher(error=RuntimeError("stage failed"))
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        worker = _make_worker(signal_repo, failing_dispatcher)
        await worker.poll_once()

        assert len(failing_dispatcher.dispatched) == 1


class TestPollBatch:
    async def test_returns_zero_when_no_actionable_signals(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            max_concurrent=3,
        )
        result = await worker.poll_batch()

        assert result == 0
        assert len(dispatcher.dispatched) == 0

    async def test_dispatches_multiple_signals(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        for i in range(3):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.PENDING,
                "url": f"https://example.com/batch-{i}",
            }))

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            max_concurrent=5,
        )
        result = await worker.poll_batch()

        assert result == 3
        assert len(dispatcher.dispatched) == 3

    async def test_respects_max_concurrent_limit(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        for i in range(5):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.PENDING,
                "url": f"https://example.com/batch-{i}",
            }))

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            max_concurrent=2,
        )
        result = await worker.poll_batch()

        assert result == 2
        assert len(dispatcher.dispatched) == 2

    async def test_one_dispatch_failure_does_not_block_others(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        call_count = 0

        class SelectiveFailDispatcher:
            def __init__(self) -> None:
                self.dispatched: list[Signal] = []

            async def dispatch(self, signal: Signal) -> bool:
                nonlocal call_count
                call_count += 1
                self.dispatched.append(signal)
                if call_count == 1:
                    raise RuntimeError("first one fails")
                return False

        for i in range(3):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.PENDING,
                "url": f"https://example.com/batch-{i}",
            }))

        d = SelectiveFailDispatcher()
        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=d,
            max_concurrent=5,
        )
        result = await worker.poll_batch()

        assert result == 3
        assert len(d.dispatched) == 3

    async def test_run_loop_uses_poll_batch_when_concurrent(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        await signal_repo.create(make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "url": "https://example.com/concurrent-1",
        }))

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            poll_interval=0.01,
            max_concurrent=3,
        )

        task = asyncio.create_task(worker.run())
        await asyncio.wait_for(dispatcher.dispatched_event.wait(), timeout=2.0)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=2.0)

        assert len(dispatcher.dispatched) >= 1


class TestAtomicClaim:
    async def test_poll_once_claims_signal_with_worker_id(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            worker_id="test-worker-1",
        )
        await worker.poll_once()

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.claimed_by == "test-worker-1"

    async def test_poll_once_transitions_signal_to_in_progress(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            worker_id="test-worker-1",
        )
        await worker.poll_once()

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.STRUCTURING

    async def test_poll_once_returns_false_when_no_claimable_signals(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            worker_id="test-worker-1",
        )
        result = await worker.poll_once()

        assert result is False

    async def test_claimed_signal_not_returned_by_subsequent_claim(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            worker_id="test-worker-1",
        )
        await worker.poll_once()

        result = await worker.poll_once()
        assert result is False
        assert len(dispatcher.dispatched) == 1

    async def test_poll_batch_claims_multiple_signals_atomically(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        for i in range(3):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.PENDING,
                "url": f"https://example.com/atomic-{i}",
            }))

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            worker_id="test-worker-1",
            max_concurrent=5,
        )
        result = await worker.poll_batch()

        assert result == 3
        for signal in dispatcher.dispatched:
            updated = await signal_repo.get_by_id(signal.id)
            assert updated is not None
            assert updated.claimed_by == "test-worker-1"
            assert updated.processing_status == ProcessingStatus.EXTRACTING

    async def test_poll_batch_respects_limit(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        for i in range(5):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.PENDING,
                "url": f"https://example.com/limit-{i}",
            }))

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            worker_id="test-worker-1",
            max_concurrent=2,
        )
        result = await worker.poll_batch()

        assert result == 2

    @pytest.mark.parametrize(
        ("actionable_status", "expected_in_progress"),
        [
            (ProcessingStatus.PENDING, ProcessingStatus.EXTRACTING),
            (ProcessingStatus.EXTRACTED, ProcessingStatus.STRUCTURING),
            (ProcessingStatus.STRUCTURED, ProcessingStatus.ENTITY_EXTRACTING),
            (ProcessingStatus.ENTITIES_RESOLVED, ProcessingStatus.GRAPH_LINKING),
            (ProcessingStatus.GRAPH_LINKED, ProcessingStatus.IMPLICATIONS_ENRICHING),
            (ProcessingStatus.IMPLICATIONS_ENRICHED, ProcessingStatus.IMAGE_GENERATING),
        ],
    )
    async def test_claim_transitions_each_actionable_status_correctly(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
        actionable_status: ProcessingStatus,
        expected_in_progress: ProcessingStatus,
    ) -> None:
        signal = make_signal({
            "processing_status": actionable_status,
            "url": f"https://example.com/{actionable_status.value}",
        })
        signal_id = await signal_repo.create(signal)

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            worker_id="test-worker-1",
        )
        await worker.poll_once()

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == expected_in_progress


class TestStuckSignalRecovery:
    async def test_recovers_signal_stuck_past_ttl(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "claimed_by": "old-worker",
            "claimed_at": datetime.now(UTC) - timedelta(minutes=31),
        })
        signal_id = await signal_repo.create(signal)

        count = await signal_repo.recover_stuck_signals(ttl_minutes=30)

        assert count == 1
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.STRUCTURED

    async def test_does_not_recover_signal_within_ttl(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.ENTITY_EXTRACTING,
            "claimed_by": "active-worker",
            "claimed_at": datetime.now(UTC) - timedelta(minutes=5),
        })
        signal_id = await signal_repo.create(signal)

        count = await signal_repo.recover_stuck_signals(ttl_minutes=30)

        assert count == 0
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.ENTITY_EXTRACTING

    async def test_clears_claimed_by_on_recovery(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
            "claimed_by": "dead-worker",
            "claimed_at": datetime.now(UTC) - timedelta(minutes=45),
        })
        signal_id = await signal_repo.create(signal)

        await signal_repo.recover_stuck_signals(ttl_minutes=30)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.claimed_by is None
        assert updated.claimed_at is None

    async def test_recovery_returns_count(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        for i in range(3):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.STRUCTURING,
                "claimed_by": f"dead-worker-{i}",
                "claimed_at": datetime.now(UTC) - timedelta(minutes=45),
                "url": f"https://example.com/stuck-{i}",
            }))

        count = await signal_repo.recover_stuck_signals(ttl_minutes=30)

        assert count == 3

    async def test_stuck_sweep_runs_periodically_in_run_loop(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
            "claimed_by": "dead-worker",
            "claimed_at": datetime.now(UTC) - timedelta(minutes=45),
        })
        signal_id = await signal_repo.create(signal)

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            poll_interval=0.01,
            stuck_signal_ttl_minutes=30,
            stuck_sweep_interval=0.01,
        )

        task = asyncio.create_task(worker.run())
        await asyncio.wait_for(dispatcher.dispatched_event.wait(), timeout=2.0)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=2.0)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.claimed_by != "dead-worker"
        assert len(dispatcher.dispatched) >= 1


class TestPollingWorkerHaltsOnAuthError:
    async def test_poll_once_requests_shutdown_when_dispatch_returns_true(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        halt_dispatcher = FakeDispatcher(should_halt=True)
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        worker = _make_worker(signal_repo, halt_dispatcher)
        await worker.poll_once()

        assert worker._shutdown_requested is True

    async def test_poll_once_does_not_halt_when_dispatch_returns_false(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        worker = _make_worker(signal_repo, dispatcher)
        await worker.poll_once()

        assert worker._shutdown_requested is False

    async def test_poll_batch_requests_shutdown_when_dispatch_returns_true(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        halt_dispatcher = FakeDispatcher(should_halt=True)
        signal = make_signal({"processing_status": ProcessingStatus.PENDING})
        await signal_repo.create(signal)

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=halt_dispatcher,
            max_concurrent=3,
        )
        await worker.poll_batch()

        assert worker._shutdown_requested is True

    async def test_poll_batch_does_not_halt_when_dispatch_returns_false(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.PENDING})
        await signal_repo.create(signal)

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            max_concurrent=3,
        )
        await worker.poll_batch()

        assert worker._shutdown_requested is False
