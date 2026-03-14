from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

import structlog

from src.api.routes.signals import _resolve_hero_image, _signal_to_search_result
from src.api.schemas.responses import (
    DetectCommunitiesResponse,
    ErrorDetail,
    ErrorResponse,
    SearchResponse,
)

logger = structlog.get_logger()

router = APIRouter()


@router.get("/communities/{community_id}", response_model=None)
async def get_community(
    community_id: str,
    request: Request,
) -> dict | JSONResponse:
    community_repo = request.app.state.community_repo

    community = await community_repo.get_by_id(community_id)
    if community is None:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="COMMUNITY_NOT_FOUND",
                    message=f"No community found with ID '{community_id}'",
                )
            ).model_dump(),
        )

    all_communities = await community_repo.get_all_by_level(community.level + 1)
    sub_communities = [
        c for c in all_communities if c.parent_community_id == community_id
    ]

    signal_repo = request.app.state.signal_repo

    all_community_ids = [community.id] + [sub.id for sub in sub_communities]
    all_signal_ids_map = await community_repo.get_member_signal_ids_batch(all_community_ids)

    sub_ids = [sub.id for sub in sub_communities]
    children_counts = await community_repo.get_children_counts(sub_ids) if sub_ids else {}

    all_needed_signal_ids: set[str] = set()
    for sids in all_signal_ids_map.values():
        all_needed_signal_ids.update(sids)
    all_signals = await signal_repo.get_by_ids(list(all_needed_signal_ids))
    signal_by_id = {s.id: s for s in all_signals}

    sub_community_responses = []
    for sub in sub_communities:
        sub_signal_ids = all_signal_ids_map.get(sub.id, [])
        sub_sub_count = children_counts.get(sub.id, 0)
        thumbnail_urls = _get_thumbnail_urls_from_map(signal_by_id, sub_signal_ids)
        sub_community_responses.append({
            "id": sub.id,
            "name": sub.name,
            "level": sub.level,
            "signal_count": len(sub_signal_ids),
            "sub_community_count": sub_sub_count,
            "parent_community_id": sub.parent_community_id,
            "thumbnail_urls": thumbnail_urls,
            "description": sub.description,
            "hero_image": sub.hero_image,
            "entity_count": sub.entity_count,
            "dominant_topics": sub.dominant_topics,
            "dominant_entity_types": sub.dominant_entity_types,
            "dominant_relationship_types": sub.dominant_relationship_types,
            "source_domains": sub.source_domains,
            "source_diversity": sub.source_diversity,
        })

    community_signal_ids = all_signal_ids_map.get(community.id, [])
    signal_count = len(community_signal_ids)
    sub_community_count = len(sub_communities)
    thumbnail_urls = _get_thumbnail_urls_from_map(signal_by_id, community_signal_ids)

    return {
        "id": community.id,
        "name": community.name,
        "level": community.level,
        "signal_count": signal_count,
        "sub_community_count": sub_community_count,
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
        "sub_communities": sub_community_responses,
    }


@router.post("/projects/{project_id}/detect-communities", response_model=None)
async def detect_communities(
    project_id: str,
    request: Request,
) -> DetectCommunitiesResponse | JSONResponse:
    service = getattr(request.app.state, "community_detection_service", None)
    if service is None:
        return JSONResponse(
            status_code=503,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="SERVICE_UNAVAILABLE",
                    message="Community detection service is not configured",
                )
            ).model_dump(),
        )

    detected = await service.detect_if_needed()

    if not detected:
        return DetectCommunitiesResponse(
            communities_created=0,
            status="skipped",
        )

    community_repo = request.app.state.community_repo
    communities = await community_repo.get_all_by_level(0)

    return DetectCommunitiesResponse(
        communities_created=len(communities),
        status="completed",
    )


@router.delete("/communities/{community_id}", response_model=None)
async def delete_community(
    community_id: str,
    request: Request,
) -> JSONResponse:
    community_repo = request.app.state.community_repo

    deleted = await community_repo.delete_by_id(community_id)
    if not deleted:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="COMMUNITY_NOT_FOUND",
                    message=f"No community found with ID '{community_id}'",
                )
            ).model_dump(),
        )

    return JSONResponse(status_code=204, content=None)


@router.get("/communities/{community_id}/signals", response_model=None)
async def get_community_signals(
    community_id: str,
    request: Request,
    limit: int = 30,
    offset: int = 0,
) -> SearchResponse | JSONResponse:
    community_repo = request.app.state.community_repo
    signal_repo = request.app.state.signal_repo

    community = await community_repo.get_by_id(community_id)
    if community is None:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="COMMUNITY_NOT_FOUND",
                    message=f"No community found with ID '{community_id}'",
                )
            ).model_dump(),
        )

    all_signal_ids = await community_repo.get_member_signal_ids(community_id)
    total = len(all_signal_ids)
    page_ids = all_signal_ids[offset : offset + limit]

    signals = await signal_repo.get_by_ids(page_ids)

    items = [_signal_to_search_result(s) for s in signals]
    return SearchResponse(results=items, total=total, limit=limit, offset=offset)


def _get_thumbnail_urls_from_map(
    signal_by_id: dict, signal_ids: list[str], max_count: int = 8
) -> list[str]:
    urls: list[str] = []
    for sid in signal_ids:
        if len(urls) >= max_count:
            break
        signal = signal_by_id.get(sid)
        if signal is not None and signal.card is not None and signal.card.hero_image:
            resolved = _resolve_hero_image(signal.card.hero_image)
            if resolved is not None:
                urls.append(resolved)
    return urls
