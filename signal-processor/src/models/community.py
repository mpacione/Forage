from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class Community(BaseModel):
    id: str | None = None
    name: str
    level: int = 0
    entity_count: int = 0
    description: str | None = None
    description_generated_at: datetime | None = None
    hero_image: str | None = None
    hero_image_prompt: str | None = None
    parent_community_id: str | None = None
