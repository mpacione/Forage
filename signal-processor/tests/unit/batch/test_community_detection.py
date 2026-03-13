from __future__ import annotations

from src.batch.community_detection import (
    CommunityDetectionResult,
    CommunityDetectionSummary,
    CommunityWithMembers,
    LeidenAssignment,
    build_communities_with_members,
    calculate_entity_overlap,
    compute_community_profile,
    derive_signal_community_memberships,
    filter_communities_by_signal_count,
    generate_community_name,
    match_communities,
    summarize_community_detection,
)
from src.models.community import Community
from src.models.entity import EntityRelationship
from tests.conftest import make_community, make_entity, make_signal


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
            Community(id="c1", name="Big", level=0, entity_count=3),
            Community(id="c2", name="Small", level=0, entity_count=1),
            Community(id="c3", name="L1", level=1, entity_count=4),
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


class TestBuildCommunitiesWithMembers:
    def test_groups_entities_into_communities_with_frozen_entity_ids(self) -> None:
        assignments = [
            LeidenAssignment("ent-1", 0, []),
            LeidenAssignment("ent-2", 0, []),
            LeidenAssignment("ent-3", 1, []),
        ]
        entity_names = {"ent-1": "OpenAI", "ent-2": "GPT-4", "ent-3": "Google"}

        result = build_communities_with_members(
            assignments, entity_names, min_community_size=1
        )

        assert len(result) == 2
        comm_0 = next(r for r in result if "OpenAI" in r.community.name)
        assert comm_0.entity_ids == frozenset({"ent-1", "ent-2"})
        assert comm_0.community.entity_count == 2

    def test_filters_by_min_community_size(self) -> None:
        assignments = [
            LeidenAssignment("ent-1", 0, []),
            LeidenAssignment("ent-2", 0, []),
            LeidenAssignment("ent-3", 1, []),
        ]
        entity_names = {"ent-1": "A", "ent-2": "B", "ent-3": "C"}

        result = build_communities_with_members(
            assignments, entity_names, min_community_size=2
        )

        assert len(result) == 1
        assert result[0].community.entity_count == 2

    def test_empty_assignments_returns_empty(self) -> None:
        result = build_communities_with_members([], {}, min_community_size=1)

        assert result == []

    def test_community_has_generated_id(self) -> None:
        assignments = [
            LeidenAssignment("ent-1", 0, []),
            LeidenAssignment("ent-2", 0, []),
        ]
        entity_names = {"ent-1": "A", "ent-2": "B"}

        result = build_communities_with_members(assignments, entity_names)

        assert result[0].community.id is not None
        assert len(result[0].community.id) > 0


class TestCalculateEntityOverlap:
    def test_identical_sets_return_one(self) -> None:
        a = frozenset({"e1", "e2", "e3"})
        b = frozenset({"e1", "e2", "e3"})

        assert calculate_entity_overlap(a, b) == 1.0

    def test_disjoint_sets_return_zero(self) -> None:
        a = frozenset({"e1", "e2"})
        b = frozenset({"e3", "e4"})

        assert calculate_entity_overlap(a, b) == 0.0

    def test_partial_overlap(self) -> None:
        a = frozenset({"e1", "e2", "e3"})
        b = frozenset({"e1", "e2", "e4"})

        assert calculate_entity_overlap(a, b) == 0.5

    def test_empty_sets_return_zero(self) -> None:
        assert calculate_entity_overlap(frozenset(), frozenset()) == 0.0

    def test_one_empty_set_returns_zero(self) -> None:
        assert calculate_entity_overlap(frozenset({"e1"}), frozenset()) == 0.0


class TestFilterCommunitiesBySignalCount:
    def test_removes_communities_below_min_signal_count(self) -> None:
        comm_a = CommunityWithMembers(
            community=Community(id="comm-A", name="Big", entity_count=5),
            entity_ids=frozenset({"e1", "e2", "e3", "e4", "e5"}),
        )
        comm_b = CommunityWithMembers(
            community=Community(id="comm-B", name="Tiny", entity_count=3),
            entity_ids=frozenset({"e6", "e7", "e8"}),
        )
        signal_memberships = {
            "sig-1": {"comm-A"},
            "sig-2": {"comm-A"},
            "sig-3": {"comm-A"},
            "sig-4": {"comm-B"},
        }

        filtered, filtered_memberships = filter_communities_by_signal_count(
            [comm_a, comm_b], signal_memberships, min_signal_count=2
        )

        assert len(filtered) == 1
        assert filtered[0].community.id == "comm-A"
        assert "sig-4" not in filtered_memberships
        assert filtered_memberships == {
            "sig-1": {"comm-A"},
            "sig-2": {"comm-A"},
            "sig-3": {"comm-A"},
        }

    def test_keeps_all_when_above_threshold(self) -> None:
        comm_a = CommunityWithMembers(
            community=Community(id="comm-A", name="A", entity_count=2),
            entity_ids=frozenset({"e1", "e2"}),
        )
        comm_b = CommunityWithMembers(
            community=Community(id="comm-B", name="B", entity_count=2),
            entity_ids=frozenset({"e3", "e4"}),
        )
        signal_memberships = {
            "sig-1": {"comm-A"},
            "sig-2": {"comm-A"},
            "sig-3": {"comm-B"},
            "sig-4": {"comm-B"},
        }

        filtered, filtered_memberships = filter_communities_by_signal_count(
            [comm_a, comm_b], signal_memberships, min_signal_count=2
        )

        assert len(filtered) == 2
        assert len(filtered_memberships) == 4

    def test_removes_community_from_multi_community_signals(self) -> None:
        comm_a = CommunityWithMembers(
            community=Community(id="comm-A", name="Big", entity_count=3),
            entity_ids=frozenset({"e1", "e2", "e3"}),
        )
        comm_b = CommunityWithMembers(
            community=Community(id="comm-B", name="Tiny", entity_count=3),
            entity_ids=frozenset({"e4", "e5", "e6"}),
        )
        signal_memberships = {
            "sig-1": {"comm-A", "comm-B"},
            "sig-2": {"comm-A"},
            "sig-3": {"comm-A"},
        }

        filtered, filtered_memberships = filter_communities_by_signal_count(
            [comm_a, comm_b], signal_memberships, min_signal_count=2
        )

        assert len(filtered) == 1
        assert filtered[0].community.id == "comm-A"
        assert filtered_memberships == {
            "sig-1": {"comm-A"},
            "sig-2": {"comm-A"},
            "sig-3": {"comm-A"},
        }

    def test_empty_communities_returns_empty(self) -> None:
        filtered, filtered_memberships = filter_communities_by_signal_count(
            [], {}, min_signal_count=2
        )

        assert filtered == []
        assert filtered_memberships == {}


class TestMatchCommunities:
    def test_reuses_existing_id_when_overlap_exceeds_threshold(self) -> None:
        existing = [
            CommunityWithMembers(
                community=Community(id="existing-1", name="Old A", entity_count=3),
                entity_ids=frozenset({"e1", "e2", "e3"}),
            ),
        ]
        new = [
            CommunityWithMembers(
                community=Community(id="temp-1", name="New A", entity_count=3),
                entity_ids=frozenset({"e1", "e2", "e4"}),
            ),
        ]

        matched = match_communities(new, existing, overlap_threshold=0.5)

        assert len(matched) == 1
        assert matched[0].community.id == "existing-1"
        assert matched[0].community.name == "New A"

    def test_assigns_new_id_when_below_threshold(self) -> None:
        existing = [
            CommunityWithMembers(
                community=Community(id="existing-1", name="Old A", entity_count=4),
                entity_ids=frozenset({"e1", "e2", "e3", "e4"}),
            ),
        ]
        new = [
            CommunityWithMembers(
                community=Community(id="temp-1", name="New B", entity_count=4),
                entity_ids=frozenset({"e5", "e6", "e7", "e1"}),
            ),
        ]

        matched = match_communities(new, existing, overlap_threshold=0.5)

        assert len(matched) == 1
        assert matched[0].community.id != "existing-1"
        assert matched[0].community.id is not None

    def test_empty_existing_assigns_new_ids(self) -> None:
        new = [
            CommunityWithMembers(
                community=Community(id="temp-1", name="New A", entity_count=2),
                entity_ids=frozenset({"e1", "e2"}),
            ),
        ]

        matched = match_communities(new, [], overlap_threshold=0.5)

        assert len(matched) == 1
        assert matched[0].community.id is not None
        assert matched[0].community.name == "New A"

    def test_each_existing_community_matched_at_most_once(self) -> None:
        existing = [
            CommunityWithMembers(
                community=Community(id="existing-1", name="Old A", entity_count=2),
                entity_ids=frozenset({"e1", "e2"}),
            ),
        ]
        new = [
            CommunityWithMembers(
                community=Community(id="t1", name="New A", entity_count=2),
                entity_ids=frozenset({"e1", "e2"}),
            ),
            CommunityWithMembers(
                community=Community(id="t2", name="New B", entity_count=2),
                entity_ids=frozenset({"e1", "e2"}),
            ),
        ]

        matched = match_communities(new, existing, overlap_threshold=0.5)

        ids = [m.community.id for m in matched]
        assert ids.count("existing-1") == 1


class TestComputeCommunityProfile:
    def test_computes_signal_count(self) -> None:
        community = make_community({"id": "c1", "name": "Test"})
        signals = [
            make_signal({"id": "s1", "domain": "a.com"}),
            make_signal({"id": "s2", "domain": "b.com"}),
            make_signal({"id": "s3", "domain": "c.com"}),
        ]

        result = compute_community_profile(
            community=community,
            member_signals=signals,
            member_entities=[],
            member_relationships=[],
        )

        assert result.signal_count == 3

    def test_computes_dominant_topics_sorted_by_frequency(self) -> None:
        community = make_community({"id": "c1", "name": "Test"})
        signals = [
            make_signal({
                "id": "s1",
                "card": {
                    "title": "A", "source_domain": "a.com", "source_url": "https://a.com",
                    "topics": ["AI", "ML"],
                },
            }),
            make_signal({
                "id": "s2",
                "card": {
                    "title": "B", "source_domain": "b.com", "source_url": "https://b.com",
                    "topics": ["AI", "Robotics"],
                },
            }),
            make_signal({
                "id": "s3",
                "card": {
                    "title": "C", "source_domain": "c.com", "source_url": "https://c.com",
                    "topics": ["AI", "ML", "Ethics"],
                },
            }),
        ]

        result = compute_community_profile(
            community=community,
            member_signals=signals,
            member_entities=[],
            member_relationships=[],
        )

        assert result.dominant_topics[0] == "AI"
        assert "ML" in result.dominant_topics[:3]
        assert len(result.dominant_topics) <= 10

    def test_computes_dominant_entity_types(self) -> None:
        community = make_community({"id": "c1", "name": "Test"})
        entities = [
            make_entity({"id": "e1", "type": "technology"}),
            make_entity({"id": "e2", "type": "technology"}),
            make_entity({"id": "e3", "type": "organization"}),
            make_entity({"id": "e4", "type": "person"}),
        ]

        result = compute_community_profile(
            community=community,
            member_signals=[],
            member_entities=entities,
            member_relationships=[],
        )

        assert result.dominant_entity_types[0] == "technology"
        assert len(result.dominant_entity_types) <= 5

    def test_computes_dominant_relationship_types(self) -> None:
        community = make_community({"id": "c1", "name": "Test"})
        relationships = [
            EntityRelationship(
                source_entity_id="e1", target_entity_id="e2",
                relationship_type="WORKS_WITH", strength=0.8,
            ),
            EntityRelationship(
                source_entity_id="e2", target_entity_id="e3",
                relationship_type="WORKS_WITH", strength=0.7,
            ),
            EntityRelationship(
                source_entity_id="e1", target_entity_id="e3",
                relationship_type="COMPETES_WITH", strength=0.6,
            ),
        ]

        result = compute_community_profile(
            community=community,
            member_signals=[],
            member_entities=[],
            member_relationships=relationships,
        )

        assert result.dominant_relationship_types[0] == "WORKS_WITH"
        assert len(result.dominant_relationship_types) <= 5

    def test_computes_source_domains_and_diversity(self) -> None:
        community = make_community({"id": "c1", "name": "Test"})
        signals = [
            make_signal({"id": "s1", "domain": "arxiv.org"}),
            make_signal({"id": "s2", "domain": "arxiv.org"}),
            make_signal({"id": "s3", "domain": "openai.com"}),
            make_signal({"id": "s4", "domain": "nature.com"}),
        ]

        result = compute_community_profile(
            community=community,
            member_signals=signals,
            member_entities=[],
            member_relationships=[],
        )

        assert "arxiv.org" in result.source_domains
        assert result.source_diversity == 3

    def test_computes_temporal_span(self) -> None:
        community = make_community({"id": "c1", "name": "Test"})
        signals = [
            make_signal({
                "id": "s1",
                "card": {
                    "title": "A", "source_domain": "a.com", "source_url": "https://a.com",
                    "date": "2025-01-15",
                },
            }),
            make_signal({
                "id": "s2",
                "card": {
                    "title": "B", "source_domain": "b.com", "source_url": "https://b.com",
                    "date": "2025-03-20",
                },
            }),
            make_signal({
                "id": "s3",
                "card": {
                    "title": "C", "source_domain": "c.com", "source_url": "https://c.com",
                    "date": "2025-02-10",
                },
            }),
        ]

        result = compute_community_profile(
            community=community,
            member_signals=signals,
            member_entities=[],
            member_relationships=[],
        )

        assert result.temporal_span_start is not None
        assert result.temporal_span_end is not None
        assert result.temporal_span_start.day == 15
        assert result.temporal_span_end.day == 20

    def test_empty_inputs_return_safe_defaults(self) -> None:
        community = make_community({"id": "c1", "name": "Test"})

        result = compute_community_profile(
            community=community,
            member_signals=[],
            member_entities=[],
            member_relationships=[],
        )

        assert result.signal_count == 0
        assert result.dominant_topics == []
        assert result.dominant_entity_types == []
        assert result.dominant_relationship_types == []
        assert result.source_domains == []
        assert result.source_diversity == 0
        assert result.temporal_span_start is None
        assert result.temporal_span_end is None

    def test_returns_new_community_without_mutating_original(self) -> None:
        community = make_community({"id": "c1", "name": "Test"})
        signals = [make_signal({"id": "s1", "domain": "a.com"})]

        result = compute_community_profile(
            community=community,
            member_signals=signals,
            member_entities=[],
            member_relationships=[],
        )

        assert result is not community
        assert community.signal_count == 0
        assert result.signal_count == 1
