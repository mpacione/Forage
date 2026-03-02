from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.models.signal import ProcessingStatus, Signal, SignalCard
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from tests.conftest import make_signal
from tests.unit.repositories.conftest import make_mock_driver


def make_signal_record(signal: Signal) -> dict:
    card_json = signal.card.model_dump_json() if signal.card else None
    return {
        "s": {
            "id": signal.id,
            "url": signal.url,
            "domain": signal.domain,
            "raw_markdown": signal.raw_markdown,
            "raw_word_count": signal.raw_word_count,
            "raw_token_count": signal.raw_token_count,
            "content_fingerprint": signal.content_fingerprint,
            "source_type": signal.source_type,
            "processing_status": signal.processing_status.value,
            "failure_stage": signal.failure_stage,
            "failure_message": signal.failure_message,
            "alternate_urls": json.dumps(signal.alternate_urls),
            "entity_ids": json.dumps(signal.entity_ids),
            "card": card_json,
            "extracted_at": signal.extracted_at.isoformat(),
            "structured_at": None,
            "completed_at": None,
        }
    }


def get_session(driver: MagicMock) -> AsyncMock:
    return driver.session.return_value.__aenter__.return_value


class TestNeo4jSignalRepositoryCreate:
    async def test_create_returns_signal_id(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "signal-123"}

        repo = Neo4jSignalRepository(driver)
        signal = make_signal()
        result = await repo.create(signal)

        assert result == "signal-123"
        session.run.assert_called_once()

    async def test_create_executes_create_query(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = {"id": "signal-123"}

        repo = Neo4jSignalRepository(driver)
        signal = make_signal()
        await repo.create(signal)

        call_args = session.run.call_args
        query = call_args[0][0]
        assert "CREATE" in query
        assert "Signal" in query


class TestNeo4jSignalRepositoryGetById:
    async def test_returns_signal_when_found(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        signal = make_signal()
        signal.id = "signal-123"
        session.run.return_value.single.return_value = make_signal_record(signal)

        repo = Neo4jSignalRepository(driver)
        result = await repo.get_by_id("signal-123")

        assert result is not None
        assert result.id == "signal-123"
        assert result.url == signal.url

    async def test_returns_none_when_not_found(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = None

        repo = Neo4jSignalRepository(driver)
        result = await repo.get_by_id("nonexistent")

        assert result is None


class TestNeo4jSignalRepositoryGetByUrl:
    async def test_returns_signal_when_found(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        signal = make_signal()
        signal.id = "signal-123"
        session.run.return_value.single.return_value = make_signal_record(signal)

        repo = Neo4jSignalRepository(driver)
        result = await repo.get_by_url(signal.url)

        assert result is not None
        assert result.url == signal.url


class TestNeo4jSignalRepositoryUpdateStatus:
    async def test_executes_update_query(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        await repo.update_status("signal-123", ProcessingStatus.STRUCTURED.value)

        session.run.assert_called_once()
        call_args = session.run.call_args
        query = call_args[0][0]
        assert "SET" in query
        assert "processing_status" in query


class TestNeo4jSignalRepositorySetFailureInfo:
    async def test_sets_failure_fields(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        await repo.set_failure_info("signal-123", "structuring", "Timeout")

        session.run.assert_called_once()
        call_args = session.run.call_args
        params = call_args[0][1]
        assert params["failure_stage"] == "structuring"
        assert params["failure_message"] == "Timeout"


class TestNeo4jSignalRepositorySaveCard:
    async def test_executes_set_card_query(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        card = SignalCard(
            title="Test Title",
            source_domain="example.com",
            source_url="https://example.com",
            topics=["ai"],
        )
        await repo.save_card("signal-123", card)

        session.run.assert_called_once()
        call_args = session.run.call_args
        query = call_args[0][0]
        assert "SET" in query
        assert "card" in query

    async def test_passes_card_as_json_string(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        card = SignalCard(
            title="Test Title",
            source_domain="example.com",
            source_url="https://example.com",
            topics=["ai"],
        )
        await repo.save_card("signal-123", card)

        call_args = session.run.call_args
        params = call_args[0][1]
        assert params["id"] == "signal-123"
        parsed = json.loads(params["card"])
        assert parsed["title"] == "Test Title"


class TestNeo4jSignalRepositorySaveEntityIds:
    async def test_executes_set_entity_ids_query(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        await repo.save_entity_ids("signal-123", ["ent-1", "ent-2"])

        session.run.assert_called_once()
        call_args = session.run.call_args
        query = call_args[0][0]
        assert "SET" in query
        assert "entity_ids" in query

    async def test_passes_entity_ids_as_json_string(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        await repo.save_entity_ids("signal-123", ["ent-1", "ent-2"])

        call_args = session.run.call_args
        params = call_args[0][1]
        assert params["id"] == "signal-123"
        parsed = json.loads(params["entity_ids"])
        assert parsed == ["ent-1", "ent-2"]

    async def test_handles_empty_entity_ids(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        await repo.save_entity_ids("signal-123", [])

        call_args = session.run.call_args
        params = call_args[0][1]
        parsed = json.loads(params["entity_ids"])
        assert parsed == []


class TestNeo4jSignalRepositoryFetchNextActionable:
    async def test_queries_with_order_by(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = None

        repo = Neo4jSignalRepository(driver)
        await repo.fetch_next_actionable()

        call_args = session.run.call_args
        query = call_args[0][0]
        assert "ORDER BY" in query

    async def test_returns_none_when_no_actionable_signals(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value.single.return_value = None

        repo = Neo4jSignalRepository(driver)
        result = await repo.fetch_next_actionable()

        assert result is None
