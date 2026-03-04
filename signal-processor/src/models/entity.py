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


def find_missing_relationship_entity_ids(
    entity_id_to_name: dict[str, str],
    relationships: list[EntityRelationship],
) -> list[str]:
    known = set(entity_id_to_name.keys())
    referenced: set[str] = set()
    for r in relationships:
        referenced.add(r.source_entity_id)
        referenced.add(r.target_entity_id)
    return sorted(referenced - known)
