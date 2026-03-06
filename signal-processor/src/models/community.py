from __future__ import annotations

from pydantic import BaseModel, Field


class Community(BaseModel):
    id: str | None = None
    name: str
    level: int = 0
    member_signal_ids: list[str] = Field(default_factory=list)
    member_entity_ids: list[str] = Field(default_factory=list)
    entity_count: int = 0
    report: str | None = None
    parent_community_id: str | None = None
