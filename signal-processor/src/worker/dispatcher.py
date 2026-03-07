from __future__ import annotations

import time
from collections.abc import Callable, Coroutine
from typing import Any

import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars

from src.models.dead_letter import DeadLetterEntry, ErrorType
from src.models.signal import ProcessingStatus, Signal
from src.repositories.protocols import DeadLetterRepository, SignalRepository

logger = structlog.get_logger()

StageFunction = Callable[[Signal], Coroutine[Any, Any, None]]

STATUS_TO_IN_PROGRESS: dict[ProcessingStatus, ProcessingStatus] = {
    ProcessingStatus.PENDING: ProcessingStatus.EXTRACTING,
    ProcessingStatus.EXTRACTED: ProcessingStatus.STRUCTURING,
    ProcessingStatus.STRUCTURED: ProcessingStatus.ENTITY_EXTRACTING,
    ProcessingStatus.ENTITIES_RESOLVED: ProcessingStatus.GRAPH_LINKING,
    ProcessingStatus.GRAPH_LINKED: ProcessingStatus.IMPLICATIONS_ENRICHING,
}

STATUS_TO_STAGE_NAME: dict[ProcessingStatus, str] = {
    ProcessingStatus.PENDING: "content_fetching",
    ProcessingStatus.EXTRACTED: "structuring",
    ProcessingStatus.STRUCTURED: "entity_extraction",
    ProcessingStatus.ENTITIES_RESOLVED: "graph_linking",
    ProcessingStatus.GRAPH_LINKED: "implications_enrichment",
}


class PipelineDispatcher:
    def __init__(
        self,
        signal_repo: SignalRepository,
        dead_letter_repo: DeadLetterRepository,
        stage_functions: dict[ProcessingStatus, StageFunction],
    ) -> None:
        self._signal_repo = signal_repo
        self._dead_letter_repo = dead_letter_repo
        self._stage_functions = stage_functions

    async def dispatch(self, signal: Signal) -> None:
        status = signal.processing_status

        if status not in self._stage_functions:
            return

        bind_contextvars(signal_id=signal.id)
        try:
            in_progress_status = STATUS_TO_IN_PROGRESS[status]
            stage_name = STATUS_TO_STAGE_NAME[status]
            stage_fn = self._stage_functions[status]

            await self._signal_repo.update_status(
                signal.id, in_progress_status.value
            )

            start = time.monotonic()
            try:
                await stage_fn(signal)
            except Exception as exc:
                logger.exception(
                    "pipeline_stage_failed",
                    stage=in_progress_status.value,
                    error=str(exc),
                )
                await self._signal_repo.update_status(
                    signal.id, ProcessingStatus.FAILED.value
                )
                await self._signal_repo.set_failure_info(
                    signal.id,
                    failure_stage=in_progress_status.value,
                    failure_message=str(exc),
                )
                await self._dead_letter_repo.create(
                    DeadLetterEntry(
                        url=signal.url,
                        stage=in_progress_status.value,
                        error_type=ErrorType.RETRYABLE,
                        error_message=str(exc),
                    )
                )
                return

            duration_ms = (time.monotonic() - start) * 1000
            logger.info(
                "stage_completed",
                stage=stage_name,
                duration_ms=round(duration_ms, 1),
            )
        finally:
            clear_contextvars()
