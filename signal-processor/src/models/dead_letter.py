from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class ErrorType(StrEnum):
    RETRYABLE = "retryable"
    NON_RETRYABLE = "non_retryable"


class DeadLetterEntry(BaseModel):
    id: str | None = None
    url: str
    stage: str
    error_type: ErrorType
    error_message: str
    retry_count: int = 0
    max_retries: int = 4
    next_retry_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    payload_snapshot: dict | None = None
