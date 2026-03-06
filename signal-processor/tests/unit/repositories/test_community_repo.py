from __future__ import annotations

import pytest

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


class TestCommunityRepositoryDeleteAll:
    async def test_clears_all_communities(self) -> None:
        repo = InMemoryCommunityRepository()
        await repo.create(make_community({"name": "A"}))
        await repo.create(make_community({"name": "B"}))
        await repo.create(make_community({"name": "C"}))

        count = await repo.delete_all()

        assert count == 3
        assert await repo.get_all_by_level(0) == []

    async def test_returns_zero_when_empty(self) -> None:
        repo = InMemoryCommunityRepository()

        count = await repo.delete_all()

        assert count == 0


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
