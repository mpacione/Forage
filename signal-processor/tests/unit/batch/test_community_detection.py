from __future__ import annotations

from src.batch.community_detection import (
    CommunityDetectionResult,
    CommunityDetectionSummary,
    LeidenAssignment,
    build_communities_from_leiden_results,
    build_entity_to_community_map,
    derive_signal_community_memberships,
    format_communities_as_csv_rows,
    generate_community_name,
    summarize_community_detection,
)
from src.models.community import Community
from tests.conftest import make_signal


class TestGenerateCommunityName:
    def test_joins_entity_names(self) -> None:
        result = generate_community_name(["OpenAI", "GPT-4", "Sam Altman"])

        assert result == "OpenAI, GPT-4, Sam Altman"

    def test_truncates_to_max_names(self) -> None:
        names = ["A", "B", "C", "D", "E"]

        result = generate_community_name(names, max_names=3)

        assert result == "A, B, C (+2)"

    def test_single_name(self) -> None:
        result = generate_community_name(["Anthropic"])

        assert result == "Anthropic"

    def test_empty_list_returns_unnamed(self) -> None:
        result = generate_community_name([])

        assert result == "Unnamed Community"


class TestBuildCommunitiesFromLeidenResults:
    def test_groups_entities_into_communities(self) -> None:
        assignments = [
            LeidenAssignment("ent-1", 0, []),
            LeidenAssignment("ent-2", 0, []),
            LeidenAssignment("ent-3", 1, []),
        ]
        entity_names = {"ent-1": "OpenAI", "ent-2": "GPT-4", "ent-3": "Google"}

        communities = build_communities_from_leiden_results(
            assignments, entity_names, min_community_size=1
        )

        assert len(communities) == 2
        comm_0 = next(c for c in communities if "OpenAI" in c.name)
        assert set(comm_0.member_entity_ids) == {"ent-1", "ent-2"}
        assert comm_0.entity_count == 2

    def test_filters_by_min_community_size(self) -> None:
        assignments = [
            LeidenAssignment("ent-1", 0, []),
            LeidenAssignment("ent-2", 0, []),
            LeidenAssignment("ent-3", 1, []),
        ]
        entity_names = {"ent-1": "A", "ent-2": "B", "ent-3": "C"}

        communities = build_communities_from_leiden_results(
            assignments, entity_names, min_community_size=2
        )

        assert len(communities) == 1
        assert communities[0].entity_count == 2

    def test_empty_assignments_returns_empty(self) -> None:
        communities = build_communities_from_leiden_results([], {}, min_community_size=1)

        assert communities == []

    def test_uses_intermediate_ids_for_hierarchy(self) -> None:
        assignments = [
            LeidenAssignment("ent-1", 0, [10, 20]),
            LeidenAssignment("ent-2", 0, [10, 20]),
        ]
        entity_names = {"ent-1": "A", "ent-2": "B"}

        communities = build_communities_from_leiden_results(
            assignments, entity_names, min_community_size=1
        )

        assert len(communities) == 1
        assert communities[0].level == 0


class TestBuildEntityToCommunityMap:
    def test_maps_entity_ids_to_community_ids(self) -> None:
        communities = [
            Community(
                id="comm-1",
                name="Cluster A",
                member_entity_ids=["ent-1", "ent-2"],
            ),
            Community(
                id="comm-2",
                name="Cluster B",
                member_entity_ids=["ent-3"],
            ),
        ]

        result = build_entity_to_community_map(communities)

        assert result == {
            "ent-1": "comm-1",
            "ent-2": "comm-1",
            "ent-3": "comm-2",
        }

    def test_empty_communities_returns_empty_map(self) -> None:
        result = build_entity_to_community_map([])

        assert result == {}


class TestDeriveSignalCommunityMemberships:
    def test_maps_signals_to_communities_via_entities(self) -> None:
        signals = [
            make_signal({"id": "sig-1", "entity_ids": ["ent-1", "ent-2"]}),
            make_signal({"id": "sig-2", "entity_ids": ["ent-3"]}),
        ]
        entity_to_community = {
            "ent-1": "comm-A",
            "ent-2": "comm-A",
            "ent-3": "comm-B",
        }

        result = derive_signal_community_memberships(signals, entity_to_community)

        assert result == {
            "sig-1": {"comm-A"},
            "sig-2": {"comm-B"},
        }

    def test_signal_can_belong_to_multiple_communities(self) -> None:
        signals = [
            make_signal({"id": "sig-1", "entity_ids": ["ent-1", "ent-3"]}),
        ]
        entity_to_community = {
            "ent-1": "comm-A",
            "ent-3": "comm-B",
        }

        result = derive_signal_community_memberships(signals, entity_to_community)

        assert result == {"sig-1": {"comm-A", "comm-B"}}

    def test_skips_signals_without_entities(self) -> None:
        signals = [
            make_signal({"id": "sig-1", "entity_ids": []}),
            make_signal({"id": "sig-2", "entity_ids": []}),
        ]

        result = derive_signal_community_memberships(signals, {"ent-1": "comm-A"})

        assert result == {}


class TestSummarizeCommunityDetection:
    def test_computes_summary_stats(self) -> None:
        communities = [
            Community(
                id="c1", name="Big", level=0,
                member_entity_ids=["e1", "e2", "e3"], entity_count=3,
            ),
            Community(
                id="c2", name="Small", level=0,
                member_entity_ids=["e4"], entity_count=1,
            ),
            Community(
                id="c3", name="L1", level=1,
                member_entity_ids=["e1", "e2", "e3", "e4"], entity_count=4,
            ),
        ]
        detection_result = CommunityDetectionResult(
            communities=communities,
            entity_to_community={"e1": "c1", "e2": "c1", "e3": "c1", "e4": "c2"},
            total_entities=4,
            total_communities=3,
            levels=2,
        )

        summary = summarize_community_detection(detection_result)

        assert isinstance(summary, CommunityDetectionSummary)
        assert summary.total_entities == 4
        assert summary.total_communities == 3
        assert summary.levels == 2
        assert summary.max_community_size == 4
        assert summary.min_community_size == 1
        assert summary.communities_by_level == {0: 2, 1: 1}

    def test_empty_result_returns_zero_summary(self) -> None:
        detection_result = CommunityDetectionResult(
            communities=[],
            entity_to_community={},
            total_entities=0,
            total_communities=0,
            levels=0,
        )

        summary = summarize_community_detection(detection_result)

        assert summary.total_communities == 0
        assert summary.avg_community_size == 0.0


class TestFormatCommunitiesAsCsvRows:
    def test_includes_header_and_data_rows(self) -> None:
        communities = [
            Community(
                id="c1", name="AI Cluster", level=0,
                member_entity_ids=["e1", "e2"], entity_count=2,
            ),
        ]

        rows = format_communities_as_csv_rows(communities)

        assert len(rows) == 2
        assert rows[0] == ["community_id", "name", "level", "entity_count", "member_entity_ids"]
        assert rows[1][0] == "c1"
        assert rows[1][1] == "AI Cluster"
        assert rows[1][2] == "0"
        assert rows[1][3] == "2"

    def test_empty_communities_returns_header_only(self) -> None:
        rows = format_communities_as_csv_rows([])

        assert len(rows) == 1
