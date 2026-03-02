from __future__ import annotations

from neo4j import AsyncDriver, AsyncGraphDatabase

from src.config.settings import Neo4jSettings


def create_async_driver(settings: Neo4jSettings) -> AsyncDriver:
    return AsyncGraphDatabase.driver(
        settings.uri,
        auth=(settings.user, settings.password),
    )
