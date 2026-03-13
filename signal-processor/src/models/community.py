from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class Community(BaseModel):
    id: str | None = None
    name: str
    level: int = 0
    entity_count: int = 0
    parent_community_id: str | None = None

    signal_count: int = 0
    sub_community_count: int = 0
    description: str | None = None
    description_generated_at: datetime | None = None
    hero_image: str | None = None
    hero_image_prompt: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    dominant_topics: list[str] = Field(default_factory=list)
    dominant_entity_types: list[str] = Field(default_factory=list)
    dominant_relationship_types: list[str] = Field(default_factory=list)
    source_domains: list[str] = Field(default_factory=list)
    source_diversity: int = 0
    temporal_span_start: datetime | None = None
    temporal_span_end: datetime | None = None

    findings: list[str] = Field(default_factory=list)
    rank: float | None = None
    rank_explanation: str | None = None
    activity_trend: str | None = None

    modularity_score: float | None = None
    cohesion_score: float | None = None
    stability_score: float | None = None
    predecessor_community_id: str | None = None
