from __future__ import annotations

import hashlib
from dataclasses import dataclass
from urllib.parse import urlparse

from src.batch.parser import SlackUrlEntry
from src.fetcher.url_normalizer import normalize_signal_url
from src.models.signal import ProcessingStatus, Signal
from src.repositories.protocols import SignalRepository


@dataclass(frozen=True)
class IngestionResult:
    total_parsed: int
    created: int
    skipped_duplicate: int
    skipped_invalid: int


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


async def ingest_urls(
    entries: list[SlackUrlEntry],
    signal_repo: SignalRepository,
    batch_size: int = 500,
) -> IngestionResult:
    created = 0
    skipped_duplicate = 0
    skipped_invalid = 0
    seen_normalized: set[str] = set()
    batch: list[Signal] = []

    for entry in entries:
        if not _is_valid_url(entry.url):
            skipped_invalid += 1
            continue

        normalized = normalize_signal_url(entry.url)

        if normalized in seen_normalized:
            skipped_duplicate += 1
            continue
        seen_normalized.add(normalized)

        existing = await signal_repo.get_by_url(normalized)
        if existing is not None:
            skipped_duplicate += 1
            continue

        signal = Signal(
            url=normalized,
            domain=_extract_domain(normalized),
            raw_markdown="",
            raw_word_count=0,
            raw_token_count=0,
            content_fingerprint=_compute_content_fingerprint(normalized),
            processing_status=ProcessingStatus.PENDING,
            source_type="slack_import",
        )
        batch.append(signal)

        if len(batch) >= batch_size:
            await signal_repo.create_batch(batch)
            created += len(batch)
            batch = []

    if batch:
        await signal_repo.create_batch(batch)
        created += len(batch)

    return IngestionResult(
        total_parsed=len(entries),
        created=created,
        skipped_duplicate=skipped_duplicate,
        skipped_invalid=skipped_invalid,
    )
