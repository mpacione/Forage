from src.models.signal import (
    ACTIONABLE_STATUSES,
    IN_PROGRESS_STATUSES,
    STATUS_TRANSITIONS,
    TERMINAL_STATUSES,
    ProcessingStatus,
    is_valid_transition,
)


class TestProcessingStatusTransitions:
    def test_pending_can_transition_to_extracting(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.PENDING, ProcessingStatus.EXTRACTING
        )

    def test_pending_can_transition_to_deduplicated(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.PENDING, ProcessingStatus.DEDUPLICATED
        )

    def test_pending_can_transition_to_failed(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.PENDING, ProcessingStatus.FAILED
        )

    def test_pending_cannot_skip_to_structured(self) -> None:
        assert not is_valid_transition(
            ProcessingStatus.PENDING, ProcessingStatus.STRUCTURED
        )

    def test_extracting_can_transition_to_extracted(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.EXTRACTING, ProcessingStatus.EXTRACTED
        )

    def test_extracting_can_transition_to_failed(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.EXTRACTING, ProcessingStatus.FAILED
        )

    def test_extracted_can_transition_to_structuring(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.EXTRACTED, ProcessingStatus.STRUCTURING
        )

    def test_extracted_can_transition_to_deduplicated(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.EXTRACTED, ProcessingStatus.DEDUPLICATED
        )

    def test_extracted_can_transition_to_failed(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.EXTRACTED, ProcessingStatus.FAILED
        )

    def test_extracted_cannot_skip_to_structured(self) -> None:
        assert not is_valid_transition(
            ProcessingStatus.EXTRACTED, ProcessingStatus.STRUCTURED
        )

    def test_structuring_can_transition_to_structured(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.STRUCTURING, ProcessingStatus.STRUCTURED
        )

    def test_structuring_can_transition_to_failed(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.STRUCTURING, ProcessingStatus.FAILED
        )

    def test_structuring_cannot_skip_to_entities_resolved(self) -> None:
        assert not is_valid_transition(
            ProcessingStatus.STRUCTURING, ProcessingStatus.ENTITIES_RESOLVED
        )

    def test_structured_can_transition_to_entity_extracting(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.STRUCTURED, ProcessingStatus.ENTITY_EXTRACTING
        )

    def test_entity_extracting_can_transition_to_entities_resolved(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.ENTITY_EXTRACTING,
            ProcessingStatus.ENTITIES_RESOLVED,
        )

    def test_entities_resolved_can_transition_to_graph_linking(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.ENTITIES_RESOLVED,
            ProcessingStatus.GRAPH_LINKING,
        )

    def test_graph_linking_can_transition_to_graph_linked(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.GRAPH_LINKING, ProcessingStatus.GRAPH_LINKED
        )

    def test_graph_linked_can_transition_to_implications_enriching(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.GRAPH_LINKED,
            ProcessingStatus.IMPLICATIONS_ENRICHING,
        )

    def test_implications_enriching_can_transition_to_implications_enriched(
        self,
    ) -> None:
        assert is_valid_transition(
            ProcessingStatus.IMPLICATIONS_ENRICHING,
            ProcessingStatus.IMPLICATIONS_ENRICHED,
        )

    def test_implications_enriched_can_transition_to_image_generating(
        self,
    ) -> None:
        assert is_valid_transition(
            ProcessingStatus.IMPLICATIONS_ENRICHED,
            ProcessingStatus.IMAGE_GENERATING,
        )

    def test_image_generating_can_transition_to_completed(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.IMAGE_GENERATING,
            ProcessingStatus.COMPLETED,
        )

    def test_image_generating_can_transition_to_failed(self) -> None:
        assert is_valid_transition(
            ProcessingStatus.IMAGE_GENERATING,
            ProcessingStatus.FAILED,
        )

    def test_implications_enriched_cannot_skip_to_completed(self) -> None:
        assert not is_valid_transition(
            ProcessingStatus.IMPLICATIONS_ENRICHED,
            ProcessingStatus.COMPLETED,
        )

    def test_terminal_states_cannot_transition(self) -> None:
        for terminal in TERMINAL_STATUSES:
            for target in ProcessingStatus:
                assert not is_valid_transition(terminal, target), (
                    f"Terminal state {terminal} should not transition to {target}"
                )

    def test_every_in_progress_state_can_reach_failed(self) -> None:
        for in_progress in IN_PROGRESS_STATUSES:
            assert is_valid_transition(in_progress, ProcessingStatus.FAILED), (
                f"In-progress state {in_progress} must be able to transition to FAILED"
            )

    def test_no_self_transitions_allowed(self) -> None:
        for status in ProcessingStatus:
            assert not is_valid_transition(status, status), (
                f"Self-transition should not be allowed for {status}"
            )

    def test_every_status_has_a_transition_entry(self) -> None:
        for status in ProcessingStatus:
            assert status in STATUS_TRANSITIONS, (
                f"Status {status} missing from STATUS_TRANSITIONS map"
            )


class TestStatusCategories:
    def test_actionable_statuses_are_completed_stages(self) -> None:
        expected = {
            ProcessingStatus.PENDING,
            ProcessingStatus.EXTRACTED,
            ProcessingStatus.STRUCTURED,
            ProcessingStatus.ENTITIES_RESOLVED,
            ProcessingStatus.GRAPH_LINKED,
            ProcessingStatus.IMPLICATIONS_ENRICHED,
        }
        assert ACTIONABLE_STATUSES == expected

    def test_in_progress_statuses_are_ing_states(self) -> None:
        expected = {
            ProcessingStatus.EXTRACTING,
            ProcessingStatus.STRUCTURING,
            ProcessingStatus.ENTITY_EXTRACTING,
            ProcessingStatus.GRAPH_LINKING,
            ProcessingStatus.IMPLICATIONS_ENRICHING,
            ProcessingStatus.IMAGE_GENERATING,
        }
        assert IN_PROGRESS_STATUSES == expected

    def test_terminal_statuses_are_end_states(self) -> None:
        expected = {
            ProcessingStatus.COMPLETED,
            ProcessingStatus.FAILED,
            ProcessingStatus.DEDUPLICATED,
        }
        assert TERMINAL_STATUSES == expected

    def test_actionable_and_in_progress_do_not_overlap(self) -> None:
        assert ACTIONABLE_STATUSES.isdisjoint(IN_PROGRESS_STATUSES)

    def test_actionable_and_terminal_do_not_overlap(self) -> None:
        assert ACTIONABLE_STATUSES.isdisjoint(TERMINAL_STATUSES)

    def test_in_progress_and_terminal_do_not_overlap(self) -> None:
        assert IN_PROGRESS_STATUSES.isdisjoint(TERMINAL_STATUSES)

    def test_all_statuses_belong_to_exactly_one_category(self) -> None:
        all_categorized = ACTIONABLE_STATUSES | IN_PROGRESS_STATUSES | TERMINAL_STATUSES
        assert all_categorized == set(ProcessingStatus)


class TestProcessingStatusValues:
    def test_status_values_are_lowercase_snake_case(self) -> None:
        for status in ProcessingStatus:
            assert status.value == status.value.lower(), (
                f"Status {status} value should be lowercase"
            )
            assert " " not in status.value, (
                f"Status {status} value should not contain spaces"
            )

    def test_status_count_matches_spec(self) -> None:
        assert len(ProcessingStatus) == 15
