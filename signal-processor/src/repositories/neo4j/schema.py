from __future__ import annotations

import structlog
from neo4j import AsyncDriver

logger = structlog.get_logger()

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
    "CREATE CONSTRAINT community_id IF NOT EXISTS FOR (c:Community) REQUIRE c.id IS UNIQUE",
    "CREATE INDEX community_level IF NOT EXISTS FOR (c:Community) ON (c.level)",
    "CREATE INDEX entity_community_id IF NOT EXISTS FOR (e:Entity) ON (e.community_id)",
    "CREATE FULLTEXT INDEX signal_fulltext IF NOT EXISTS FOR (s:Signal) ON EACH [s.card_title, s.card_description, s.card_implications, s.card_topics, s.card_entity_names, s.card_relationships]",
    "CREATE INDEX signal_claimed_at IF NOT EXISTS FOR (s:Signal) ON (s.claimed_at)",
]


async def ensure_schema(driver: AsyncDriver) -> None:
    async with driver.session() as session:
        for statement in SCHEMA_STATEMENTS:
            await session.run(statement)
    logger.info("neo4j_schema_initialized", statement_count=len(SCHEMA_STATEMENTS))
