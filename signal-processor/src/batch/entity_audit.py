"""Entity hallucination audit — pure analysis functions."""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from src.models.entity import Entity
from src.models.signal import Signal


class MatchCategory(StrEnum):
    EXACT = "exact"
    SURNAME_FALLBACK = "surname_fallback"
    NO_MATCH = "no_match"


def _is_single_word(name: str) -> bool:
    return len(name.split()) == 1


def categorize_match(entity_name: str, text: str) -> MatchCategory:
    normalized_name = entity_name.lower()
    normalized_text = text.lower()

    if _is_single_word(entity_name):
        pattern = rf"\b{re.escape(normalized_name)}\b"
        if re.search(pattern, normalized_text):
            return MatchCategory.EXACT
        return MatchCategory.NO_MATCH

    if normalized_name in normalized_text:
        return MatchCategory.EXACT

    last_word = entity_name.split()[-1].lower()
    pattern = rf"\b{re.escape(last_word)}\b"
    if re.search(pattern, normalized_text):
        return MatchCategory.SURNAME_FALLBACK

    return MatchCategory.NO_MATCH


@dataclass(frozen=True)
class EntitySignalMatch:
    entity_id: str
    entity_name: str
    entity_type: str
    signal_id: str
    signal_url: str
    match_category: MatchCategory


def build_entity_signal_matches(
    signals_with_entities: list[tuple[Signal, list[Entity]]],
) -> list[EntitySignalMatch]:
    matches: list[EntitySignalMatch] = []
    for signal, entities in signals_with_entities:
        for entity in entities:
            category = categorize_match(entity.name, signal.raw_markdown)
            matches.append(
                EntitySignalMatch(
                    entity_id=entity.id or "",
                    entity_name=entity.name,
                    entity_type=entity.type,
                    signal_id=signal.id or "",
                    signal_url=signal.url,
                    match_category=category,
                )
            )
    return matches


@dataclass(frozen=True)
class HighMentionGap:
    entity_name: str
    entity_type: str
    mention_count: int
    total_signals: int
    grounded_signals: int
    ungrounded_signal_ids: list[str]


@dataclass(frozen=True)
class AuditSummary:
    total_pairs: int
    exact_count: int
    surname_fallback_count: int
    no_match_count: int
    grounded_percentage: float
    entities_with_no_match: list[str]
    high_mention_entities_with_gaps: list[HighMentionGap]


def summarize_audit(
    matches: list[EntitySignalMatch],
    all_entities: list[Entity],
    mention_count_threshold: int = 3,
) -> AuditSummary:
    if not matches:
        return AuditSummary(
            total_pairs=0,
            exact_count=0,
            surname_fallback_count=0,
            no_match_count=0,
            grounded_percentage=0.0,
            entities_with_no_match=[],
            high_mention_entities_with_gaps=[],
        )

    exact = sum(1 for m in matches if m.match_category == MatchCategory.EXACT)
    surname = sum(1 for m in matches if m.match_category == MatchCategory.SURNAME_FALLBACK)
    no_match = sum(1 for m in matches if m.match_category == MatchCategory.NO_MATCH)
    total = len(matches)
    grounded = exact + surname
    grounded_pct = round((grounded / total) * 100, 1) if total > 0 else 0.0

    entities_with_no = sorted({
        m.entity_name for m in matches
        if m.match_category == MatchCategory.NO_MATCH
    })

    entity_lookup = {e.id: e for e in all_entities if e.id}
    entity_signals: dict[str, list[EntitySignalMatch]] = {}
    for m in matches:
        entity_signals.setdefault(m.entity_id, []).append(m)

    gaps: list[HighMentionGap] = []
    for entity_id, entity_matches in entity_signals.items():
        entity = entity_lookup.get(entity_id)
        if entity is None or entity.mention_count < mention_count_threshold:
            continue
        ungrounded = [
            m.signal_id for m in entity_matches
            if m.match_category == MatchCategory.NO_MATCH
        ]
        if ungrounded:
            grounded_count = len(entity_matches) - len(ungrounded)
            gaps.append(HighMentionGap(
                entity_name=entity.name,
                entity_type=entity.type,
                mention_count=entity.mention_count,
                total_signals=len(entity_matches),
                grounded_signals=grounded_count,
                ungrounded_signal_ids=ungrounded,
            ))

    gaps.sort(key=lambda g: -g.mention_count)

    return AuditSummary(
        total_pairs=total,
        exact_count=exact,
        surname_fallback_count=surname,
        no_match_count=no_match,
        grounded_percentage=grounded_pct,
        entities_with_no_match=entities_with_no,
        high_mention_entities_with_gaps=gaps,
    )


CSV_HEADER = [
    "entity_id", "entity_name", "entity_type",
    "signal_id", "signal_url", "match_category",
]


def format_matches_as_csv_rows(
    matches: list[EntitySignalMatch],
) -> list[list[str]]:
    rows: list[list[str]] = [CSV_HEADER]
    for m in matches:
        rows.append([
            m.entity_id,
            m.entity_name,
            m.entity_type,
            m.signal_id,
            m.signal_url,
            m.match_category.value,
        ])
    return rows
