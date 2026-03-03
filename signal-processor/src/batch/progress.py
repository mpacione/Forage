from __future__ import annotations

from dataclasses import dataclass

from src.models.signal import (
    ACTIONABLE_STATUSES,
    IN_PROGRESS_STATUSES,
    TERMINAL_STATUSES,
    ProcessingStatus,
)

_TERMINAL_VALUES = frozenset(s.value for s in TERMINAL_STATUSES)
_IN_PROGRESS_VALUES = frozenset(s.value for s in IN_PROGRESS_STATUSES)
_ACTIONABLE_VALUES = frozenset(s.value for s in ACTIONABLE_STATUSES)


@dataclass(frozen=True)
class BatchProgress:
    counts_by_status: dict[str, int]
    total: int
    completed: int
    failed: int
    in_progress: int
    pending: int
    completion_percentage: float


def calculate_batch_progress(counts: dict[str, int]) -> BatchProgress:
    total = sum(counts.values())

    if total == 0:
        return BatchProgress(
            counts_by_status=counts,
            total=0,
            completed=0,
            failed=0,
            in_progress=0,
            pending=0,
            completion_percentage=0.0,
        )

    completed = counts.get(ProcessingStatus.IMPLICATIONS_ENRICHED.value, 0)
    failed = counts.get(ProcessingStatus.FAILED.value, 0)
    deduplicated = counts.get(ProcessingStatus.DEDUPLICATED.value, 0)

    in_progress = sum(
        count for status, count in counts.items() if status in _IN_PROGRESS_VALUES
    )

    pending = sum(
        count for status, count in counts.items() if status in _ACTIONABLE_VALUES
    )

    completion_percentage = round((completed / total) * 100, 1)

    return BatchProgress(
        counts_by_status=counts,
        total=total,
        completed=completed,
        failed=failed,
        in_progress=in_progress,
        pending=pending,
        completion_percentage=completion_percentage,
    )
