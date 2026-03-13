from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from src.api.routes.signals import _resolve_hero_image, _signal_to_search_result
from src.api.schemas.responses import (
    ErrorDetail,
    ErrorResponse,
    SearchResponse,
)
from src.repositories.protocols import SignalFilters

router = APIRouter()

DEFAULT_PROJECT_ID = "default"
DEFAULT_PROJECT_NAME = "Forage"
DEFAULT_PROJECT_DESCRIPTION = "Default project"


async def _build_project(request: Request) -> dict:
    signal_repo = request.app.state.signal_repo
    community_repo = request.app.state.community_repo

    status_counts = await signal_repo.count_by_status()
    signal_count = sum(status_counts.values())

    top_communities = await community_repo.get_all_by_level(0)
    community_count = len(top_communities)

    now = datetime.now(UTC).isoformat()

    return {
        "id": DEFAULT_PROJECT_ID,
        "name": DEFAULT_PROJECT_NAME,
        "description": DEFAULT_PROJECT_DESCRIPTION,
        "signal_count": signal_count,
        "community_count": community_count,
        "created_at": now,
        "updated_at": now,
    }


@router.get("/projects")
async def list_projects(request: Request) -> list[dict]:
    project = await _build_project(request)
    return [project]


@router.get("/projects/{project_id}", response_model=None)
async def get_project(
    project_id: str,
    request: Request,
) -> dict | JSONResponse:
    if project_id != DEFAULT_PROJECT_ID:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="PROJECT_NOT_FOUND",
                    message=f"No project found with ID '{project_id}'",
                )
            ).model_dump(),
        )

    return await _build_project(request)


@router.get("/projects/{project_id}/communities", response_model=None)
async def list_project_communities(
    project_id: str,
    request: Request,
) -> list[dict] | JSONResponse:
    if project_id != DEFAULT_PROJECT_ID:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="PROJECT_NOT_FOUND",
                    message=f"No project found with ID '{project_id}'",
                )
            ).model_dump(),
        )

    community_repo = request.app.state.community_repo
    signal_repo = request.app.state.signal_repo
    top_communities = await community_repo.get_all_by_level(0)

    results = []
    for community in top_communities:
        all_children = await community_repo.get_all_by_level(community.level + 1)
        sub_count = len([
            c for c in all_children if c.parent_community_id == community.id
        ])

        signal_ids = await community_repo.get_member_signal_ids(community.id)
        thumbnail_urls: list[str] = []
        for sid in signal_ids[:8]:
            signal = await signal_repo.get_by_id(sid)
            if signal is not None and signal.card is not None and signal.card.hero_image:
                resolved = _resolve_hero_image(signal.card.hero_image)
                if resolved is not None:
                    thumbnail_urls.append(resolved)

        results.append({
            "id": community.id,
            "name": community.name,
            "level": community.level,
            "signal_count": len(signal_ids),
            "sub_community_count": sub_count,
            "parent_community_id": community.parent_community_id,
            "thumbnail_urls": thumbnail_urls,
            "description": community.description,
            "hero_image": community.hero_image,
            "entity_count": community.entity_count,
            "dominant_topics": community.dominant_topics,
            "dominant_entity_types": community.dominant_entity_types,
            "dominant_relationship_types": community.dominant_relationship_types,
            "source_domains": community.source_domains,
            "source_diversity": community.source_diversity,
        })

    return results


@router.get("/projects/{project_id}/signals", response_model=None)
async def list_project_signals(
    project_id: str,
    request: Request,
    limit: int = 30,
    offset: int = 0,
) -> SearchResponse | JSONResponse:
    if project_id != DEFAULT_PROJECT_ID:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="PROJECT_NOT_FOUND",
                    message=f"No project found with ID '{project_id}'",
                )
            ).model_dump(),
        )

    signal_repo = request.app.state.signal_repo
    filters = SignalFilters(status="completed", limit=limit, offset=offset)
    result = await signal_repo.list_signals(filters)
    items = [_signal_to_search_result(s) for s in result.items]
    return SearchResponse(
        results=items, total=result.total, limit=result.limit, offset=result.offset
    )
