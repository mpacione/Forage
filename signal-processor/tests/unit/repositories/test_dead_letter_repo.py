from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from src.models.dead_letter import DeadLetterEntry, ErrorType
from src.repositories.neo4j.dead_letter_repo import Neo4jDeadLetterRepository
from tests.conftest import make_dead_letter_entry
from tests.unit.repositories.conftest import make_mock_driver


def get_session(driver: MagicMock) -> AsyncMock:
    return driver.session.return_value.__aenter__.return_value


class TestNeo4jDeadLetterRepositoryCreate:
    async def test_create_returns_entry_id(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "dle-123"}

        repo = Neo4jDeadLetterRepository(driver)
        entry = make_dead_letter_entry()
        result = await repo.create(entry)

        assert result == "dle-123"

    async def test_create_executes_query(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "dle-123"}

        repo = Neo4jDeadLetterRepository(driver)
        entry = make_dead_letter_entry()
        await repo.create(entry)

        session.run.assert_called_once()
        call_args = session.run.call_args
        query = call_args[0][0]
        assert "DeadLetterEntry" in query


class TestNeo4jDeadLetterRepositoryListRetryable:
    async def test_queries_for_retryable_entries(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        async def async_iter():
            return
            yield

        session.run.return_value.__aiter__ = lambda self: async_iter()

        repo = Neo4jDeadLetterRepository(driver)
        results = await repo.list_retryable()

        assert results == []
        call_args = session.run.call_args
        query = call_args[0][0]
        assert "retryable" in query.lower() or "error_type" in query


class TestNeo4jDeadLetterRepositoryMarkRetried:
    async def test_increments_retry_count(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jDeadLetterRepository(driver)
        await repo.mark_retried("dle-123")

        session.run.assert_called_once()
        call_args = session.run.call_args
        query = call_args[0][0]
        assert "retry_count" in query
