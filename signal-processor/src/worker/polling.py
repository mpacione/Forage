from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING, Protocol

import structlog

from src.models.signal import IN_PROGRESS_TO_ACTIONABLE, ProcessingStatus, Signal
from src.repositories.protocols import SignalRepository

if TYPE_CHECKING:
    from src.repositories.protocols import DeadLetterRepository

logger = structlog.get_logger()


class Dispatcher(Protocol):
    async def dispatch(self, signal: Signal) -> None: ...


class PollingWorker:
    def __init__(
        self,
        signal_repo: SignalRepository,
        dispatcher: Dispatcher,
        poll_interval: float = 2.0,
        dead_letter_repo: DeadLetterRepository | None = None,
        dlq_sweep_interval: float = 300.0,
        max_concurrent: int = 1,
    ) -> None:
        self._signal_repo = signal_repo
        self._dispatcher = dispatcher
        self._poll_interval = poll_interval
        self._dead_letter_repo = dead_letter_repo
        self._dlq_sweep_interval = dlq_sweep_interval
        self._max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._shutdown_requested = False
        self._last_sweep_time = time.monotonic()

    def request_shutdown(self) -> None:
        self._shutdown_requested = True

    async def poll_once(self) -> bool:
        signal = await self._signal_repo.fetch_next_actionable()

        if signal is None:
            return False

        try:
            await self._dispatcher.dispatch(signal)
        except Exception:
            logger.exception("dispatch_failed", signal_id=signal.id)

        return True

    async def poll_batch(self) -> int:
        signals = await self._signal_repo.fetch_next_actionable_batch(
            self._max_concurrent
        )
        if not signals:
            return 0

        async def _dispatch_one(signal: Signal) -> None:
            async with self._semaphore:
                try:
                    await self._dispatcher.dispatch(signal)
                except Exception:
                    logger.exception("dispatch_failed", signal_id=signal.id)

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
