from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from src.api.schemas.responses import (
    ErrorDetail,
    ErrorResponse,
)

router = APIRouter()


@router.get("/entities/{entity_id}", response_model=None)
async def get_entity(
    entity_id: str,
    request: Request,
) -> dict | JSONResponse:
    entity_repo = request.app.state.entity_repo
    relationship_repo = request.app.state.relationship_repo
    signal_repo = request.app.state.signal_repo

    entities = await entity_repo.get_by_ids([entity_id])
    if not entities:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="ENTITY_NOT_FOUND",
                    message=f"No entity found with ID '{entity_id}'",
                )
            ).model_dump(),
        )

    entity = entities[0]
    relationships = await relationship_repo.find_by_entity(entity_id)

    related_ids: set[str] = set()
    for rel in relationships:
        related_ids.add(rel.source_entity_id)
        related_ids.add(rel.target_entity_id)
    related_ids.discard(entity_id)

    related_entities = await entity_repo.get_by_ids(list(related_ids))
    entity_map = {e.id: e for e in related_entities}

    groups: dict[str, list[dict]] = defaultdict(list)
    seen_in_group: dict[str, set[str]] = defaultdict(set)
    for rel in relationships:
        other_id = (
            rel.target_entity_id
            if rel.source_entity_id == entity_id
            else rel.source_entity_id
        )
        if other_id in seen_in_group[rel.relationship_type]:
            continue
        other = entity_map.get(other_id)
        if other is None:
            continue
        seen_in_group[rel.relationship_type].add(other_id)
        groups[rel.relationship_type].append({
            "id": other.id,
            "name": other.name,
            "type": other.type,
            "description": other.description,
            "mention_count": other.mention_count,
        })

    connected_entities = [
        {"relationship_type": rt, "entities": ents}
        for rt, ents in groups.items()
    ]

    signal_result = await signal_repo.find_signals_by_entity(
        entity_id=entity_id, limit=0, offset=0,
    )

    return {
        "entity": {
            "id": entity.id,
            "name": entity.name,
            "type": entity.type,
            "description": entity.description,
            "mention_count": entity.mention_count,
        },
        "connected_entities": connected_entities,
        "signal_count": signal_result.total,
    }
