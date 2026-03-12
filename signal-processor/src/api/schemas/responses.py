from __future__ import annotations

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str
    existing_signal_id: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class CreateSignalResponse(BaseModel):
    signal_id: str
    processing_status: str


class SignalDetailResponse(BaseModel):
    signal_id: str
    processing_status: str
    card: dict | None = None
    entity_ids: list[str] | None = None


class StatusSummaryResponse(BaseModel):
    counts: dict[str, int]
    total: int


class SearchResultItem(BaseModel):
    signal_id: str
    title: str
    description: str | None = None
    topics: list[str] = []
    processing_status: str
    source_domain: str | None = None
    source_url: str | None = None
    date: str | None = None
    hero_image: str | None = None


class SearchResponse(BaseModel):
    results: list[SearchResultItem]
    total: int
    limit: int
    offset: int


class RelatedSignalsResponse(BaseModel):
    results: list[SearchResultItem]


class HealthResponse(BaseModel):
    status: str


class DetectCommunitiesResponse(BaseModel):
    communities_created: int
    status: str
