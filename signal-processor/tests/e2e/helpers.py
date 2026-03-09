from __future__ import annotations

import hashlib
from urllib.parse import urlparse

from src.models.signal import ProcessingStatus, Signal
from src.repositories.protocols import (
    EntityRepository,
    RelationshipRepository,
    SignalRepository,
)


def extract_domain(url: str) -> str:
    parsed = urlparse(url)
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


def content_fingerprint(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


async def ensure_signal_for_url(
    url: str,
    signal_repo: SignalRepository,
) -> tuple[Signal, bool]:
    """Return an existing or new signal for a URL.

    Returns (signal, already_complete):
        - If signal exists and is COMPLETED: (signal, True)
        - If signal exists but not completed: (signal, False)
        - If no signal exists: creates one and returns (signal, False)
    """
    existing = await signal_repo.get_by_url(url)
    if existing is not None:
        already_complete = existing.processing_status == ProcessingStatus.COMPLETED
        return existing, already_complete

    domain = extract_domain(url)
    fingerprint = content_fingerprint(url)
    signal = Signal(
        url=url,
        domain=domain,
        raw_markdown="",
        raw_word_count=0,
        raw_token_count=0,
        content_fingerprint=fingerprint,
        processing_status=ProcessingStatus.PENDING,
    )
    signal_id = await signal_repo.create(signal)
    signal.id = signal_id
    return signal, False


async def backfill_signal_search_fields(
    signal: Signal,
    signal_repo: SignalRepository,
    entity_repo: EntityRepository,
    relationship_repo: RelationshipRepository,
) -> None:
    """Backfill denormalized search fields for a single signal from existing DB data."""
    signal_id = signal.id or ""

    if signal.card is not None:
        await signal_repo.save_card(signal_id, signal.card)

    if signal.entity_ids:
        entities = await entity_repo.get_by_ids(signal.entity_ids)
        names = [e.name for e in entities]
        await signal_repo.save_entity_ids(
            signal_id, signal.entity_ids, entity_names=names
        )

        id_to_name = {e.id: e.name for e in entities if e.id}
        relationships = await relationship_repo.find_by_signal(signal_id)
        descriptions = []
        for rel in relationships:
            src = id_to_name.get(rel.source_entity_id, "")
            tgt = id_to_name.get(rel.target_entity_id, "")
            if src and tgt:
                descriptions.append(f"{src} {rel.relationship_type} {tgt}")
        if descriptions:
            await signal_repo.save_relationship_text(
                signal_id, ", ".join(descriptions)
            )
