from __future__ import annotations

import pytest

from src.batch.community_detection import CommunityWithMembers
from tests.conftest import InMemoryCommunityRepository, make_community


class TestCommunityRepositoryCreate:
    async def test_create_returns_id(self) -> None:
        repo = InMemoryCommunityRepository()
        community = make_community()

        result = await repo.create(community)

        assert isinstance(result, str)
        assert len(result) > 0

    async def test_create_stores_community(self) -> None:
        repo = InMemoryCommunityRepository()
        community = make_community({"name": "AI Cluster"})

        community_id = await repo.create(community)
        stored = await repo.get_by_id(community_id)

        assert stored is not None
        assert stored.name == "AI Cluster"


class TestCommunityRepositoryGetById:
    async def test_returns_none_for_unknown_id(self) -> None:
        repo = InMemoryCommunityRepository()

        result = await repo.get_by_id("nonexistent-id")

        assert result is None

    async def test_returns_stored_community(self) -> None:
        repo = InMemoryCommunityRepository()
        community = make_community({"name": "Fintech Group", "level": 2})
        community_id = await repo.create(community)

        result = await repo.get_by_id(community_id)

        assert result is not None
        assert result.name == "Fintech Group"
        assert result.level == 2


class TestCommunityRepositoryGetAllByLevel:
    async def test_returns_empty_list_when_no_communities(self) -> None:
        repo = InMemoryCommunityRepository()

        result = await repo.get_all_by_level(0)

        assert result == []

    async def test_filters_by_level(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"name": "Level 0 A", "level": 0}))
        await repo.create(make_community({"name": "Level 0 B", "level": 0}))
        await repo.create(make_community({"name": "Level 1", "level": 1}))

        level_0 = await repo.get_all_by_level(0)
        level_1 = await repo.get_all_by_level(1)
        level_2 = await repo.get_all_by_level(2)

        assert len(level_0) == 2
        assert len(level_1) == 1
        assert level_1[0].name == "Level 1"
        assert len(level_2) == 0


class TestCommunityRepositoryUpsertBatch:
    async def test_stores_multiple_communities(self) -> None:
        repo = InMemoryCommunityRepository()
        communities = [
            make_community({"name": "Cluster A"}),
            make_community({"name": "Cluster B"}),
            make_community({"name": "Cluster C"}),
        ]

        ids = await repo.upsert_batch(communities)

        assert len(ids) == 3
        for community_id in ids:
            stored = await repo.get_by_id(community_id)
            assert stored is not None

    async def test_upsert_updates_existing_by_id(self) -> None:
        repo = InMemoryCommunityRepository()
        community = make_community({"id": "comm-fixed", "name": "Original"})
        await repo.create(community)

        updated = make_community({"id": "comm-fixed", "name": "Updated", "level": 2})
        ids = await repo.upsert_batch([updated])

        assert ids == ["comm-fixed"]
        stored = await repo.get_by_id("comm-fixed")
        assert stored is not None
        assert stored.name == "Updated"
        assert stored.level == 2


class TestCommunityRepositoryEntityMemberships:
    async def test_set_and_get_entity_memberships(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "A"}))

        await repo.set_entity_memberships("comm-1", ["ent-1", "ent-2"])

        result = await repo.get_member_entity_ids("comm-1")
        assert set(result) == {"ent-1", "ent-2"}

    async def test_replaces_previous_memberships(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "A"}))

        await repo.set_entity_memberships("comm-1", ["ent-1", "ent-2"])
        await repo.set_entity_memberships("comm-1", ["ent-3"])

        result = await repo.get_member_entity_ids("comm-1")
        assert set(result) == {"ent-3"}

    async def test_returns_empty_for_unknown_community(self) -> None:
        repo = InMemoryCommunityRepository()

        result = await repo.get_member_entity_ids("nonexistent")
        assert result == []


class TestCommunityRepositorySignalMemberships:
    async def test_set_and_get_signal_memberships(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "A"}))

        await repo.set_signal_memberships("comm-1", ["sig-1", "sig-2"])

        result = await repo.get_member_signal_ids("comm-1")
        assert set(result) == {"sig-1", "sig-2"}

    async def test_replaces_previous_signal_memberships(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "A"}))

        await repo.set_signal_memberships("comm-1", ["sig-1"])
        await repo.set_signal_memberships("comm-1", ["sig-2", "sig-3"])

        result = await repo.get_member_signal_ids("comm-1")
        assert set(result) == {"sig-2", "sig-3"}

    async def test_returns_empty_for_unknown_community(self) -> None:
        repo = InMemoryCommunityRepository()

        result = await repo.get_member_signal_ids("nonexistent")
        assert result == []


class TestCommunityRepositorySignalCommunityIds:
    async def test_signal_can_belong_to_multiple_communities(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "A"}))
        await repo.create(make_community({"id": "comm-2", "name": "B"}))

        await repo.set_signal_memberships("comm-1", ["sig-1"])
        await repo.set_signal_memberships("comm-2", ["sig-1"])

        result = await repo.get_signal_community_ids("sig-1")
        assert set(result) == {"comm-1", "comm-2"}

    async def test_returns_empty_for_unknown_signal(self) -> None:
        repo = InMemoryCommunityRepository()

        result = await repo.get_signal_community_ids("nonexistent")
        assert result == []


class TestCommunityRepositoryCleanupEmpty:
    async def test_removes_communities_with_no_entity_memberships(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "Has Members"}))
        await repo.create(make_community({"id": "comm-2", "name": "Empty"}))
        await repo.set_entity_memberships("comm-1", ["ent-1"])

        removed = await repo.cleanup_empty_communities()

        assert removed == 1
        assert await repo.get_by_id("comm-1") is not None
        assert await repo.get_by_id("comm-2") is None

    async def test_returns_zero_when_all_have_members(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "A"}))
        await repo.set_entity_memberships("comm-1", ["ent-1"])

        removed = await repo.cleanup_empty_communities()
        assert removed == 0


class TestCommunityRepositoryGetAllWithEntityIds:
    async def test_returns_communities_with_entity_ids(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "A", "level": 0}))
        await repo.create(make_community({"id": "comm-2", "name": "B", "level": 0}))
        await repo.set_entity_memberships("comm-1", ["ent-1", "ent-2"])
        await repo.set_entity_memberships("comm-2", ["ent-3"])

        result = await repo.get_all_with_entity_ids(0)

        assert len(result) == 2
        cwm_1 = next(r for r in result if r.community.id == "comm-1")
        assert cwm_1.entity_ids == frozenset({"ent-1", "ent-2"})
        cwm_2 = next(r for r in result if r.community.id == "comm-2")
        assert cwm_2.entity_ids == frozenset({"ent-3"})

    async def test_filters_by_level(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "c0", "name": "L0", "level": 0}))
        await repo.create(make_community({"id": "c1", "name": "L1", "level": 1}))
        await repo.set_entity_memberships("c0", ["ent-1"])
        await repo.set_entity_memberships("c1", ["ent-2"])

        result = await repo.get_all_with_entity_ids(0)

        assert len(result) == 1
        assert result[0].community.id == "c0"


class TestCommunityRepositoryUpdate:
    async def test_update_persists_enrichment_fields(self) -> None:
        repo = InMemoryCommunityRepository()
        community = make_community({"id": "comm-1", "name": "Original Name"})
        await repo.create(community)

        community.name = "AI Safety Research"
        community.description = "A thematic cluster about AI safety"
        community.signal_count = 5
        community.dominant_topics = ["AI safety", "alignment"]
        community.source_domains = ["arxiv.org", "openai.com"]
        community.source_diversity = 2
        await repo.update(community)

        stored = await repo.get_by_id("comm-1")
        assert stored is not None
        assert stored.name == "AI Safety Research"
        assert stored.description == "A thematic cluster about AI safety"
        assert stored.signal_count == 5
        assert stored.dominant_topics == ["AI safety", "alignment"]
        assert stored.source_domains == ["arxiv.org", "openai.com"]
        assert stored.source_diversity == 2

    async def test_update_nonexistent_community_is_noop(self) -> None:
        repo = InMemoryCommunityRepository()
        community = make_community({"id": "nonexistent", "name": "Ghost"})

        await repo.update(community)

        assert await repo.get_by_id("nonexistent") is None


class TestGetMemberSignalIdsBatch:
    async def test_returns_signal_ids_for_multiple_communities(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "A"}))
        await repo.create(make_community({"id": "comm-2", "name": "B"}))
        await repo.set_signal_memberships("comm-1", ["sig-1", "sig-2"])
        await repo.set_signal_memberships("comm-2", ["sig-3"])

        result = await repo.get_member_signal_ids_batch(["comm-1", "comm-2"])

        assert set(result["comm-1"]) == {"sig-1", "sig-2"}
        assert result["comm-2"] == ["sig-3"]

    async def test_returns_empty_dict_for_empty_input(self) -> None:
        repo = InMemoryCommunityRepository()

        result = await repo.get_member_signal_ids_batch([])

        assert result == {}

    async def test_returns_empty_lists_for_communities_without_signals(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "A"}))

        result = await repo.get_member_signal_ids_batch(["comm-1"])

        assert result == {"comm-1": []}


class TestGetChildrenCounts:
    async def test_returns_child_counts_per_parent(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "parent-1", "name": "P1", "level": 0}))
        await repo.create(make_community({"id": "parent-2", "name": "P2", "level": 0}))
        await repo.create(make_community({
            "id": "child-1", "name": "C1", "level": 1,
            "parent_community_id": "parent-1",
        }))
        await repo.create(make_community({
            "id": "child-2", "name": "C2", "level": 1,
            "parent_community_id": "parent-1",
        }))
        await repo.create(make_community({
            "id": "child-3", "name": "C3", "level": 1,
            "parent_community_id": "parent-2",
        }))

        result = await repo.get_children_counts(["parent-1", "parent-2"])

        assert result == {"parent-1": 2, "parent-2": 1}

    async def test_returns_zero_for_parents_without_children(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "parent-1", "name": "P1", "level": 0}))

        result = await repo.get_children_counts(["parent-1"])

        assert result == {"parent-1": 0}

    async def test_returns_empty_dict_for_empty_input(self) -> None:
        repo = InMemoryCommunityRepository()

        result = await repo.get_children_counts([])

        assert result == {}


class TestCommunityRepositoryDeleteById:
    async def test_deletes_community_and_its_memberships(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"id": "comm-1", "name": "A"}))
        await repo.set_entity_memberships("comm-1", ["ent-1"])
        await repo.set_signal_memberships("comm-1", ["sig-1"])

        deleted = await repo.delete_by_id("comm-1")

        assert deleted is True
        assert await repo.get_by_id("comm-1") is None
        assert await repo.get_member_entity_ids("comm-1") == []
        assert await repo.get_member_signal_ids("comm-1") == []

    async def test_returns_false_for_unknown_community(self) -> None:
        repo = InMemoryCommunityRepository()

        deleted = await repo.delete_by_id("nonexistent")
        assert deleted is False
