from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from src.models.signal import Signal


@dataclass(frozen=True)
class FailureDetail:
    url: str
    stage: str
    error_message: str


@dataclass(frozen=True)
class FailureSummary:
    total_failed: int
    by_stage: dict[str, int]
    details: list[FailureDetail]


def summarize_failures(failed_signals: list[Signal]) -> FailureSummary:
    if not failed_signals:
        return FailureSummary(total_failed=0, by_stage={}, details=[])

    by_stage: dict[str, int] = defaultdict(int)
    details: list[FailureDetail] = []

    for signal in failed_signals:
        stage = signal.failure_stage or "unknown"
        by_stage[stage] += 1
        details.append(
            FailureDetail(
                url=signal.url,
                stage=stage,
                error_message=signal.failure_message or "",
            )
        )

    return FailureSummary(
        total_failed=len(failed_signals),
        by_stage=dict(by_stage),
        details=details,
    )
