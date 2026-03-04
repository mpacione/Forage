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
