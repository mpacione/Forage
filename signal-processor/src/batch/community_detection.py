from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from src.models.community import Community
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


