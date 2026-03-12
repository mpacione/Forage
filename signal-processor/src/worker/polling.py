from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING, Protocol
from uuid import uuid4

import structlog

from src.models.signal import IN_PROGRESS_TO_ACTIONABLE, ProcessingStatus, Signal
from src.repositories.protocols import SignalRepository

if TYPE_CHECKING:
    from src.repositories.protocols import DeadLetterRepository

logger = structlog.get_logger()


class Dispatcher(Protocol):
    async def dispatch(self, signal: Signal) -> bool: ...


class CommunityDetector(Protocol):
    async def detect_if_needed(self) -> bool: ...


class PollingWorker:
    def __init__(
        self,
        signal_repo: SignalRepository,
        dispatcher: Dispatcher,
        poll_interval: float = 2.0,
        dead_letter_repo: DeadLetterRepository | None = None,
        dlq_sweep_interval: float = 300.0,
        max_concurrent: int = 1,
        worker_id: str | None = None,
        stuck_signal_ttl_minutes: int = 30,
        stuck_sweep_interval: float = 120.0,
        community_detection_service: CommunityDetector | None = None,
        community_detection_interval: float = 600.0,
    ) -> None:
        self._signal_repo = signal_repo
        self._dispatcher = dispatcher
        self._poll_interval = poll_interval
        self._dead_letter_repo = dead_letter_repo
        self._dlq_sweep_interval = dlq_sweep_interval
        self._max_concurrent = max_concurrent
        self._worker_id = worker_id or f"worker-{uuid4().hex[:8]}"
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._shutdown_requested = False
        self._last_sweep_time = time.monotonic()
        self._stuck_signal_ttl_minutes = stuck_signal_ttl_minutes
        self._stuck_sweep_interval = stuck_sweep_interval
        self._last_stuck_sweep_time = time.monotonic()
        self._community_detection_service = community_detection_service
        self._community_detection_interval = community_detection_interval
        self._last_community_detection_time = time.monotonic()

    def request_shutdown(self) -> None:
        self._shutdown_requested = True

    async def poll_once(self) -> bool:
        signal = await self._signal_repo.claim_next_actionable(self._worker_id)

        if signal is None:
            return False

        try:
            should_halt = await self._dispatcher.dispatch(signal)
        except Exception:
            logger.exception("dispatch_failed", signal_id=signal.id)
            should_halt = False

        if should_halt:
            logger.critical("auth_error_detected_halting", signal_id=signal.id)
            self.request_shutdown()

        return True

    async def poll_batch(self) -> int:
        signals = await self._signal_repo.claim_next_actionable_batch(
            self._worker_id, self._max_concurrent
        )
        if not signals:
            return 0

        async def _dispatch_one(signal: Signal) -> None:
            async with self._semaphore:
                try:
                    should_halt = await self._dispatcher.dispatch(signal)
                except Exception:
                    logger.exception("dispatch_failed", signal_id=signal.id)
                    should_halt = False

                if should_halt:
                    logger.critical(
                        "auth_error_detected_halting", signal_id=signal.id
                    )
                    self.request_shutdown()

        await asyncio.gather(*[_dispatch_one(s) for s in signals])
        return len(signals)

    async def sweep_once(self) -> int:
        if self._dead_letter_repo is None:
            return 0

        entries = await self._dead_letter_repo.list_retryable()

        if not entries:
            return 0

        swept = 0
        for entry in entries:
            try:
                stage = ProcessingStatus(entry.stage)
            except ValueError:
                logger.warning(
                    "dlq_sweep_unknown_stage",
                    stage=entry.stage,
                    entry_url=entry.url,
                )
                continue

            target_status = IN_PROGRESS_TO_ACTIONABLE.get(stage)
            if target_status is None:
                logger.warning(
                    "dlq_sweep_no_actionable_mapping",
                    stage=stage.value,
                    entry_url=entry.url,
                )
                continue

            signal = await self._signal_repo.get_by_url(entry.url)
            if signal is None:
                logger.warning(
                    "dlq_sweep_signal_not_found",
                    entry_url=entry.url,
                )
                continue

            await self._signal_repo.reset_for_retry(
                signal.id, target_status.value
            )
            await self._dead_letter_repo.mark_retried(entry.id)

            logger.info(
                "dlq_sweep_reset_signal",
                signal_id=signal.id,
                from_stage=entry.stage,
                to_status=target_status.value,
            )
            swept += 1

        return swept

    async def run(self) -> None:
        logger.info(
            "polling_worker_started",
            poll_interval=self._poll_interval,
            dlq_sweep_interval=self._dlq_sweep_interval,
            max_concurrent=self._max_concurrent,
        )

        while not self._shutdown_requested:
            now = time.monotonic()
            if (
                self._dead_letter_repo is not None
                and now - self._last_sweep_time >= self._dlq_sweep_interval
            ):
                swept = await self.sweep_once()
                if swept > 0:
                    logger.info("dlq_sweep_completed", swept_count=swept)
                self._last_sweep_time = now

            if now - self._last_stuck_sweep_time >= self._stuck_sweep_interval:
                recovered = await self._signal_repo.recover_stuck_signals(
                    self._stuck_signal_ttl_minutes
                )
                if recovered > 0:
                    logger.info(
                        "stuck_signal_recovery_completed",
                        recovered_count=recovered,
                    )
                self._last_stuck_sweep_time = now

            if (
                self._community_detection_service is not None
                and now - self._last_community_detection_time
                >= self._community_detection_interval
            ):
                try:
                    detected = await self._community_detection_service.detect_if_needed()
                    if detected:
                        logger.info("community_detection_completed_in_worker")
                except Exception:
                    logger.exception("community_detection_failed_in_worker")
                self._last_community_detection_time = now

            if self._max_concurrent > 1:
                processed_count = await self.poll_batch()
                processed = processed_count > 0
            else:
                processed = await self.poll_once()

            if not processed:
                await asyncio.sleep(self._poll_interval)
            else:
                await asyncio.sleep(0)

        logger.info("polling_worker_shut_down")
