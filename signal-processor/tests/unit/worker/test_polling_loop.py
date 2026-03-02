from __future__ import annotations

import asyncio

import pytest

from src.models.signal import ProcessingStatus, Signal
from src.worker.polling import PollingWorker
from tests.conftest import (
    InMemorySignalRepository,
    make_signal,
)


class FakeDispatcher:
    def __init__(self, error: Exception | None = None) -> None:
        self.dispatched: list[Signal] = []
        self._error = error

    async def dispatch(self, signal: Signal) -> None:
        self.dispatched.append(signal)
        if self._error is not None:
            raise self._error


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
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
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
        await asyncio.sleep(0.05)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=1.0)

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
        await asyncio.sleep(0.05)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=1.0)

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
        await asyncio.sleep(0.05)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=1.0)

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
