from __future__ import annotations

import pytest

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
    async def test_routes_extracted_signal_to_structuring_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        structuring_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(structuring_stage.calls) == 1
        assert structuring_stage.calls[0].id == signal_id

    async def test_routes_structured_signal_to_entity_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        entity_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURED})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(entity_stage.calls) == 1

    async def test_routes_entities_resolved_signal_to_graph_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        graph_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.ENTITIES_RESOLVED})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(graph_stage.calls) == 1

    async def test_routes_graph_linked_signal_to_implications_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        implications_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.GRAPH_LINKED})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert len(implications_stage.calls) == 1

    async def test_does_not_call_any_stage_for_non_actionable_status(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
        structuring_stage: FakeStageFunction,
        entity_stage: FakeStageFunction,
        graph_stage: FakeStageFunction,
        implications_stage: FakeStageFunction,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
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


class TestDispatcherStatusTransitions:
    async def test_transitions_to_in_progress_before_calling_stage(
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

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        assert observed_statuses == [ProcessingStatus.STRUCTURING]

    async def test_signal_remains_in_progress_after_successful_stage(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.STRUCTURING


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

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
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

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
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

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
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

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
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

        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        await signal_repo.create(signal)

        await dispatcher.dispatch(signal)


class TestDispatcherStatusToStageMapping:
    async def test_extracted_maps_to_structuring_in_progress_status(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.EXTRACTED})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.STRUCTURING

    async def test_structured_maps_to_entity_extracting_in_progress_status(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURED})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.ENTITY_EXTRACTING

    async def test_entities_resolved_maps_to_graph_linking_in_progress_status(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.ENTITIES_RESOLVED})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.GRAPH_LINKING

    async def test_graph_linked_maps_to_implications_enriching_in_progress_status(
        self,
        dispatcher: PipelineDispatcher,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.GRAPH_LINKED})
        signal_id = await signal_repo.create(signal)

        await dispatcher.dispatch(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.IMPLICATIONS_ENRICHING
