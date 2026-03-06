from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from tests.unit.repositories.conftest import make_mock_driver


def get_session(driver: MagicMock) -> AsyncMock:
    return driver.session.return_value.__aenter__.return_value


class TestEnsureSchemaConstraints:
    async def test_creates_signal_id_uniqueness_constraint(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "signal_id" in q and "Signal" in q and "s.id IS UNIQUE" in q]
        assert len(matching) == 1

    async def test_creates_signal_url_uniqueness_constraint(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "signal_url" in q and "s.url IS UNIQUE" in q]
        assert len(matching) == 1

    async def test_creates_entity_id_uniqueness_constraint(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "entity_id" in q and "Entity" in q and "e.id IS UNIQUE" in q]
        assert len(matching) == 1

    async def test_creates_dead_letter_id_uniqueness_constraint(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "dead_letter_id" in q and "DeadLetter" in q and "d.id IS UNIQUE" in q]
        assert len(matching) == 1


class TestEnsureSchemaIndexes:
    async def test_creates_signal_status_index(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "signal_status" in q and "s.processing_status" in q]
        assert len(matching) == 1

    async def test_creates_signal_fingerprint_index(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "signal_fingerprint" in q and "s.content_fingerprint" in q]
        assert len(matching) == 1

    async def test_creates_signal_extracted_at_index(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "signal_extracted_at" in q and "s.extracted_at" in q]
        assert len(matching) == 1

    async def test_creates_entity_name_index(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "entity_name" in q and "e.name" in q]
        assert len(matching) == 1


class TestEnsureSchemaVectorIndex:
    async def test_creates_entity_embedding_vector_index(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [
            q for q in queries
            if "entity_embedding" in q and "1536" in q and "cosine" in q
        ]
        assert len(matching) == 1


class TestEnsureSchemaCommunity:
    async def test_creates_community_id_uniqueness_constraint(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "community_id" in q and "Community" in q and "c.id IS UNIQUE" in q]
        assert len(matching) == 1

    async def test_creates_community_level_index(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "community_level" in q and "c.level" in q]
        assert len(matching) == 1

    async def test_creates_entity_community_id_index(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        matching = [q for q in queries if "entity_community_id" in q and "e.community_id" in q]
        assert len(matching) == 1


class TestEnsureSchemaIdempotent:
    async def test_all_statements_use_if_not_exists(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        queries = [c.args[0] for c in session.run.call_args_list]
        for query in queries:
            assert "IF NOT EXISTS" in query, f"Missing IF NOT EXISTS in: {query}"

    async def test_executes_each_statement_individually(self) -> None:
        from src.repositories.neo4j.schema import ensure_schema

        driver = make_mock_driver()
        session = get_session(driver)
        session.run.return_value = AsyncMock()

        await ensure_schema(driver)

        assert session.run.call_count >= 8
