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
    entities: list[dict] | None = None
    foresight: dict | None = None


class HealthResponse(BaseModel):
    status: str
