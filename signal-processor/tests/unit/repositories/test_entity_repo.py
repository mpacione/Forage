from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from src.models.entity import Entity
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from tests.conftest import make_entity
from tests.unit.repositories.conftest import make_mock_driver


def make_entity_record(entity: Entity) -> dict:
    return {
        "e": {
            "id": entity.id,
            "name": entity.name,
            "type": entity.type,
            "description": entity.description,
            "mention_count": entity.mention_count,
            "embedding": None,
        }
    }


def get_session(driver: MagicMock) -> AsyncMock:
    return driver.session.return_value.__aenter__.return_value


class TestNeo4jEntityRepositoryCreate:
    async def test_create_returns_entity_id(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "ent-123"}

        repo = Neo4jEntityRepository(driver)
        entity = make_entity()
        result = await repo.create(entity)

        assert result == "ent-123"

    async def test_create_executes_query_with_entity_label(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "ent-123"}

        repo = Neo4jEntityRepository(driver)
        entity = make_entity({"name": "OpenAI", "type": "ORGANIZATION"})
        await repo.create(entity)

        call_args = session.run.call_args
        query = call_args[0][0]
        assert "Entity" in query


class TestNeo4jEntityRepositoryGetByIds:
    async def test_returns_entities_for_given_ids(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        entity = make_entity({"name": "OpenAI"})
        entity.id = "ent-1"

        async def async_iter():
            record = MagicMock()
            record.__getitem__ = lambda self, key: make_entity_record(entity)["e"]
            yield record

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jEntityRepository(driver)
        results = await repo.get_by_ids(["ent-1"])

        assert len(results) == 1
        assert results[0].name == "OpenAI"


class TestNeo4jEntityRepositoryFindByName:
    async def test_returns_entity_when_found(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        entity = make_entity({"name": "OpenAI"})
        entity.id = "ent-1"
        session.run.return_value.single.return_value = make_entity_record(entity)

        repo = Neo4jEntityRepository(driver)
        result = await repo.find_by_name("OpenAI")

        assert result is not None
        assert result.name == "OpenAI"

    async def test_returns_none_when_not_found(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = None

        repo = Neo4jEntityRepository(driver)
        result = await repo.find_by_name("Nonexistent")

        assert result is None

    async def test_case_insensitive_query(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = None

        repo = Neo4jEntityRepository(driver)
        await repo.find_by_name("openai")

        call_args = session.run.call_args
        query = call_args[0][0]
        assert "toLower" in query


class TestNeo4jEntityRepositoryCreateWithEmbedding:
    async def test_stores_embedding_when_provided(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "ent-123"}

        repo = Neo4jEntityRepository(driver)
        entity = make_entity({"embedding": [0.1, 0.2, 0.3]})
        await repo.create(entity)

        assert session.run.call_count == 2
        second_call_query = session.run.call_args_list[1][0][0]
        assert "embedding" in second_call_query

    async def test_skips_embedding_query_when_none(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "ent-123"}

        repo = Neo4jEntityRepository(driver)
        entity = make_entity()
        await repo.create(entity)

        assert session.run.call_count == 1


class TestNeo4jEntityRepositoryFindSimilarByEmbedding:
    async def test_executes_vector_search_query(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        async def async_iter():
            entity = make_entity({"name": "OpenAI"})
            entity.id = "ent-1"
            record = MagicMock()
            record.__getitem__ = lambda self, key: {
                "node": make_entity_record(entity)["e"],
                "score": 0.92,
            }[key]
            yield record

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jEntityRepository(driver)
        results = await repo.find_similar_by_embedding([0.1, 0.2], 0.85)

        assert len(results) == 1
        assert results[0].name == "OpenAI"

    async def test_uses_entity_embedding_index(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        async def async_iter():
            return
            yield

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jEntityRepository(driver)
        await repo.find_similar_by_embedding([0.1], 0.85)

        call_args = session.run.call_args
        query = call_args[0][0]
        assert "entity_embedding" in query

    async def test_returns_empty_list_when_no_matches(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        async def async_iter():
            return
            yield

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jEntityRepository(driver)
        results = await repo.find_similar_by_embedding([0.1], 0.85)

        assert results == []


class TestNeo4jEntityRepositoryMergeDescriptions:
    async def test_executes_update_query(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jEntityRepository(driver)
        await repo.merge_descriptions("ent-1", "Additional context")

        session.run.assert_called_once()
        call_args = session.run.call_args
        query = call_args[0][0]
        assert "SET" in query
        assert "mention_count" in query
