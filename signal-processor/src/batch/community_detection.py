from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from src.models.community import Community
from src.models.entity import Entity, EntityRelationship
from src.models.signal import Signal


@dataclass(frozen=True)
class LeidenAssignment:
    entity_id: str
    community_id: int
    intermediate_community_ids: list[int] = field(default_factory=list)


@dataclass(frozen=True)
class CommunityWithMembers:
    community: Community
    entity_ids: frozenset[str]


@dataclass(frozen=True)
class CommunityDetectionResult:
    communities: list[Community]
    entity_to_community: dict[str, str]
    total_entities: int
    total_communities: int
    levels: int


@dataclass(frozen=True)
class CommunityDetectionSummary:
    total_entities: int
    total_communities: int
    levels: int
    avg_community_size: float
    max_community_size: int
    min_community_size: int
    communities_by_level: dict[int, int]


def generate_community_name(
    entity_names: list[str], max_names: int = 3
) -> str:
    if not entity_names:
        return "Unnamed Community"

    if len(entity_names) <= max_names:
        return ", ".join(entity_names)

    shown = ", ".join(entity_names[:max_names])
    remaining = len(entity_names) - max_names
    return f"{shown} (+{remaining})"



def build_communities_with_members(
    assignments: list[LeidenAssignment],
    entity_names: dict[str, str],
    min_community_size: int = 2,
) -> list[CommunityWithMembers]:
    if not assignments:
        return []

    groups: dict[int, list[str]] = {}
    for assignment in assignments:
        groups.setdefault(assignment.community_id, []).append(
            assignment.entity_id
        )

    results: list[CommunityWithMembers] = []
    for _community_id, entity_ids in sorted(groups.items()):
        if len(entity_ids) < min_community_size:
            continue

        names = [entity_names.get(eid, eid) for eid in entity_ids]
        community = Community(
            id=str(uuid.uuid4()),
            name=generate_community_name(names),
            level=0,
            entity_count=len(entity_ids),
        )
        results.append(
            CommunityWithMembers(
                community=community,
                entity_ids=frozenset(entity_ids),
            )
        )

    return results


def calculate_entity_overlap(
    existing_entity_ids: frozenset[str],
    new_entity_ids: frozenset[str],
) -> float:
    if not existing_entity_ids or not new_entity_ids:
        return 0.0

    intersection = existing_entity_ids & new_entity_ids
    union = existing_entity_ids | new_entity_ids
    return len(intersection) / len(union)


def match_communities(
    new_communities: list[CommunityWithMembers],
    existing_communities: list[CommunityWithMembers],
    overlap_threshold: float = 0.5,
) -> list[CommunityWithMembers]:
    matched_existing_ids: set[str] = set()
    results: list[CommunityWithMembers] = []

    for new_cwm in new_communities:
        best_match: CommunityWithMembers | None = None
        best_overlap = 0.0

        for existing_cwm in existing_communities:
            existing_id = existing_cwm.community.id
            if existing_id is None or existing_id in matched_existing_ids:
                continue

            overlap = calculate_entity_overlap(
                existing_cwm.entity_ids, new_cwm.entity_ids
            )
            if overlap >= overlap_threshold and overlap > best_overlap:
                best_overlap = overlap
                best_match = existing_cwm

        if best_match is not None and best_match.community.id is not None:
            matched_existing_ids.add(best_match.community.id)
            updated_community = new_cwm.community.model_copy(
                update={"id": best_match.community.id}
            )
            results.append(
                CommunityWithMembers(
                    community=updated_community,
                    entity_ids=new_cwm.entity_ids,
                )
            )
        else:
            community_id = new_cwm.community.id or str(uuid.uuid4())
            updated_community = new_cwm.community.model_copy(
                update={"id": community_id}
            )
            results.append(
                CommunityWithMembers(
                    community=updated_community,
                    entity_ids=new_cwm.entity_ids,
                )
            )

    return results


def derive_signal_community_memberships(
    signals: list[Signal],
    entity_to_community: dict[str, str],
) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for signal in signals:
        if signal.id is None or not signal.entity_ids:
            continue
        community_ids: set[str] = set()
        for entity_id in signal.entity_ids:
            comm_id = entity_to_community.get(entity_id)
            if comm_id is not None:
                community_ids.add(comm_id)
        if community_ids:
            result[signal.id] = community_ids
    return result


def filter_communities_by_signal_count(
    communities: list[CommunityWithMembers],
    signal_memberships: dict[str, set[str]],
    min_signal_count: int = 2,
) -> tuple[list[CommunityWithMembers], dict[str, set[str]]]:
    community_signal_counts: dict[str, int] = {}
    for community_ids in signal_memberships.values():
        for cid in community_ids:
            community_signal_counts[cid] = community_signal_counts.get(cid, 0) + 1

    surviving_ids = {
        cid
        for cid, count in community_signal_counts.items()
        if count >= min_signal_count
    }

    filtered_communities = [
        cwm for cwm in communities if cwm.community.id in surviving_ids
    ]

    filtered_memberships: dict[str, set[str]] = {}
    for signal_id, community_ids in signal_memberships.items():
        kept = community_ids & surviving_ids
        if kept:
            filtered_memberships[signal_id] = kept

    return filtered_communities, filtered_memberships


def compute_community_profile(
    community: Community,
    member_signals: list[Signal],
    member_entities: list[Entity],
    member_relationships: list[EntityRelationship],
) -> Community:
    topic_counter: Counter[str] = Counter()
    domains: list[str] = []
    dates: list[datetime] = []

    for signal in member_signals:
        domains.append(signal.domain)
        if signal.card is not None:
            for topic in signal.card.topics:
                topic_counter[topic] += 1
            if signal.card.date is not None:
                try:
                    dates.append(datetime.fromisoformat(signal.card.date))
                except ValueError:
                    pass

    dominant_topics = [t for t, _ in topic_counter.most_common(10)]

    entity_type_counter: Counter[str] = Counter()
    for entity in member_entities:
        entity_type_counter[entity.type] += 1
    dominant_entity_types = [t for t, _ in entity_type_counter.most_common(5)]

    rel_type_counter: Counter[str] = Counter()
    for rel in member_relationships:
        rel_type_counter[rel.relationship_type] += 1
    dominant_relationship_types = [t for t, _ in rel_type_counter.most_common(5)]

    unique_domains = list(dict.fromkeys(domains))
    source_diversity = len(set(domains))

    temporal_span_start = min(dates) if dates else None
    temporal_span_end = max(dates) if dates else None

    return community.model_copy(
        update={
            "signal_count": len(member_signals),
            "dominant_topics": dominant_topics,
            "dominant_entity_types": dominant_entity_types,
            "dominant_relationship_types": dominant_relationship_types,
            "source_domains": unique_domains,
            "source_diversity": source_diversity,
            "temporal_span_start": temporal_span_start,
            "temporal_span_end": temporal_span_end,
        }
    )


def summarize_community_detection(
    result: CommunityDetectionResult,
) -> CommunityDetectionSummary:
    if not result.communities:
        return CommunityDetectionSummary(
            total_entities=result.total_entities,
            total_communities=0,
            levels=0,
            avg_community_size=0.0,
            max_community_size=0,
            min_community_size=0,
            communities_by_level={},
        )

    sizes = [c.entity_count for c in result.communities]
    by_level: dict[int, int] = {}
    for c in result.communities:
        by_level[c.level] = by_level.get(c.level, 0) + 1

    return CommunityDetectionSummary(
        total_entities=result.total_entities,
        total_communities=result.total_communities,
        levels=result.levels,
        avg_community_size=sum(sizes) / len(sizes),
        max_community_size=max(sizes),
        min_community_size=min(sizes),
        communities_by_level=by_level,
    )


