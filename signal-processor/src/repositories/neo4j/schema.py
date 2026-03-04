from __future__ import annotations

import logging

from neo4j import AsyncDriver

logger = logging.getLogger(__name__)

SCHEMA_STATEMENTS = [
    "CREATE CONSTRAINT signal_id IF NOT EXISTS FOR (s:Signal) REQUIRE s.id IS UNIQUE",
    "CREATE CONSTRAINT signal_url IF NOT EXISTS FOR (s:Signal) REQUIRE s.url IS UNIQUE",
    "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE",
    "CREATE CONSTRAINT dead_letter_id IF NOT EXISTS FOR (d:DeadLetter) REQUIRE d.id IS UNIQUE",
    "CREATE INDEX signal_status IF NOT EXISTS FOR (s:Signal) ON (s.processing_status)",
    "CREATE INDEX signal_fingerprint IF NOT EXISTS FOR (s:Signal) ON (s.content_fingerprint)",
    "CREATE INDEX signal_extracted_at IF NOT EXISTS FOR (s:Signal) ON (s.extracted_at)",
    "CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.name)",
    "CREATE VECTOR INDEX entity_embedding IF NOT EXISTS FOR (e:Entity) ON (e.embedding) OPTIONS {indexConfig: {`vector.dimensions`: 1536, `vector.similarity_function`: 'cosine'}}",
]


async def ensure_schema(driver: AsyncDriver) -> None:
    async with driver.session() as session:
        for statement in SCHEMA_STATEMENTS:
            await session.run(statement)
    logger.info("Neo4j schema initialized (%d statements)", len(SCHEMA_STATEMENTS))
