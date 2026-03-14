from __future__ import annotations

import time
from collections.abc import Callable, Coroutine
from typing import Any

import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars

from src.llm.exceptions import LLMAuthError, LLMBadRequestError
from src.models.dead_letter import DeadLetterEntry, ErrorType
from src.models.signal import IN_PROGRESS_TO_ACTIONABLE, ProcessingStatus, Signal
from src.repositories.protocols import DeadLetterRepository, SignalRepository

logger = structlog.get_logger()

StageFunction = Callable[[Signal], Coroutine[Any, Any, None]]

STATUS_TO_IN_PROGRESS: dict[ProcessingStatus, ProcessingStatus] = {
    ProcessingStatus.PENDING: ProcessingStatus.EXTRACTING,
    ProcessingStatus.EXTRACTED: ProcessingStatus.STRUCTURING,
    ProcessingStatus.STRUCTURED: ProcessingStatus.ENTITY_EXTRACTING,
    ProcessingStatus.ENTITIES_RESOLVED: ProcessingStatus.GRAPH_LINKING,
    ProcessingStatus.GRAPH_LINKED: ProcessingStatus.IMPLICATIONS_ENRICHING,
    ProcessingStatus.IMPLICATIONS_ENRICHED: ProcessingStatus.IMAGE_GENERATING,
}

STATUS_TO_STAGE_NAME: dict[ProcessingStatus, str] = {
    ProcessingStatus.PENDING: "content_fetching",
    ProcessingStatus.EXTRACTED: "structuring",
    ProcessingStatus.STRUCTURED: "entity_extraction",
    ProcessingStatus.ENTITIES_RESOLVED: "graph_linking",
    ProcessingStatus.GRAPH_LINKED: "implications_enrichment",
    ProcessingStatus.IMPLICATIONS_ENRICHED: "image_generation",
}


def _classify_error(exc: Exception) -> ErrorType:
    if isinstance(exc, (LLMAuthError, LLMBadRequestError)):
        return ErrorType.NON_RETRYABLE
    return ErrorType.RETRYABLE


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

    async def dispatch(self, signal: Signal) -> bool:
        status = signal.processing_status

        original_status = IN_PROGRESS_TO_ACTIONABLE.get(status)
        if original_status is None or original_status not in self._stage_functions:
            return False

        stage_fn = self._stage_functions[original_status]
        stage_name = STATUS_TO_STAGE_NAME[original_status]

        bind_contextvars(signal_id=signal.id)
        try:
            start = time.monotonic()
            try:
                await stage_fn(signal)
            except Exception as exc:
                logger.exception(
                    "pipeline_stage_failed",
                    stage=status.value,
                    error=str(exc),
                )
                error_type = _classify_error(exc)
                swapped = await self._signal_repo.compare_and_swap_status(
                    signal.id, status.value, ProcessingStatus.FAILED.value
                )
                if swapped:
                    await self._signal_repo.set_failure_info(
                        signal.id,
                        failure_stage=status.value,
                        failure_message=str(exc),
                    )
                    already_tracked = await self._dead_letter_repo.has_entry_for_url(
                        signal.url, status.value
                    )
                    if not already_tracked:
                        await self._dead_letter_repo.create(
                            DeadLetterEntry(
                                url=signal.url,
                                stage=status.value,
                                error_type=error_type,
                                error_message=str(exc),
                            )
                        )
                return isinstance(exc, LLMAuthError)

            duration_ms = (time.monotonic() - start) * 1000
            logger.info(
                "stage_completed",
                stage=stage_name,
                duration_ms=round(duration_ms, 1),
            )
            return False
        finally:
            clear_contextvars()
