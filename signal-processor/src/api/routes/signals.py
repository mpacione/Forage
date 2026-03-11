from __future__ import annotations

import hashlib
from urllib.parse import urlparse

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from src.api.schemas.requests import CreateSignalRequest
from src.api.schemas.responses import (
    CreateSignalResponse,
    ErrorDetail,
    ErrorResponse,
    RelatedSignalsResponse,
    SearchResponse,
    SearchResultItem,
    SignalDetailResponse,
    StatusSummaryResponse,
)
from src.fetcher.url_normalizer import normalize_signal_url
from src.models.signal import ProcessingStatus, Signal

router = APIRouter()


def _is_valid_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return bool(parsed.scheme in ("http", "https") and parsed.netloc)
    except Exception:
        return False


def _extract_domain(url: str) -> str:
    parsed = urlparse(url)
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


def _compute_content_fingerprint(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def _resolve_hero_image(path: str | None) -> str | None:
    if not path:
        return None
    if path.startswith("http://") or path.startswith("https://"):
        return path
    if "hero-images/" in path:
        filename = path.split("hero-images/")[-1]
        return f"/hero-images/{filename}"
    return None


def _signal_to_search_result(s: Signal) -> SearchResultItem:
    card = s.card
    hero_image = card.hero_image if card else None
    return SearchResultItem(
        signal_id=s.id or "",
        title=card.title if card else "",
        description=card.description if card else None,
        topics=card.topics if card else [],
        processing_status=s.processing_status.value,
        source_domain=card.source_domain if card else None,
        source_url=card.source_url if card else None,
        date=card.date if card else None,
        hero_image=_resolve_hero_image(hero_image),
    )


@router.post("/signals", status_code=201, response_model=None)
async def create_signal(
    body: CreateSignalRequest,
    request: Request,
) -> CreateSignalResponse | JSONResponse:
    signal_repo = request.app.state.signal_repo

    if not _is_valid_url(body.url):
        return JSONResponse(
            status_code=400,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="INVALID_URL",
                    message="URL must start with http:// or https:// and have a valid domain",
                )
            ).model_dump(),
        )

    normalized = normalize_signal_url(body.url)
    alternate_urls = [body.url] if normalized != body.url else []

    existing = await signal_repo.get_by_url(normalized)
    if existing is not None:
        return JSONResponse(
            status_code=409,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="DUPLICATE_URL",
                    message="This URL has already been processed",
                    existing_signal_id=existing.id,
                )
            ).model_dump(),
        )

    signal = Signal(
        url=normalized,
        domain=_extract_domain(normalized),
        raw_markdown="",
        raw_word_count=0,
        raw_token_count=0,
        content_fingerprint=_compute_content_fingerprint(normalized),
        processing_status=ProcessingStatus.PENDING,
        alternate_urls=alternate_urls,
    )

    signal_id = await signal_repo.create(signal)

    return CreateSignalResponse(
        signal_id=signal_id,
        processing_status=signal.processing_status.value,
    )


@router.get("/signals/status-summary")
async def get_status_summary(request: Request) -> StatusSummaryResponse:
    signal_repo = request.app.state.signal_repo
    counts = await signal_repo.count_by_status()
    return StatusSummaryResponse(counts=counts, total=sum(counts.values()))


@router.get("/signals/search")
async def search_signals(
    q: str,
    request: Request,
    limit: int = 20,
    offset: int = 0,
) -> SearchResponse:
    signal_repo = request.app.state.signal_repo
    result = await signal_repo.search(query=q, limit=limit, offset=offset)
    items = [_signal_to_search_result(s) for s in result.items]
    return SearchResponse(
        results=items, total=result.total, limit=result.limit, offset=result.offset
    )


@router.get("/signals/by-entity/{entity_id}")
async def get_signals_by_entity(
    entity_id: str,
    request: Request,
    limit: int = 20,
    offset: int = 0,
) -> SearchResponse:
    signal_repo = request.app.state.signal_repo
    result = await signal_repo.find_signals_by_entity(
        entity_id=entity_id, limit=limit, offset=offset
    )
    items = [_signal_to_search_result(s) for s in result.items]
    return SearchResponse(
        results=items, total=result.total, limit=result.limit, offset=result.offset
    )


@router.get("/signals/{signal_id}", response_model=None)
async def get_signal(
    signal_id: str,
    request: Request,
) -> SignalDetailResponse | JSONResponse:
    signal_repo = request.app.state.signal_repo

    signal = await signal_repo.get_by_id(signal_id)
    if signal is None:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="SIGNAL_NOT_FOUND",
                    message=f"No signal found with ID '{signal_id}'",
                )
            ).model_dump(),
        )

    card_data = None
    if signal.card:
        card_data = signal.card.model_dump()
        card_data["hero_image"] = _resolve_hero_image(card_data.get("hero_image"))

    return SignalDetailResponse(
        signal_id=signal.id or signal_id,
        processing_status=signal.processing_status.value,
        card=card_data,
        entity_ids=signal.entity_ids if signal.entity_ids else None,
    )


@router.delete("/signals/{signal_id}", response_model=None)
async def delete_signal(
    signal_id: str,
    request: Request,
) -> JSONResponse:
    signal_repo = request.app.state.signal_repo

    deleted = await signal_repo.delete_by_id(signal_id)
    if not deleted:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="SIGNAL_NOT_FOUND",
                    message=f"No signal found with ID '{signal_id}'",
                )
            ).model_dump(),
        )

    return JSONResponse(status_code=204, content=None)


@router.get("/signals/{signal_id}/related", response_model=None)
async def get_related_signals(
    signal_id: str,
    request: Request,
    limit: int = 10,
) -> RelatedSignalsResponse | JSONResponse:
    signal_repo = request.app.state.signal_repo
    signal = await signal_repo.get_by_id(signal_id)
    if signal is None:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="SIGNAL_NOT_FOUND",
                    message=f"No signal found with ID '{signal_id}'",
                )
            ).model_dump(),
        )
    related = await signal_repo.find_related_signals(
        signal_id=signal_id, limit=limit
    )
    items = [_signal_to_search_result(s) for s in related]
    return RelatedSignalsResponse(results=items)
