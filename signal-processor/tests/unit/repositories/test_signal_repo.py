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


class TestNeo4jSignalRepositorySaveCardDenormalization:
    async def test_sets_denormalized_search_fields_alongside_card(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        card = SignalCard(
            title="AI in Healthcare",
            description="Artificial intelligence transforms medical diagnostics",
            implications="Faster diagnosis and reduced costs",
            source_domain="example.com",
            source_url="https://example.com",
            topics=["ai", "healthcare"],
        )
        await repo.save_card("signal-123", card)

        call_args = session.run.call_args
        query = call_args[0][0]
        params = call_args[0][1]
        assert "card_title" in query
        assert "card_description" in query
        assert "card_implications" in query
        assert "card_topics" in query
        assert params["card_title"] == "AI in Healthcare"
        assert params["card_description"] == "Artificial intelligence transforms medical diagnostics"
        assert params["card_implications"] == "Faster diagnosis and reduced costs"
        assert params["card_topics"] == "ai healthcare"

    async def test_sets_denormalized_fields_to_none_when_card_fields_absent(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        card = SignalCard(
            title="Minimal Card",
            source_domain="example.com",
            source_url="https://example.com",
        )
        await repo.save_card("signal-123", card)

        call_args = session.run.call_args
        params = call_args[0][1]
        assert params["card_title"] == "Minimal Card"
        assert params["card_description"] is None
        assert params["card_implications"] is None
        assert params["card_topics"] == ""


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

    async def test_sets_denormalized_entity_names_when_provided(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        await repo.save_entity_ids(
            "signal-123", ["ent-1"], entity_names=["OpenAI"]
        )

        call_args = session.run.call_args
        query = call_args[0][0]
        params = call_args[0][1]
        assert "card_entity_names" in query
        assert params["card_entity_names"] == "OpenAI"

    async def test_creates_mentions_edges_when_entity_names_provided(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        await repo.save_entity_ids(
            "signal-123",
            ["ent-1", "ent-2"],
            entity_names=["OpenAI", "GPT-4"],
        )

        call_args = session.run.call_args
        query = call_args[0][0]
        params = call_args[0][1]
        assert "MENTIONS" in query
        assert params["entity_id_list"] == ["ent-1", "ent-2"]
        assert params["card_entity_names"] == "OpenAI GPT-4"

    async def test_does_not_set_entity_names_when_not_provided(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        await repo.save_entity_ids("signal-123", ["ent-1"])

        call_args = session.run.call_args
        query = call_args[0][0]
        assert "card_entity_names" not in query


class TestNeo4jSignalRepositorySaveRelationshipText:
    async def test_sets_card_relationships_field(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)

        repo = Neo4jSignalRepository(driver)
        await repo.save_relationship_text(
            "signal-123", "OpenAI CREATED GPT-5, Sam Altman LEADS OpenAI"
        )

        session.run.assert_called_once()
        call_args = session.run.call_args
        query = call_args[0][0]
        params = call_args[0][1]
        assert "card_relationships" in query
        assert params["text"] == "OpenAI CREATED GPT-5, Sam Altman LEADS OpenAI"
        assert params["id"] == "signal-123"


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


class TestSignalSearch:
    async def test_search_returns_matching_signals_by_title(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal = make_signal({
            "url": "https://example.com/1",
            "card": SignalCard(
                title="Blockchain Revolution",
                source_domain="example.com",
                source_url="https://example.com/1",
            ),
        })
        await repo.create(signal)

        result = await repo.search("Blockchain")

        assert len(result.items) == 1
        assert result.items[0].card.title == "Blockchain Revolution"

    async def test_search_returns_matching_signals_by_description(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal = make_signal({
            "url": "https://example.com/1",
            "card": SignalCard(
                title="Tech Update",
                description="Quantum computing advances in 2026",
                source_domain="example.com",
                source_url="https://example.com/1",
            ),
        })
        await repo.create(signal)

        result = await repo.search("quantum computing")

        assert len(result.items) == 1

    async def test_search_returns_matching_signals_by_implications(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal = make_signal({
            "url": "https://example.com/1",
            "card": SignalCard(
                title="AI News",
                implications="Major impact on healthcare diagnostics",
                source_domain="example.com",
                source_url="https://example.com/1",
            ),
        })
        await repo.create(signal)

        result = await repo.search("healthcare diagnostics")

        assert len(result.items) == 1

    async def test_search_returns_matching_signals_by_topics(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal = make_signal({
            "url": "https://example.com/1",
            "card": SignalCard(
                title="Update",
                topics=["artificial-intelligence", "robotics"],
                source_domain="example.com",
                source_url="https://example.com/1",
            ),
        })
        await repo.create(signal)

        result = await repo.search("robotics")

        assert len(result.items) == 1

    async def test_search_returns_matching_signals_by_entity_names(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal = make_signal({"url": "https://example.com/1", "card": SignalCard(
            title="Update",
            source_domain="example.com",
            source_url="https://example.com/1",
        )})
        signal_id = await repo.create(signal)
        await repo.save_entity_ids(signal_id, ["ent-1"], entity_names=["OpenAI"])

        result = await repo.search("OpenAI")

        assert len(result.items) == 1

    async def test_search_returns_matching_signals_by_relationship_text(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal = make_signal({"url": "https://example.com/1", "card": SignalCard(
            title="Update",
            source_domain="example.com",
            source_url="https://example.com/1",
        )})
        signal_id = await repo.create(signal)
        await repo.save_relationship_text(signal_id, "OpenAI CREATED GPT-5")

        result = await repo.search("CREATED")

        assert len(result.items) == 1

    async def test_search_returns_empty_when_no_match(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal = make_signal({"url": "https://example.com/1", "card": SignalCard(
            title="AI Update",
            source_domain="example.com",
            source_url="https://example.com/1",
        )})
        await repo.create(signal)

        result = await repo.search("blockchain")

        assert len(result.items) == 0
        assert result.total == 0

    async def test_search_skips_signals_without_cards(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        await repo.create(make_signal({"url": "https://example.com/1"}))

        result = await repo.search("test")

        assert len(result.items) == 0

    async def test_search_respects_pagination_limit(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        for i in range(5):
            await repo.create(make_signal({
                "url": f"https://example.com/{i}",
                "card": SignalCard(
                    title="AI Update",
                    source_domain="example.com",
                    source_url=f"https://example.com/{i}",
                ),
            }))

        result = await repo.search("AI", limit=2)

        assert len(result.items) == 2
        assert result.total == 5

    async def test_search_respects_pagination_offset(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        for i in range(5):
            await repo.create(make_signal({
                "url": f"https://example.com/{i}",
                "card": SignalCard(
                    title="AI Update",
                    source_domain="example.com",
                    source_url=f"https://example.com/{i}",
                ),
            }))

        result = await repo.search("AI", limit=2, offset=3)

        assert len(result.items) == 2
        assert result.total == 5

    async def test_search_is_case_insensitive(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal = make_signal({
            "url": "https://example.com/1",
            "card": SignalCard(
                title="BLOCKCHAIN Revolution",
                source_domain="example.com",
                source_url="https://example.com/1",
            ),
        })
        await repo.create(signal)

        result = await repo.search("blockchain")

        assert len(result.items) == 1


class TestFindRelatedSignals:
    async def test_returns_signals_sharing_entities(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal_a = make_signal({
            "url": "https://example.com/a",
            "entity_ids": ["e1", "e2"],
            "card": SignalCard(title="A", source_domain="a.com", source_url="https://a.com"),
        })
        signal_b = make_signal({
            "url": "https://example.com/b",
            "entity_ids": ["e2", "e3"],
            "card": SignalCard(title="B", source_domain="b.com", source_url="https://b.com"),
        })
        id_a = await repo.create(signal_a)
        await repo.create(signal_b)

        result = await repo.find_related_signals(id_a)

        assert len(result) == 1
        assert result[0].url == "https://example.com/b"

    async def test_excludes_the_source_signal(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal_a = make_signal({
            "url": "https://example.com/a",
            "entity_ids": ["e1"],
            "card": SignalCard(title="A", source_domain="a.com", source_url="https://a.com"),
        })
        id_a = await repo.create(signal_a)

        result = await repo.find_related_signals(id_a)

        assert len(result) == 0

    async def test_returns_empty_when_no_shared_entities(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal_a = make_signal({
            "url": "https://example.com/a",
            "entity_ids": ["e1"],
        })
        signal_b = make_signal({
            "url": "https://example.com/b",
            "entity_ids": ["e2"],
        })
        id_a = await repo.create(signal_a)
        await repo.create(signal_b)

        result = await repo.find_related_signals(id_a)

        assert len(result) == 0

    async def test_returns_empty_for_nonexistent_signal(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()

        result = await repo.find_related_signals("nonexistent")

        assert len(result) == 0

    async def test_respects_limit(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal_a = make_signal({
            "url": "https://example.com/a",
            "entity_ids": ["e1"],
        })
        id_a = await repo.create(signal_a)
        for i in range(5):
            await repo.create(make_signal({
                "url": f"https://example.com/{i}",
                "entity_ids": ["e1"],
            }))

        result = await repo.find_related_signals(id_a, limit=2)

        assert len(result) == 2

    async def test_orders_by_shared_entity_count(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal_a = make_signal({
            "url": "https://example.com/a",
            "entity_ids": ["e1", "e2", "e3"],
        })
        signal_few = make_signal({
            "url": "https://example.com/few",
            "entity_ids": ["e1"],
        })
        signal_many = make_signal({
            "url": "https://example.com/many",
            "entity_ids": ["e1", "e2", "e3"],
        })
        id_a = await repo.create(signal_a)
        await repo.create(signal_few)
        await repo.create(signal_many)

        result = await repo.find_related_signals(id_a)

        assert result[0].url == "https://example.com/many"
        assert result[1].url == "https://example.com/few"


class TestFindSignalsByEntity:
    async def test_returns_signals_containing_entity_id(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal = make_signal({
            "url": "https://example.com/1",
            "entity_ids": ["e1", "e2"],
        })
        await repo.create(signal)
        await repo.create(make_signal({
            "url": "https://example.com/2",
            "entity_ids": ["e3"],
        }))

        result = await repo.find_signals_by_entity("e1")

        assert len(result.items) == 1
        assert result.items[0].url == "https://example.com/1"

    async def test_returns_empty_when_no_signals_mention_entity(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        await repo.create(make_signal({
            "url": "https://example.com/1",
            "entity_ids": ["e1"],
        }))

        result = await repo.find_signals_by_entity("e99")

        assert len(result.items) == 0
        assert result.total == 0

    async def test_respects_pagination(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        for i in range(5):
            await repo.create(make_signal({
                "url": f"https://example.com/{i}",
                "entity_ids": ["e1"],
            }))

        result = await repo.find_signals_by_entity("e1", limit=2, offset=1)

        assert len(result.items) == 2
        assert result.total == 5

    async def test_returns_correct_total(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        for i in range(3):
            await repo.create(make_signal({
                "url": f"https://example.com/{i}",
                "entity_ids": ["e1"],
            }))

        result = await repo.find_signals_by_entity("e1", limit=1)

        assert result.total == 3
        assert len(result.items) == 1


class TestNeo4jSignalRepositorySearch:
    async def test_search_uses_fulltext_query(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        count_result = AsyncMock()
        count_result.single.return_value = {"total": 1}
        data_result = make_async_result([
            {"s": make_signal_record(make_signal())["s"], "score": 2.5},
        ])
        session.run.side_effect = [count_result, data_result]

        repo = Neo4jSignalRepository(driver)
        result = await repo.search("artificial intelligence")

        calls = session.run.call_args_list
        count_query = calls[0][0][0]
        data_query = calls[1][0][0]
        assert "fulltext.queryNodes" in count_query
        assert "signal_fulltext" in count_query
        assert "fulltext.queryNodes" in data_query
        assert result.total == 1
        assert len(result.items) == 1

    async def test_search_passes_limit_and_offset(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        count_result = AsyncMock()
        count_result.single.return_value = {"total": 0}
        data_result = make_async_result([])
        session.run.side_effect = [count_result, data_result]

        repo = Neo4jSignalRepository(driver)
        await repo.search("test", limit=5, offset=10)

        data_call_params = session.run.call_args_list[1][0][1]
        assert data_call_params["limit"] == 5
        assert data_call_params["offset"] == 10

    async def test_search_returns_paginated_result(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        count_result = AsyncMock()
        count_result.single.return_value = {"total": 42}
        data_result = make_async_result([])
        session.run.side_effect = [count_result, data_result]

        repo = Neo4jSignalRepository(driver)
        result = await repo.search("test", limit=10, offset=5)

        assert result.total == 42
        assert result.limit == 10
        assert result.offset == 5


class TestNeo4jSignalRepositoryFindRelatedSignals:
    async def test_uses_mentions_edges_for_traversal(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = make_async_result([])

        repo = Neo4jSignalRepository(driver)
        await repo.find_related_signals("signal-123")

        call_args = session.run.call_args
        query = call_args[0][0]
        assert "MENTIONS" in query

    async def test_passes_signal_id_and_limit(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = make_async_result([])

        repo = Neo4jSignalRepository(driver)
        await repo.find_related_signals("signal-123", limit=5)

        call_args = session.run.call_args
        params = call_args[0][1]
        assert params["signal_id"] == "signal-123"
        assert params["limit"] == 5

    async def test_returns_signal_list(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        signal = make_signal()
        signal.id = "related-1"
        record = make_signal_record(signal)
        session.run.return_value = make_async_result([
            {"related": record["s"], "shared_count": 2},
        ])

        repo = Neo4jSignalRepository(driver)
        result = await repo.find_related_signals("signal-123")

        assert len(result) == 1
        assert result[0].id == "related-1"


class TestNeo4jSignalRepositoryFindSignalsByEntity:
    async def test_uses_mentions_edges(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        count_result = AsyncMock()
        count_result.single.return_value = {"total": 0}
        data_result = make_async_result([])
        session.run.side_effect = [count_result, data_result]

        repo = Neo4jSignalRepository(driver)
        await repo.find_signals_by_entity("ent-1")

        calls = session.run.call_args_list
        count_query = calls[0][0][0]
        data_query = calls[1][0][0]
        assert "MENTIONS" in count_query
        assert "MENTIONS" in data_query
        assert calls[0][0][1]["entity_id"] == "ent-1"

    async def test_returns_paginated_result(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        count_result = AsyncMock()
        count_result.single.return_value = {"total": 15}
        signal = make_signal()
        signal.id = "sig-1"
        record = make_signal_record(signal)
        data_result = make_async_result([{"s": record["s"]}])
        session.run.side_effect = [count_result, data_result]

        repo = Neo4jSignalRepository(driver)
        result = await repo.find_signals_by_entity("ent-1", limit=10, offset=5)

        assert result.total == 15
        assert result.limit == 10
        assert result.offset == 5
        assert len(result.items) == 1


class TestGetByIds:
    async def test_returns_signals_matching_ids(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        id1 = await repo.create(make_signal({"url": "https://example.com/1"}))
        id2 = await repo.create(make_signal({"url": "https://example.com/2"}))
        await repo.create(make_signal({"url": "https://example.com/3"}))

        result = await repo.get_by_ids([id1, id2])

        assert len(result) == 2
        urls = {s.url for s in result}
        assert urls == {"https://example.com/1", "https://example.com/2"}

    async def test_skips_nonexistent_ids(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        id1 = await repo.create(make_signal({"url": "https://example.com/1"}))

        result = await repo.get_by_ids([id1, "nonexistent"])

        assert len(result) == 1
        assert result[0].url == "https://example.com/1"

    async def test_returns_empty_list_for_empty_input(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()

        result = await repo.get_by_ids([])

        assert result == []

    async def test_neo4j_uses_where_in_clause(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = make_async_result([
            {"s": make_signal_record(make_signal())["s"]},
        ])

        repo = Neo4jSignalRepository(driver)
        result = await repo.get_by_ids(["sig-1", "sig-2"])

        session.run.assert_called_once()
        call_args = session.run.call_args
        query = call_args[0][0]
        params = call_args[0][1]
        assert "IN $ids" in query
        assert params["ids"] == ["sig-1", "sig-2"]
        assert len(result) == 1


class TestClaimById:
    async def test_claims_actionable_signal_and_transitions_to_in_progress(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal_id = await repo.create(make_signal({
            "processing_status": ProcessingStatus.PENDING,
        }))

        claimed = await repo.claim_by_id(signal_id, "test-worker")

        assert claimed is not None
        assert claimed.processing_status == ProcessingStatus.EXTRACTING
        assert claimed.claimed_by == "test-worker"
        assert claimed.claimed_at is not None

    async def test_returns_none_for_already_claimed_signal(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal_id = await repo.create(make_signal({
            "processing_status": ProcessingStatus.PENDING,
        }))

        first = await repo.claim_by_id(signal_id, "worker-1")
        assert first is not None

        second = await repo.claim_by_id(signal_id, "worker-2")
        assert second is None

    async def test_returns_none_for_non_actionable_status(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()
        signal_id = await repo.create(make_signal({
            "processing_status": ProcessingStatus.FAILED,
        }))

        result = await repo.claim_by_id(signal_id, "test-worker")
        assert result is None

    async def test_returns_none_for_nonexistent_signal(self) -> None:
        from tests.conftest import InMemorySignalRepository

        repo = InMemorySignalRepository()

        result = await repo.claim_by_id("nonexistent-id", "test-worker")
        assert result is None

    async def test_each_actionable_status_transitions_correctly(self) -> None:
        from tests.conftest import InMemorySignalRepository
        from src.worker.dispatcher import STATUS_TO_IN_PROGRESS

        for actionable_status, expected_in_progress in STATUS_TO_IN_PROGRESS.items():
            repo = InMemorySignalRepository()
            signal_id = await repo.create(make_signal({
                "processing_status": actionable_status,
            }))

            claimed = await repo.claim_by_id(signal_id, "test-worker")

            assert claimed is not None, f"Failed to claim {actionable_status.value}"
            assert claimed.processing_status == expected_in_progress

    async def test_neo4j_claim_by_id_uses_where_guard(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.tx.run.return_value.single.return_value = None

        repo = Neo4jSignalRepository(driver)
        result = await repo.claim_by_id("sig-123", "test-worker")

        assert result is None
        call_args = session.tx.run.call_args
        query = call_args[0][0]
        params = call_args[0][1]
        assert "s.id = $signal_id" in query
        assert "s.processing_status IN $actionable_statuses" in query
        assert params["signal_id"] == "sig-123"
        assert params["worker_id"] == "test-worker"

    async def test_neo4j_claim_by_id_case_has_else_clause(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.tx.run.return_value.single.return_value = None

        repo = Neo4jSignalRepository(driver)
        await repo.claim_by_id("sig-123", "test-worker")

        query = session.tx.run.call_args[0][0]
        assert "ELSE s.processing_status" in query

    async def test_neo4j_claim_next_actionable_case_has_else_clause(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        session.tx.run.return_value.single.return_value = None

        repo = Neo4jSignalRepository(driver)
        await repo.claim_next_actionable("test-worker")

        query = session.tx.run.call_args[0][0]
        assert "ELSE s.processing_status" in query

    async def test_neo4j_claim_next_actionable_batch_case_has_else_clause(self) -> None:
        driver = make_mock_driver()
        session = get_session(driver)
        result_mock = session.tx.run.return_value

        async def _empty_aiter() -> AsyncIterator:  # type: ignore[type-arg]
            return
            yield  # noqa: RET504

        result_mock.__aiter__ = lambda self: _empty_aiter()

        repo = Neo4jSignalRepository(driver)
        await repo.claim_next_actionable_batch("test-worker", 5)

        query = session.tx.run.call_args[0][0]
        assert "ELSE s.processing_status" in query
