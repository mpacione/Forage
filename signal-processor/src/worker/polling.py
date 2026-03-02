from __future__ import annotations

import asyncio
import logging
from typing import Protocol

from src.models.signal import Signal
from src.repositories.protocols import SignalRepository

logger = logging.getLogger(__name__)


class Dispatcher(Protocol):
    async def dispatch(self, signal: Signal) -> None: ...


class PollingWorker:
    def __init__(
        self,
        signal_repo: SignalRepository,
        dispatcher: Dispatcher,
        poll_interval: float = 2.0,
    ) -> None:
        self._signal_repo = signal_repo
        self._dispatcher = dispatcher
        self._poll_interval = poll_interval
        self._shutdown_requested = False

    def request_shutdown(self) -> None:
        self._shutdown_requested = True

    async def poll_once(self) -> bool:
        signal = await self._signal_repo.fetch_next_actionable()

        if signal is None:
            return False

        try:
            await self._dispatcher.dispatch(signal)
        except Exception:
            logger.exception("Dispatch failed for signal %s", signal.id)

        return True

    async def run(self) -> None:
        logger.info("Polling worker started (interval=%.2fs)", self._poll_interval)

        while not self._shutdown_requested:
            processed = await self.poll_once()

            if not processed:
                await asyncio.sleep(self._poll_interval)
            else:
                await asyncio.sleep(0)

        logger.info("Polling worker shut down")
