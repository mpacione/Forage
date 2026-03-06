from __future__ import annotations

import asyncio
from typing import Any, Protocol

import structlog

from src.pipeline.entities.service import ExtractedEntity

logger = structlog.get_logger()

LABEL_TO_TYPE: dict[str, str] = {
    "person": "PERSON",
    "organization": "ORGANIZATION",
    "location": "LOCATION",
    "event": "EVENT",
    "publication": "PUBLICATION",
    "organism": "ORGANISM",
    "disease": "DISEASE",
    "technology": "TECHNOLOGY",
    "concept": "CONCEPT",
    "material": "MATERIAL",
    "product": "PRODUCT",
}

TYPE_TO_LABEL: dict[str, str] = {v: k for k, v in LABEL_TO_TYPE.items()}


class GlinerModel(Protocol):
    def predict_entities(
        self,
        text: str,
        labels: list[str],
        threshold: float = 0.5,
        flat_ner: bool = True,
    ) -> list[dict[str, Any]]: ...


def _split_into_chunks(
    text: str,
    chunk_size_words: int,
    overlap_words: int,
) -> list[str]:
    words = text.split()

    if len(words) <= chunk_size_words:
        return [text]

    step = max(chunk_size_words - overlap_words, 1)
    chunks: list[str] = []
    start = 0

    while start < len(words):
        end = start + chunk_size_words
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start += step

    return chunks


class GlinerEntityExtractor:
    def __init__(
        self,
        model: GlinerModel,
        threshold: float = 0.4,
        chunk_size_words: int = 300,
        chunk_overlap_words: int = 50,
    ) -> None:
        self._model = model
        self._threshold = threshold
        self._chunk_size_words = chunk_size_words
        self._chunk_overlap_words = chunk_overlap_words

    async def extract(
        self, text: str, entity_types: list[str]
    ) -> list[ExtractedEntity]:
        labels = [
            TYPE_TO_LABEL[t]
            for t in entity_types
            if t in TYPE_TO_LABEL
        ]

        if not labels:
            return []

        chunks = _split_into_chunks(
            text, self._chunk_size_words, self._chunk_overlap_words
        )

        all_raw: list[dict[str, Any]] = []
        for chunk in chunks:
            try:
                raw = await asyncio.to_thread(
                    self._model.predict_entities,
                    chunk,
                    labels,
                    threshold=self._threshold,
                    flat_ner=True,
                )
                all_raw.extend(raw)
            except Exception:
                logger.warning("gliner_chunk_prediction_failed", exc_info=True)

        return _convert_and_deduplicate(all_raw)


def _convert_and_deduplicate(
    raw_entities: list[dict[str, Any]],
) -> list[ExtractedEntity]:
    seen: dict[str, ExtractedEntity] = {}

    for raw in raw_entities:
        label = raw.get("label", "")
        entity_type = LABEL_TO_TYPE.get(label)
        if entity_type is None:
            continue

        name = raw.get("text", "").strip()
        if not name:
            continue

        score = float(raw.get("score", 0.0))
        entity = ExtractedEntity(name=name, type=entity_type, confidence=score)

        key = name.lower()
        existing = seen.get(key)
        if existing is None or score > existing.confidence:
            seen[key] = entity

    return list(seen.values())
