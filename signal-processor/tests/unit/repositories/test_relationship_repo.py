from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from src.models.entity import EntityRelationship
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository
from tests.unit.repositories.conftest import make_mock_driver


def get_session(driver: MagicMock) -> AsyncMock:
    return driver.session.return_value.__aenter__.return_value


class TestNeo4jRelationshipRepositoryCreate:
    async def test_create_returns_relationship_id(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "rel-123"}

        repo = Neo4jRelationshipRepository(driver)
        rel = EntityRelationship(
            source_entity_id="ent-1",
            target_entity_id="ent-2",
            relationship_type="CREATED",
            strength=0.9,
            reasoning="Test reasoning",
        )
        result = await repo.create(rel)

        assert result == "rel-123"

    async def test_uses_merge_not_create(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "rel-123"}

        repo = Neo4jRelationshipRepository(driver)
        rel = EntityRelationship(
            source_entity_id="ent-1",
            target_entity_id="ent-2",
            relationship_type="CREATED",
            strength=0.9,
            signal_id="sig-1",
        )
        await repo.create(rel)

        call_args = session.run.call_args
        query = call_args[0][0]
        assert "MERGE" in query

    async def test_includes_signal_id_in_query_params(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "rel-123"}

        repo = Neo4jRelationshipRepository(driver)
        rel = EntityRelationship(
            source_entity_id="ent-1",
            target_entity_id="ent-2",
            relationship_type="CREATED",
            strength=0.9,
            signal_id="sig-1",
        )
        await repo.create(rel)

        call_args = session.run.call_args
        params = call_args[0][1]
        assert params["signal_id"] == "sig-1"

    async def test_includes_on_create_and_on_match_clauses(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "rel-123"}

        repo = Neo4jRelationshipRepository(driver)
        rel = EntityRelationship(
            source_entity_id="ent-1",
            target_entity_id="ent-2",
            relationship_type="CREATED",
            strength=0.9,
            signal_id="sig-1",
        )
        await repo.create(rel)

        call_args = session.run.call_args
        query = call_args[0][0]
        assert "ON CREATE SET" in query
        assert "ON MATCH SET" in query


class TestNeo4jRelationshipRepositoryFindByEntity:
    async def test_returns_relationships_for_entity(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        async def async_iter():
            record = MagicMock()
            record.__getitem__ = lambda self, key: {
                "r": {
                    "id": "rel-1",
                    "relationship_type": "CREATED",
                    "strength": 0.9,
                    "reasoning": "test",
                    "signal_id": "sig-1",
                },
                "source_id": "ent-1",
                "target_id": "ent-2",
            }[key]
            yield record

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jRelationshipRepository(driver)
        results = await repo.find_by_entity("ent-1")

        assert len(results) == 1
        assert results[0].source_entity_id == "ent-1"
        assert results[0].relationship_type == "CREATED"
        assert results[0].signal_id == "sig-1"

    async def test_returns_empty_list_when_no_relationships(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        async def async_iter():
            return
            yield

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jRelationshipRepository(driver)
        results = await repo.find_by_entity("ent-1")

        assert results == []


class TestFindByEntities:
    async def test_returns_relationships_for_multiple_entities(self) -> None:
        from tests.conftest import InMemoryRelationshipRepository

        repo = InMemoryRelationshipRepository()
        rel1 = EntityRelationship(
            source_entity_id="ent-1", target_entity_id="ent-2",
            relationship_type="CREATED", strength=0.9,
        )
        rel2 = EntityRelationship(
            source_entity_id="ent-3", target_entity_id="ent-4",
            relationship_type="USES", strength=0.7,
        )
        rel3 = EntityRelationship(
            source_entity_id="ent-5", target_entity_id="ent-6",
            relationship_type="OWNS", strength=0.5,
        )
        await repo.create(rel1)
        await repo.create(rel2)
        await repo.create(rel3)

        result = await repo.find_by_entities(["ent-1", "ent-3"])

        assert len(result) == 2
        types = {r.relationship_type for r in result}
        assert types == {"CREATED", "USES"}

    async def test_returns_empty_for_no_matching_entities(self) -> None:
        from tests.conftest import InMemoryRelationshipRepository

        repo = InMemoryRelationshipRepository()
        rel = EntityRelationship(
            source_entity_id="ent-1", target_entity_id="ent-2",
            relationship_type="CREATED", strength=0.9,
        )
        await repo.create(rel)

        result = await repo.find_by_entities(["ent-99"])

        assert result == []

    async def test_returns_empty_for_empty_input(self) -> None:
        from tests.conftest import InMemoryRelationshipRepository

        repo = InMemoryRelationshipRepository()

        result = await repo.find_by_entities([])

        assert result == []

    async def test_deduplicates_relationships(self) -> None:
        from tests.conftest import InMemoryRelationshipRepository

        repo = InMemoryRelationshipRepository()
        rel = EntityRelationship(
            source_entity_id="ent-1", target_entity_id="ent-2",
            relationship_type="CREATED", strength=0.9,
        )
        await repo.create(rel)

        result = await repo.find_by_entities(["ent-1", "ent-2"])

        assert len(result) == 1

    async def test_neo4j_uses_where_in_clause(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        async def async_iter():
            return
            yield

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jRelationshipRepository(driver)
        await repo.find_by_entities(["ent-1", "ent-2"])

        call_args = session.run.call_args
        query = call_args[0][0]
        params = call_args[0][1]
        assert "IN $entity_ids" in query
        assert params["entity_ids"] == ["ent-1", "ent-2"]


class TestNeo4jRelationshipRepositoryFindBySignal:
    async def test_returns_relationships_for_signal(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        async def async_iter():
            record = MagicMock()
            record.__getitem__ = lambda self, key: {
                "r": {
                    "id": "rel-1",
                    "relationship_type": "CREATED",
                    "strength": 0.9,
                    "reasoning": "test",
                    "signal_id": "sig-1",
                },
                "source_id": "ent-1",
                "target_id": "ent-2",
            }[key]
            yield record

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jRelationshipRepository(driver)
        results = await repo.find_by_signal("sig-1")

        assert len(results) == 1
        assert results[0].source_entity_id == "ent-1"
        assert results[0].signal_id == "sig-1"

    async def test_queries_by_signal_id(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        async def async_iter():
            return
            yield

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jRelationshipRepository(driver)
        await repo.find_by_signal("sig-1")

        call_args = session.run.call_args
        query = call_args[0][0]
        params = call_args[0][1]
        assert "signal_id" in query
        assert params["signal_id"] == "sig-1"

    async def test_returns_empty_list_when_no_relationships(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        async def async_iter():
            return
            yield

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jRelationshipRepository(driver)
        results = await repo.find_by_signal("sig-1")

        assert results == []
