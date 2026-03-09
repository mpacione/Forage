from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class ProcessingStatus(StrEnum):
    PENDING = "pending"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    STRUCTURING = "structuring"
    STRUCTURED = "structured"
    ENTITY_EXTRACTING = "entity_extracting"
    ENTITIES_RESOLVED = "entities_resolved"
    GRAPH_LINKING = "graph_linking"
    GRAPH_LINKED = "graph_linked"
    IMPLICATIONS_ENRICHING = "implications_enriching"
    IMPLICATIONS_ENRICHED = "implications_enriched"
    IMAGE_GENERATING = "image_generating"
    COMPLETED = "completed"
    FAILED = "failed"
    DEDUPLICATED = "deduplicated"


ACTIONABLE_STATUSES = frozenset({
    ProcessingStatus.PENDING,
    ProcessingStatus.EXTRACTED,
    ProcessingStatus.STRUCTURED,
    ProcessingStatus.ENTITIES_RESOLVED,
    ProcessingStatus.GRAPH_LINKED,
    ProcessingStatus.IMPLICATIONS_ENRICHED,
})

IN_PROGRESS_STATUSES = frozenset({
    ProcessingStatus.EXTRACTING,
    ProcessingStatus.STRUCTURING,
    ProcessingStatus.ENTITY_EXTRACTING,
    ProcessingStatus.GRAPH_LINKING,
    ProcessingStatus.IMPLICATIONS_ENRICHING,
    ProcessingStatus.IMAGE_GENERATING,
})

IN_PROGRESS_TO_ACTIONABLE: dict[ProcessingStatus, ProcessingStatus] = {
    ProcessingStatus.EXTRACTING: ProcessingStatus.PENDING,
    ProcessingStatus.STRUCTURING: ProcessingStatus.EXTRACTED,
    ProcessingStatus.ENTITY_EXTRACTING: ProcessingStatus.STRUCTURED,
    ProcessingStatus.GRAPH_LINKING: ProcessingStatus.ENTITIES_RESOLVED,
    ProcessingStatus.IMPLICATIONS_ENRICHING: ProcessingStatus.GRAPH_LINKED,
    ProcessingStatus.IMAGE_GENERATING: ProcessingStatus.IMPLICATIONS_ENRICHED,
}

TERMINAL_STATUSES = frozenset({
    ProcessingStatus.COMPLETED,
    ProcessingStatus.FAILED,
    ProcessingStatus.DEDUPLICATED,
})

STATUS_TRANSITIONS: dict[ProcessingStatus, frozenset[ProcessingStatus]] = {
    ProcessingStatus.PENDING: frozenset({
        ProcessingStatus.EXTRACTING,
        ProcessingStatus.DEDUPLICATED,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.EXTRACTING: frozenset({
        ProcessingStatus.EXTRACTED,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.EXTRACTED: frozenset({
        ProcessingStatus.STRUCTURING,
        ProcessingStatus.DEDUPLICATED,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.STRUCTURING: frozenset({
        ProcessingStatus.STRUCTURED,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.STRUCTURED: frozenset({
        ProcessingStatus.ENTITY_EXTRACTING,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.ENTITY_EXTRACTING: frozenset({
        ProcessingStatus.ENTITIES_RESOLVED,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.ENTITIES_RESOLVED: frozenset({
        ProcessingStatus.GRAPH_LINKING,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.GRAPH_LINKING: frozenset({
        ProcessingStatus.GRAPH_LINKED,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.GRAPH_LINKED: frozenset({
        ProcessingStatus.IMPLICATIONS_ENRICHING,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.IMPLICATIONS_ENRICHING: frozenset({
        ProcessingStatus.IMPLICATIONS_ENRICHED,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.IMPLICATIONS_ENRICHED: frozenset({
        ProcessingStatus.IMAGE_GENERATING,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.IMAGE_GENERATING: frozenset({
        ProcessingStatus.COMPLETED,
        ProcessingStatus.FAILED,
    }),
    ProcessingStatus.COMPLETED: frozenset(),
    ProcessingStatus.FAILED: frozenset(),
    ProcessingStatus.DEDUPLICATED: frozenset(),
}


class Sentiment(BaseModel):
    polarity: float = Field(ge=-1.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)


class RelatedSignalSummary(BaseModel):
    signal_id: str
    title: str
    relationship_type: str
    strength: float
    shared_entities: list[str] = Field(default_factory=list)


class SignalCard(BaseModel):
    title: str
    subtitle: str | None = None
    source_domain: str
    source_url: str
    date: str | None = None
    hero_image: str | None = None
    hero_image_prompt: str | None = None
    topics: list[str] = Field(default_factory=list)
    sentiment: Sentiment | None = None
    signal_strength: float | None = None
    maturity: str | None = None
    signal_horizon_type: str | None = None
    effective_freshness: float | None = None
    description: str | None = None
    implications: str | None = None
    author: str | None = None
    content_type: str | None = None
    shared_by: str | None = None
    related_signals: list[RelatedSignalSummary] | None = None
    novelty_score: float | None = None
    source_diversity_score: float | None = None


class Signal(BaseModel):
    id: str | None = None
    url: str
    domain: str
    raw_markdown: str
    raw_word_count: int
    raw_token_count: int
    content_fingerprint: str
    hero_image_url: str | None = None
    author: str | None = None
    source_type: str = "user_submitted"
    processing_status: ProcessingStatus = ProcessingStatus.EXTRACTED
    failure_stage: str | None = None
    failure_message: str | None = None
    alternate_urls: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    card: SignalCard | None = None
    extracted_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    structured_at: datetime | None = None
    completed_at: datetime | None = None
    claimed_by: str | None = None
    claimed_at: datetime | None = None


def is_valid_transition(
    current: ProcessingStatus,
    target: ProcessingStatus,
) -> bool:
    allowed = STATUS_TRANSITIONS.get(current, frozenset())
    return target in allowed
