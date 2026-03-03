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


def make_async_result(records: list[dict]) -> AsyncMock:
    mock_result = AsyncMock()

    async def _aiter() -> None:
        for r in records:
            yield r

    mock_result.__aiter__ = lambda self: _aiter()
    return mock_result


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


class TestCountByStatus:
    async def test_empty_repo_returns_empty_dict(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        result = await repo.count_by_status()

        assert result == {}

    async def test_counts_signals_by_status(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        await repo.create(make_signal({"processing_status": ProcessingStatus.PENDING, "url": "https://example.com/1"}))
        await repo.create(make_signal({"processing_status": ProcessingStatus.PENDING, "url": "https://example.com/2"}))
        await repo.create(make_signal({"processing_status": ProcessingStatus.FAILED, "url": "https://example.com/3"}))

        result = await repo.count_by_status()

        assert result == {"pending": 2, "failed": 1}

    async def test_neo4j_executes_count_query(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = make_async_result([
            {"status": "pending", "count": 5},
            {"status": "failed", "count": 2},
        ])

        repo = Neo4jSignalRepository(driver)
        result = await repo.count_by_status()

        assert result == {"pending": 5, "failed": 2}
        call_args = session.run.call_args
        query = call_args[0][0]
        assert "count" in query.lower()
        assert "processing_status" in query


class TestFetchNextActionableBatch:
    async def test_empty_repo_returns_empty_list(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        result = await repo.fetch_next_actionable_batch(5)

        assert result == []

    async def test_returns_up_to_limit_actionable_signals(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        for i in range(5):
            await repo.create(make_signal({
                "processing_status": ProcessingStatus.PENDING,
                "url": f"https://example.com/{i}",
            }))

        result = await repo.fetch_next_actionable_batch(3)

        assert len(result) == 3
        for s in result:
            assert s.processing_status == ProcessingStatus.PENDING

    async def test_excludes_non_actionable_signals(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        await repo.create(make_signal({"processing_status": ProcessingStatus.PENDING, "url": "https://example.com/1"}))
        await repo.create(make_signal({"processing_status": ProcessingStatus.FAILED, "url": "https://example.com/2"}))
        await repo.create(make_signal({"processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED, "url": "https://example.com/3"}))

        result = await repo.fetch_next_actionable_batch(10)

        assert len(result) == 1
        assert result[0].processing_status == ProcessingStatus.PENDING

    async def test_neo4j_passes_limit_param(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = make_async_result([])

        repo = Neo4jSignalRepository(driver)
        await repo.fetch_next_actionable_batch(7)

        call_args = session.run.call_args
        query = call_args[0][0]
        params = call_args[0][1]
        assert "LIMIT" in query
        assert params["limit"] == 7


class TestCreateBatch:
    async def test_creates_multiple_signals_returns_ids(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signals = [
            make_signal({"url": "https://example.com/batch-1"}),
            make_signal({"url": "https://example.com/batch-2"}),
        ]

        ids = await repo.create_batch(signals)

        assert len(ids) == 2
        for signal_id in ids:
            assert isinstance(signal_id, str)

    async def test_created_signals_are_retrievable(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signals = [
            make_signal({"url": "https://example.com/batch-1"}),
            make_signal({"url": "https://example.com/batch-2"}),
        ]

        await repo.create_batch(signals)

        s1 = await repo.get_by_url("https://example.com/batch-1")
        s2 = await repo.get_by_url("https://example.com/batch-2")
        assert s1 is not None
        assert s2 is not None

    async def test_neo4j_uses_unwind_for_bulk_insert(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = make_async_result([
            {"id": "id-1"}, {"id": "id-2"},
        ])

        repo = Neo4jSignalRepository(driver)
        signals = [
            make_signal({"url": "https://example.com/batch-1"}),
            make_signal({"url": "https://example.com/batch-2"}),
        ]
        ids = await repo.create_batch(signals)

        assert ids == ["id-1", "id-2"]
        call_args = session.run.call_args
        query = call_args[0][0]
        assert "UNWIND" in query
        assert "CREATE" in query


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
