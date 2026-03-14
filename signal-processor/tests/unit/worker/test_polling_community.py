from __future__ import annotations

import asyncio

import pytest

from src.models.signal import ProcessingStatus
from src.worker.polling import PollingWorker
from tests.conftest import InMemorySignalRepository, make_signal


class FakeDispatcher:
    def __init__(self) -> None:
        self.dispatched: list = []
        self.dispatched_event: asyncio.Event = asyncio.Event()

    async def dispatch(self, signal) -> bool:
        self.dispatched.append(signal)
        self.dispatched_event.set()
        return False


class FakeCommunityDetectionService:
    def __init__(self) -> None:
        self.detect_call_count = 0
        self.detect_results: list[bool] = [True]
        self.detected_event: asyncio.Event = asyncio.Event()

    async def detect_if_needed(self) -> bool:
        self.detect_call_count += 1
        self.detected_event.set()
        if self.detect_results:
            return self.detect_results[
                min(self.detect_call_count - 1, len(self.detect_results) - 1)
            ]
        return False


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def dispatcher() -> FakeDispatcher:
    return FakeDispatcher()


@pytest.fixture
def community_service() -> FakeCommunityDetectionService:
    return FakeCommunityDetectionService()


class TestPollingWorkerCommunityDetection:
    async def test_runs_community_detection_after_interval_elapses(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
        community_service: FakeCommunityDetectionService,
    ) -> None:
        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            poll_interval=0.01,
            community_detection_service=community_service,
            community_detection_interval=0.01,
        )

        task = asyncio.create_task(worker.run())
        await asyncio.wait_for(community_service.detected_event.wait(), timeout=2.0)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=2.0)

        assert community_service.detect_call_count >= 1

    async def test_does_not_run_community_detection_before_interval_elapses(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
        community_service: FakeCommunityDetectionService,
    ) -> None:
        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            poll_interval=0.01,
            community_detection_service=community_service,
            community_detection_interval=9999.0,
        )

        task = asyncio.create_task(worker.run())
        await asyncio.sleep(0.02)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=2.0)

        assert community_service.detect_call_count == 0

    async def test_community_detection_does_not_block_signal_processing(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
        community_service: FakeCommunityDetectionService,
    ) -> None:
        await signal_repo.create(make_signal({
            "processing_status": ProcessingStatus.EXTRACTED,
            "url": "https://example.com/test-signal",
        }))

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            poll_interval=0.01,
            community_detection_service=community_service,
            community_detection_interval=0.01,
        )

        task = asyncio.create_task(worker.run())
        await asyncio.wait_for(dispatcher.dispatched_event.wait(), timeout=2.0)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=2.0)

        assert len(dispatcher.dispatched) >= 1

    async def test_worker_works_without_community_detection_service(
        self,
        signal_repo: InMemorySignalRepository,
        dispatcher: FakeDispatcher,
    ) -> None:
        await signal_repo.create(make_signal({
            "processing_status": ProcessingStatus.EXTRACTED,
            "url": "https://example.com/no-community",
        }))

        worker = PollingWorker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            poll_interval=0.01,
        )

        task = asyncio.create_task(worker.run())
        await asyncio.wait_for(dispatcher.dispatched_event.wait(), timeout=2.0)
        worker.request_shutdown()
        await asyncio.wait_for(task, timeout=2.0)

        assert len(dispatcher.dispatched) >= 1
