from __future__ import annotations

from dataclasses import dataclass, field

from src.models.community import Community
from src.models.signal import Signal


@dataclass(frozen=True)
class LeidenAssignment:
    entity_id: str
    community_id: int
    intermediate_community_ids: list[int] = field(default_factory=list)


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


def build_communities_from_leiden_results(
    assignments: list[LeidenAssignment],
    entity_names: dict[str, str],
    min_community_size: int = 2,
) -> list[Community]:
    if not assignments:
        return []

    groups: dict[int, list[str]] = {}
    for assignment in assignments:
        groups.setdefault(assignment.community_id, []).append(
            assignment.entity_id
        )

    communities: list[Community] = []
    for community_id, entity_ids in sorted(groups.items()):
        if len(entity_ids) < min_community_size:
            continue

        names = [
            entity_names.get(eid, eid) for eid in entity_ids
        ]
        community = Community(
            name=generate_community_name(names),
            level=0,
            member_entity_ids=entity_ids,
            entity_count=len(entity_ids),
        )
        communities.append(community)

    return communities


def build_entity_to_community_map(
    communities: list[Community],
) -> dict[str, str]:
    result: dict[str, str] = {}
    for community in communities:
        if community.id is None:
            continue
        for entity_id in community.member_entity_ids:
            result[entity_id] = community.id
    return result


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


COMMUNITY_CSV_HEADER = [
    "community_id", "name", "level", "entity_count", "member_entity_ids",
]


def format_communities_as_csv_rows(
    communities: list[Community],
) -> list[list[str]]:
    rows: list[list[str]] = [COMMUNITY_CSV_HEADER]
    for c in communities:
        rows.append([
            c.id or "",
            c.name,
            str(c.level),
            str(c.entity_count),
            ";".join(c.member_entity_ids),
        ])
    return rows
