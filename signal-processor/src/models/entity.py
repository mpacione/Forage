from __future__ import annotations

from pydantic import BaseModel, Field


class Entity(BaseModel):
    id: str | None = None
    name: str
    type: str
    description: str = ""
    mention_count: int = 1
    embedding: list[float] | None = None


class EntityRelationship(BaseModel):
    source_entity_id: str
    target_entity_id: str
    relationship_type: str
    strength: float = Field(ge=0.0, le=1.0)
    reasoning: str | None = None
    signal_id: str | None = None
