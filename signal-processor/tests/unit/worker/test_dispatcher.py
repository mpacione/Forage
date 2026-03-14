from __future__ import annotations

import asyncio

import pytest
import structlog.contextvars
import structlog.testing

from src.llm.exceptions import LLMAuthError, LLMBadRequestError
from src.models.dead_letter import ErrorType
from src.models.signal import ProcessingStatus, Signal
from src.worker.dispatcher import PipelineDispatcher
from tests.conftest import (
    InMemoryDeadLetterRepository,
    InMemorySignalRepository,
    make_signal,
)


class FakeStageFunction:
    def __init__(self, error: Exception | None = None) -> None:
        self.calls: list[Signal] = []
        self._error = error

    async def __call__(self, signal: Signal) -> None:
        self.calls.append(signal)
        if self._error is not None:
            raise self._error


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def dead_letter_repo() -> InMemoryDeadLetterRepository:
    return InMemoryDeadLetterRepository()


@pytest.fixture
def structuring_stage() -> FakeStageFunction:
    return FakeStageFunction()


@pytest.fixture
def entity_stage() -> FakeStageFunction:
    return FakeStageFunction()


@pytest.fixture
def graph_stage() -> FakeStageFunction:
    return FakeStageFunction()


@pytest.fixture
def implications_stage() -> FakeStageFunction:
    return FakeStageFunction()


@pytest.fixture
def dispatcher(
    signal_repo: InMemorySignalRepository,
    dead_letter_repo: InMemoryDeadLetterRepository,
    structuring_stage: FakeStageFunction,
    entity_stage: FakeStageFunction,
    graph_stage: FakeStageFunction,
    implications_stage: FakeStageFunction,
) -> PipelineDispatcher:
    return PipelineDispatcher(
        signal_repo=signal_repo,
        dead_letter_repo=dead_letter_repo,
        stage_functions={
            ProcessingStatus.EXTRACTED: structuring_stage,
            ProcessingStatus.STRUCTURED: entity_stage,
            ProcessingStatus.ENTITIES_RESOLVED: graph_stage,
            ProcessingStatus.GRAPH_LINKED: implications_stage,
        },
    )


class TestDispatcherRouting:
    async def test_routes_structuring_signal_to_structuring_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        structuring_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(structuring_stage.calls) == 1
        assert structuring_stage.calls[0].id == signal_id

    async def test_routes_entity_extracting_signal_to_entity_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        entity_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.ENTITY_EXTRACTING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(entity_stage.calls) == 1

    async def test_routes_graph_linking_signal_to_graph_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        graph_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.GRAPH_LINKING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(graph_stage.calls) == 1

    async def test_routes_implications_enriching_signal_to_implications_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        implications_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.IMPLICATIONS_ENRICHING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(implications_stage.calls) == 1

    async def test_does_not_call_any_stage_for_actionable_status(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        structuring_stage: FakeStageFunction,
        entity_stage: FakeStageFunction,
        graph_stage: FakeStageFunction,
        implications_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(structuring_stage.calls) == 0
        assert len(entity_stage.calls) == 0
        assert len(graph_stage.calls) == 0
        assert len(implications_stage.calls) == 0

    async def test_does_not_call_any_stage_for_terminal_status(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        structuring_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.FAILED})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(structuring_stage.calls) == 0

    @pytest.mark.parametrize(
        ("in_progress_status", "actionable_key"),
        [
            (ProcessingStatus.EXTRACTING, ProcessingStatus.PENDING),
            (ProcessingStatus.STRUCTURING, ProcessingStatus.EXTRACTED),
            (ProcessingStatus.ENTITY_EXTRACTING, ProcessingStatus.STRUCTURED),
            (ProcessingStatus.GRAPH_LINKING, ProcessingStatus.ENTITIES_RESOLVED),
            (ProcessingStatus.IMPLICATIONS_ENRICHING, ProcessingStatus.GRAPH_LINKED),
            (ProcessingStatus.IMAGE_GENERATING, ProcessingStatus.IMPLICATIONS_ENRICHED),
        ],
    )
    async def test_all_in_progress_statuses_route_to_correct_stage(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
        in_progress_status: ProcessingStatus,
        actionable_key: ProcessingStatus,
    ) -> None:
        stage = FakeStageFunction()
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={actionable_key: stage},
        )

        signal = make_signal({"processing_status": in_progress_status})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(stage.calls) == 1


class TestDispatcherStatusTransitions:
    async def test_signal_remains_in_progress_during_stage_execution(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        observed_statuses: list[ProcessingStatus] = []

        async def capturing_stage(signal: Signal) -> None:
            current = await signal_repo.get_by_id(signal.id)
            if current is not None:
                observed_statuses.append(current.processing_status)

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: capturing_stage,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert observed_statuses == [ProcessingStatus.STRUCTURING]


class TestDispatcherErrorHandling:
    async def test_marks_signal_as_failed_on_stage_error(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=RuntimeError("LLM timeout"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.FAILED

    async def test_records_failure_stage_and_message(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=ValueError("Invalid JSON response"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.failure_stage == "structuring"
        assert updated.failure_message == "Invalid JSON response"

    async def test_creates_dead_letter_entry_on_stage_error(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=RuntimeError("Connection refused"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1
        assert entries[0].url == signal.url
        assert entries[0].stage == "structuring"
        assert entries[0].error_message == "Connection refused"

    async def test_dead_letter_entry_has_retryable_error_type(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=TimeoutError("Request timed out"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1
        assert entries[0].error_type == ErrorType.RETRYABLE

    async def test_does_not_propagate_stage_exception(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=RuntimeError("Boom"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)


class TestDispatcherCAS:
    async def test_uses_cas_to_mark_failed(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=RuntimeError("Boom"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.FAILED

    async def test_skips_dead_letter_when_cas_fails(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        async def stage_that_changes_status(signal: Signal) -> None:
            await signal_repo.update_status(
                signal.id, ProcessingStatus.STRUCTURED.value
            )
            raise RuntimeError("Fail after status change")

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.EXTRACTED: stage_that_changes_status,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.STRUCTURED

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 0


class TestDispatcherContextPropagation:
    async def test_binds_signal_id_to_context_during_stage_execution(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        captured_context: dict[str, object] = {}

        async def context_capturing_stage(signal: Signal) -> None:
            captured_context.update(structlog.contextvars.get_contextvars())

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: context_capturing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert captured_context.get("signal_id") == signal.id

    async def test_clears_contextvars_after_successful_dispatch(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        async def noop_stage(signal: Signal) -> None:
            pass

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: noop_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert "signal_id" not in structlog.contextvars.get_contextvars()

    async def test_clears_contextvars_after_failed_dispatch(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=RuntimeError("Boom"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert "signal_id" not in structlog.contextvars.get_contextvars()


class TestDispatcherStageTiming:
    async def test_emits_stage_completed_with_stage_name_and_duration(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        stage = FakeStageFunction()
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await dispatcher.dispatch(signal)

        stage_events = [
            log for log in captured if log.get("event") == "stage_completed"
        ]
        assert len(stage_events) == 1
        assert stage_events[0]["stage"] == "structuring"
        assert isinstance(stage_events[0]["duration_ms"], float)
        assert stage_events[0]["duration_ms"] >= 0

    async def test_duration_reflects_actual_execution_time(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        async def slow_stage(signal: Signal) -> None:
            await asyncio.sleep(0.05)

        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: slow_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await dispatcher.dispatch(signal)

        stage_events = [
            log for log in captured if log.get("event") == "stage_completed"
        ]
        assert stage_events[0]["duration_ms"] >= 40

    @pytest.mark.parametrize(
        ("in_progress_status", "actionable_key", "expected_stage_name"),
        [
            (ProcessingStatus.EXTRACTING, ProcessingStatus.PENDING, "content_fetching"),
            (ProcessingStatus.STRUCTURING, ProcessingStatus.EXTRACTED, "structuring"),
            (ProcessingStatus.ENTITY_EXTRACTING, ProcessingStatus.STRUCTURED, "entity_extraction"),
            (ProcessingStatus.GRAPH_LINKING, ProcessingStatus.ENTITIES_RESOLVED, "graph_linking"),
            (ProcessingStatus.IMPLICATIONS_ENRICHING, ProcessingStatus.GRAPH_LINKED, "implications_enrichment"),
            (ProcessingStatus.IMAGE_GENERATING, ProcessingStatus.IMPLICATIONS_ENRICHED, "image_generation"),
        ],
    )
    async def test_uses_correct_stage_name_for_each_status(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
        in_progress_status: ProcessingStatus,
        actionable_key: ProcessingStatus,
        expected_stage_name: str,
    ) -> None:
        stage = FakeStageFunction()
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={actionable_key: stage},
        )

        signal = make_signal({"processing_status": in_progress_status})
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await dispatcher.dispatch(signal)

        stage_events = [
            log for log in captured if log.get("event") == "stage_completed"
        ]
        assert len(stage_events) == 1
        assert stage_events[0]["stage"] == expected_stage_name

    async def test_does_not_emit_stage_completed_on_failure(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=RuntimeError("Boom"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        with structlog.testing.capture_logs() as captured:
            await dispatcher.dispatch(signal)

        stage_events = [
            log for log in captured if log.get("event") == "stage_completed"
        ]
        assert len(stage_events) == 0


class TestDispatcherErrorClassification:
    async def test_auth_error_creates_non_retryable_dead_letter(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        auth_error = LLMAuthError(
            "invalid key", provider="anthropic", model="claude-haiku-4-5-20251001"
        )
        failing_stage = FakeStageFunction(error=auth_error)
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1
        assert entries[0].error_type == ErrorType.NON_RETRYABLE

    async def test_bad_request_error_creates_non_retryable_dead_letter(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        bad_request = LLMBadRequestError(
            "malformed input", provider="openai", model="gpt-4"
        )
        failing_stage = FakeStageFunction(error=bad_request)
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1
        assert entries[0].error_type == ErrorType.NON_RETRYABLE

    async def test_runtime_error_creates_retryable_dead_letter(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=RuntimeError("transient"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1
        assert entries[0].error_type == ErrorType.RETRYABLE

    async def test_auth_error_returns_true_for_halt(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        auth_error = LLMAuthError(
            "credits exhausted", provider="anthropic", model="claude-haiku-4-5-20251001"
        )
        failing_stage = FakeStageFunction(error=auth_error)
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        result = await dispatcher.dispatch(signal)

        assert result is True

    async def test_bad_request_error_returns_false_no_halt(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        bad_request = LLMBadRequestError(
            "bad input", provider="openai", model="gpt-4"
        )
        failing_stage = FakeStageFunction(error=bad_request)
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        result = await dispatcher.dispatch(signal)

        assert result is False

    async def test_runtime_error_returns_false_no_halt(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=RuntimeError("transient"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        result = await dispatcher.dispatch(signal)

        assert result is False

    async def test_successful_dispatch_returns_false(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        stage = FakeStageFunction()
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        result = await dispatcher.dispatch(signal)

        assert result is False


class TestDispatcherDeduplication:
    async def test_does_not_create_duplicate_dead_letter_on_repeated_failure(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        failing_stage = FakeStageFunction(error=RuntimeError("Connection refused"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={ProcessingStatus.EXTRACTED: failing_stage},
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1

        await dead_letter_repo.mark_retried(entries[0].id)
        await signal_repo.update_status(signal.id, ProcessingStatus.STRUCTURING.value)

        await dispatcher.dispatch(signal)

        all_entries = list(dead_letter_repo._entries.values())
        assert len(all_entries) == 1

    async def test_creates_dead_letter_for_different_stage_after_retry(
        self,
        signal_repo: InMemorySignalRepository,
        dead_letter_repo: InMemoryDeadLetterRepository,
    ) -> None:
        content_stage = FakeStageFunction(error=RuntimeError("Fetch failed"))
        structuring_stage = FakeStageFunction(error=RuntimeError("LLM error"))
        dispatcher = PipelineDispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            stage_functions={
                ProcessingStatus.PENDING: content_stage,
                ProcessingStatus.EXTRACTED: structuring_stage,
            },
        )

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTING})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        entries = list(dead_letter_repo._entries.values())
        assert len(entries) == 1
        assert entries[0].stage == "extracting"

        await signal_repo.update_status(signal.id, ProcessingStatus.STRUCTURING.value)
        signal.processing_status = ProcessingStatus.STRUCTURING

        await dispatcher.dispatch(signal)

        all_entries = list(dead_letter_repo._entries.values())
        assert len(all_entries) == 2
        stages = {e.stage for e in all_entries}
        assert stages == {"extracting", "structuring"}
