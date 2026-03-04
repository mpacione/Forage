"""Signal-to-signal relationship discovery — pure analysis functions."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

from src.models.entity import Entity
from src.models.signal import RelatedSignalSummary, Signal


@dataclass(frozen=True)
class SignalRelationship:
    source_signal_id: str
    target_signal_id: str
    target_title: str
    relationship_type: str
    strength: float
    shared_entity_names: list[str]


def build_entity_to_signals_index(
    signals: list[Signal],
) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for signal in signals:
        if not signal.entity_ids or signal.id is None:
            continue
        for entity_id in signal.entity_ids:
            index.setdefault(entity_id, []).append(signal.id)
    return index


def compute_jaccard_strength(set_a: set[str], set_b: set[str]) -> float:
    if not set_a or not set_b:
        return 0.0
    intersection = set_a & set_b
    union = set_a | set_b
    return len(intersection) / len(union)


def discover_relationships(
    signals: list[Signal],
    entities_by_id: dict[str, Entity],
    min_shared_entities: int = 1,
) -> list[SignalRelationship]:
    signals_with_cards = [
        s for s in signals
        if s.id is not None and s.card is not None and s.entity_ids
    ]

    if not signals_with_cards:
        return []

    signal_lookup = {s.id: s for s in signals_with_cards if s.id is not None}
    entity_index = build_entity_to_signals_index(signals_with_cards)

    pair_shared_entities: dict[tuple[str, str], set[str]] = {}
    for entity_id, signal_ids in entity_index.items():
        if len(signal_ids) < 2:
            continue
        for sig_a, sig_b in combinations(sorted(set(signal_ids)), 2):
            pair = (sig_a, sig_b)
            pair_shared_entities.setdefault(pair, set()).add(entity_id)

    relationships: list[SignalRelationship] = []
    for (sig_a_id, sig_b_id), shared_entity_ids in sorted(pair_shared_entities.items()):
        if len(shared_entity_ids) < min_shared_entities:
            continue

        sig_a = signal_lookup[sig_a_id]
        sig_b = signal_lookup[sig_b_id]

        entity_set_a = set(sig_a.entity_ids)
        entity_set_b = set(sig_b.entity_ids)
        strength = compute_jaccard_strength(entity_set_a, entity_set_b)

        shared_names = sorted(
            entities_by_id[eid].name
            for eid in shared_entity_ids
            if eid in entities_by_id
        )

        relationships.append(SignalRelationship(
            source_signal_id=sig_a_id,
            target_signal_id=sig_b_id,
            target_title=sig_b.card.title if sig_b.card else "",
            relationship_type="shared_entities",
            strength=strength,
            shared_entity_names=shared_names,
        ))

    return relationships


def group_by_signal(
    relationships: list[SignalRelationship],
    signals_by_id: dict[str, Signal],
) -> dict[str, list[RelatedSignalSummary]]:
    if not relationships:
        return {}

    grouped: dict[str, list[RelatedSignalSummary]] = {}

    for rel in relationships:
        source_signal = signals_by_id.get(rel.source_signal_id)
        source_title = source_signal.card.title if source_signal and source_signal.card else ""

        grouped.setdefault(rel.source_signal_id, []).append(
            RelatedSignalSummary(
                signal_id=rel.target_signal_id,
                title=rel.target_title,
                relationship_type=rel.relationship_type,
                strength=rel.strength,
                shared_entities=rel.shared_entity_names,
            )
        )

        grouped.setdefault(rel.target_signal_id, []).append(
            RelatedSignalSummary(
                signal_id=rel.source_signal_id,
                title=source_title,
                relationship_type=rel.relationship_type,
                strength=rel.strength,
                shared_entities=rel.shared_entity_names,
            )
        )

    return grouped


@dataclass(frozen=True)
class RelationshipDiscoverySummary:
    total_signals: int
    signals_with_relationships: int
    total_relationship_pairs: int
    avg_relationships_per_connected_signal: float
    strongest_pair_strength: float


def summarize_discovery(
    relationships: list[SignalRelationship],
    total_signal_count: int,
) -> RelationshipDiscoverySummary:
    if not relationships:
        return RelationshipDiscoverySummary(
            total_signals=total_signal_count,
            signals_with_relationships=0,
            total_relationship_pairs=0,
            avg_relationships_per_connected_signal=0.0,
            strongest_pair_strength=0.0,
        )

    connected_signals: set[str] = set()
    signal_relationship_counts: dict[str, int] = {}

    for rel in relationships:
        connected_signals.add(rel.source_signal_id)
        connected_signals.add(rel.target_signal_id)
        signal_relationship_counts[rel.source_signal_id] = (
            signal_relationship_counts.get(rel.source_signal_id, 0) + 1
        )
        signal_relationship_counts[rel.target_signal_id] = (
            signal_relationship_counts.get(rel.target_signal_id, 0) + 1
        )

    total_bidirectional = sum(signal_relationship_counts.values())
    connected_count = len(connected_signals)
    avg = total_bidirectional / connected_count if connected_count > 0 else 0.0
    strongest = max(rel.strength for rel in relationships)

    return RelationshipDiscoverySummary(
        total_signals=total_signal_count,
        signals_with_relationships=connected_count,
        total_relationship_pairs=len(relationships),
        avg_relationships_per_connected_signal=avg,
        strongest_pair_strength=strongest,
    )


CSV_HEADER = [
    "source_signal_id", "target_signal_id", "target_title",
    "relationship_type", "strength", "shared_entity_names",
]


def format_relationships_as_csv_rows(
    relationships: list[SignalRelationship],
) -> list[list[str]]:
    rows: list[list[str]] = [CSV_HEADER]
    for rel in relationships:
        rows.append([
            rel.source_signal_id,
            rel.target_signal_id,
            rel.target_title,
            rel.relationship_type,
            str(rel.strength),
            ";".join(rel.shared_entity_names),
        ])
    return rows
