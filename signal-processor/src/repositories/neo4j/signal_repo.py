from __future__ import annotations

import json
from datetime import datetime
from uuid import uuid4

from neo4j import AsyncDriver, AsyncManagedTransaction, Record

from src.models.signal import (
    ACTIONABLE_STATUSES,
    IN_PROGRESS_STATUSES,
    ProcessingStatus,
    Signal,
    SignalCard,
)
from src.repositories.protocols import PaginatedResult, SignalFilters


class Neo4jSignalRepository:
    def __init__(self, driver: AsyncDriver) -> None:
        self._driver = driver

    async def create(self, signal: Signal) -> str:
        signal_id = str(uuid4())
        card_json = signal.card.model_dump_json() if signal.card else None

        query = """
        CREATE (s:Signal {
            id: $id,
            url: $url,
            domain: $domain,
            raw_markdown: $raw_markdown,
            raw_word_count: $raw_word_count,
            raw_token_count: $raw_token_count,
            content_fingerprint: $content_fingerprint,
            source_type: $source_type,
            processing_status: $processing_status,
            failure_stage: $failure_stage,
            failure_message: $failure_message,
            alternate_urls: $alternate_urls,
            entity_ids: $entity_ids,
            hero_image_url: $hero_image_url,
            author: $author,
            card: $card,
            extracted_at: $extracted_at,
            structured_at: $structured_at,
            completed_at: $completed_at,
            claimed_by: $claimed_by,
            claimed_at: $claimed_at
        })
        RETURN s.id AS id
        """
        params = {
            "id": signal_id,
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
            "hero_image_url": signal.hero_image_url,
            "author": signal.author,
            "card": card_json,
            "extracted_at": signal.extracted_at.isoformat(),
            "structured_at": signal.structured_at.isoformat() if signal.structured_at else None,
            "completed_at": signal.completed_at.isoformat() if signal.completed_at else None,
            "claimed_by": signal.claimed_by,
            "claimed_at": signal.claimed_at.isoformat() if signal.claimed_at else None,
        }

        async with self._driver.session() as session:
            result = await session.run(query, params)
            record = await result.single()
            return record["id"]

    async def get_by_id(self, signal_id: str) -> Signal | None:
        query = "MATCH (s:Signal {id: $id}) RETURN s"
        async with self._driver.session() as session:
            result = await session.run(query, {"id": signal_id})
            record = await result.single()
            if record is None:
                return None
            return self._record_to_signal(record["s"])

    async def get_by_ids(self, signal_ids: list[str]) -> list[Signal]:
        if not signal_ids:
            return []
        query = "MATCH (s:Signal) WHERE s.id IN $ids RETURN s"
        async with self._driver.session() as session:
            result = await session.run(query, {"ids": signal_ids})
            signals = []
            async for record in result:
                signals.append(self._record_to_signal(record["s"]))
            return signals

    async def get_by_url(self, url: str) -> Signal | None:
        query = "MATCH (s:Signal {url: $url}) RETURN s"
        async with self._driver.session() as session:
            result = await session.run(query, {"url": url})
            record = await result.single()
            if record is None:
                return None
            return self._record_to_signal(record["s"])

    async def get_by_content_fingerprint(
        self, fingerprint: str
    ) -> Signal | None:
        query = "MATCH (s:Signal {content_fingerprint: $fp}) RETURN s"
        async with self._driver.session() as session:
            result = await session.run(query, {"fp": fingerprint})
            record = await result.single()
            if record is None:
                return None
            return self._record_to_signal(record["s"])

    async def update_status(
        self, signal_id: str, status: str
    ) -> None:
        query = "MATCH (s:Signal {id: $id}) SET s.processing_status = $status"
        async with self._driver.session() as session:
            await session.run(query, {"id": signal_id, "status": status})

    async def save_card(
        self, signal_id: str, card: SignalCard
    ) -> None:
        query = """
        MATCH (s:Signal {id: $id})
        SET s.card = $card,
            s.card_title = $card_title,
            s.card_description = $card_description,
            s.card_implications = $card_implications,
            s.card_topics = $card_topics
        """
        async with self._driver.session() as session:
            await session.run(query, {
                "id": signal_id,
                "card": card.model_dump_json(),
                "card_title": card.title,
                "card_description": card.description,
                "card_implications": card.implications,
                "card_topics": " ".join(card.topics) if card.topics else "",
            })

    async def save_content(
        self,
        signal_id: str,
        raw_markdown: str,
        raw_word_count: int,
        raw_token_count: int,
        hero_image_url: str | None = None,
        author: str | None = None,
    ) -> None:
        query = """
        MATCH (s:Signal {id: $id})
        SET s.raw_markdown = $raw_markdown,
            s.raw_word_count = $raw_word_count,
            s.raw_token_count = $raw_token_count,
            s.hero_image_url = $hero_image_url,
            s.author = $author
        """
        async with self._driver.session() as session:
            await session.run(query, {
                "id": signal_id,
                "raw_markdown": raw_markdown,
                "raw_word_count": raw_word_count,
                "raw_token_count": raw_token_count,
                "hero_image_url": hero_image_url,
                "author": author,
            })

    async def save_entity_ids(
        self, signal_id: str, entity_ids: list[str],
        entity_names: list[str] | None = None,
    ) -> None:
        if entity_names is not None:
            query = """
            MATCH (s:Signal {id: $id})
            SET s.entity_ids = $entity_ids,
                s.card_entity_names = $card_entity_names
            WITH s
            OPTIONAL MATCH (s)-[old:MENTIONS]->()
            DELETE old
            WITH s
            UNWIND $entity_id_list AS eid
            MATCH (e:Entity {id: eid})
            MERGE (s)-[:MENTIONS]->(e)
            """
            params = {
                "id": signal_id,
                "entity_ids": json.dumps(entity_ids),
                "card_entity_names": " ".join(entity_names),
                "entity_id_list": entity_ids,
            }
        else:
            query = "MATCH (s:Signal {id: $id}) SET s.entity_ids = $entity_ids"
            params = {"id": signal_id, "entity_ids": json.dumps(entity_ids)}
        async with self._driver.session() as session:
            await session.run(query, params)

    async def save_relationship_text(
        self, signal_id: str, text: str,
    ) -> None:
        query = "MATCH (s:Signal {id: $id}) SET s.card_relationships = $text"
        async with self._driver.session() as session:
            await session.run(query, {"id": signal_id, "text": text})

    async def reset_for_retry(
        self, signal_id: str, target_status: str
    ) -> None:
        query = """
        MATCH (s:Signal {id: $id})
        SET s.processing_status = $status,
            s.failure_stage = null,
            s.failure_message = null
        """
        async with self._driver.session() as session:
            await session.run(query, {"id": signal_id, "status": target_status})

    async def set_failure_info(
        self,
        signal_id: str,
        failure_stage: str,
        failure_message: str,
    ) -> None:
        query = """
        MATCH (s:Signal {id: $id})
        SET s.failure_stage = $failure_stage,
            s.failure_message = $failure_message
        """
        async with self._driver.session() as session:
            await session.run(query, {
                "id": signal_id,
                "failure_stage": failure_stage,
                "failure_message": failure_message,
            })

    async def list_signals(
        self, filters: SignalFilters
    ) -> PaginatedResult:
        conditions = []
        params: dict = {}

        if filters.status:
            conditions.append("s.processing_status = $status")
            params["status"] = filters.status

        if filters.topic:
            conditions.append(
                "s.card_topics IS NOT NULL AND $topic IN split(s.card_topics, ' ')"
            )
            params["topic"] = filters.topic

        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
        count_query = f"MATCH (s:Signal) {where_clause} RETURN count(s) AS total"
        data_query = f"""
        MATCH (s:Signal) {where_clause}
        RETURN s
        ORDER BY s.extracted_at DESC
        SKIP $offset LIMIT $limit
        """
        params["offset"] = filters.offset
        params["limit"] = filters.limit

        async with self._driver.session() as session:
            count_result = await session.run(count_query, params)
            count_record = await count_result.single()
            total = count_record["total"]

            data_result = await session.run(data_query, params)
            signals = []
            async for record in data_result:
                signals.append(self._record_to_signal(record["s"]))

            return PaginatedResult(
                items=signals,
                total=total,
                limit=filters.limit,
                offset=filters.offset,
            )

    async def count_by_status(self) -> dict[str, int]:
        query = """
        MATCH (s:Signal)
        RETURN s.processing_status AS status, count(s) AS count
        """
        async with self._driver.session() as session:
            result = await session.run(query)
            counts: dict[str, int] = {}
            async for record in result:
                counts[record["status"]] = record["count"]
            return counts

    async def claim_next_actionable(
        self, worker_id: str,
    ) -> Signal | None:
        statuses = [s.value for s in ACTIONABLE_STATUSES]
        query = """
        MATCH (s:Signal)
        WHERE s.processing_status IN $statuses
        WITH s
        ORDER BY s.extracted_at ASC
        LIMIT 1
        SET s.processing_status = CASE s.processing_status
            WHEN 'pending' THEN 'extracting'
            WHEN 'extracted' THEN 'structuring'
            WHEN 'structured' THEN 'entity_extracting'
            WHEN 'entities_resolved' THEN 'graph_linking'
            WHEN 'graph_linked' THEN 'implications_enriching'
            WHEN 'implications_enriched' THEN 'image_generating'
            ELSE s.processing_status
            END,
            s.claimed_by = $worker_id,
            s.claimed_at = datetime()
        RETURN s
        """
        params = {"statuses": statuses, "worker_id": worker_id}

        async def _claim(tx: AsyncManagedTransaction) -> Record | None:
            result = await tx.run(query, params)
            return await result.single()

        async with self._driver.session() as session:
            record = await session.execute_write(_claim)
            if record is None:
                return None
            return self._record_to_signal(record["s"])

    async def claim_by_id(
        self, signal_id: str, worker_id: str,
    ) -> Signal | None:
        statuses = [s.value for s in ACTIONABLE_STATUSES]
        query = """
        MATCH (s:Signal)
        WHERE s.id = $signal_id
          AND s.processing_status IN $actionable_statuses
        SET s.processing_status = CASE s.processing_status
            WHEN 'pending' THEN 'extracting'
            WHEN 'extracted' THEN 'structuring'
            WHEN 'structured' THEN 'entity_extracting'
            WHEN 'entities_resolved' THEN 'graph_linking'
            WHEN 'graph_linked' THEN 'implications_enriching'
            WHEN 'implications_enriched' THEN 'image_generating'
            ELSE s.processing_status
            END,
            s.claimed_by = $worker_id,
            s.claimed_at = datetime()
        RETURN s
        """
        params = {
            "signal_id": signal_id,
            "actionable_statuses": statuses,
            "worker_id": worker_id,
        }

        async def _claim(tx: AsyncManagedTransaction) -> Record | None:
            result = await tx.run(query, params)
            return await result.single()

        async with self._driver.session() as session:
            record = await session.execute_write(_claim)
            if record is None:
                return None
            return self._record_to_signal(record["s"])

    async def claim_next_actionable_batch(
        self, worker_id: str, limit: int,
    ) -> list[Signal]:
        statuses = [s.value for s in ACTIONABLE_STATUSES]
        query = """
        MATCH (s:Signal)
        WHERE s.processing_status IN $statuses
        WITH s
        ORDER BY s.extracted_at ASC
        LIMIT $limit
        SET s.processing_status = CASE s.processing_status
            WHEN 'pending' THEN 'extracting'
            WHEN 'extracted' THEN 'structuring'
            WHEN 'structured' THEN 'entity_extracting'
            WHEN 'entities_resolved' THEN 'graph_linking'
            WHEN 'graph_linked' THEN 'implications_enriching'
            WHEN 'implications_enriched' THEN 'image_generating'
            ELSE s.processing_status
            END,
            s.claimed_by = $worker_id,
            s.claimed_at = datetime()
        RETURN s
        """
        params = {
            "statuses": statuses,
            "worker_id": worker_id,
            "limit": limit,
        }

        async def _claim(tx: AsyncManagedTransaction) -> list[Record]:
            result = await tx.run(query, params)
            return [record async for record in result]

        async with self._driver.session() as session:
            records = await session.execute_write(_claim)
            return [self._record_to_signal(r["s"]) for r in records]

    async def compare_and_swap_status(
        self, signal_id: str, expected_status: str, new_status: str,
    ) -> bool:
        query = """
        MATCH (s:Signal {id: $id})
        WHERE s.processing_status = $expected_status
        SET s.processing_status = $new_status
        RETURN count(s) AS updated
        """
        async with self._driver.session() as session:
            result = await session.run(query, {
                "id": signal_id,
                "expected_status": expected_status,
                "new_status": new_status,
            })
            record = await result.single()
            return record["updated"] > 0

    async def recover_stuck_signals(
        self, ttl_minutes: int,
    ) -> int:
        in_progress = [s.value for s in IN_PROGRESS_STATUSES]
        query = """
        MATCH (s:Signal)
        WHERE s.processing_status IN $in_progress_statuses
          AND s.claimed_at IS NOT NULL
          AND s.claimed_at < datetime() - duration({minutes: $ttl_minutes})
        SET s.processing_status = CASE s.processing_status
            WHEN 'extracting' THEN 'pending'
            WHEN 'structuring' THEN 'extracted'
            WHEN 'entity_extracting' THEN 'structured'
            WHEN 'graph_linking' THEN 'entities_resolved'
            WHEN 'implications_enriching' THEN 'graph_linked'
            WHEN 'image_generating' THEN 'implications_enriched'
            END,
            s.claimed_by = null,
            s.claimed_at = null
        RETURN count(s) AS recovered
        """
        async with self._driver.session() as session:
            result = await session.run(query, {
                "in_progress_statuses": in_progress,
                "ttl_minutes": ttl_minutes,
            })
            record = await result.single()
            return record["recovered"]

    async def create_batch(
        self, signals: list[Signal],
    ) -> list[str]:
        signal_data = []
        for signal in signals:
            signal_id = str(uuid4())
            signal.id = signal_id
            card_json = signal.card.model_dump_json() if signal.card else None
            signal_data.append({
                "id": signal_id,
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
                "hero_image_url": signal.hero_image_url,
                "author": signal.author,
                "card": card_json,
                "extracted_at": signal.extracted_at.isoformat(),
                "structured_at": signal.structured_at.isoformat() if signal.structured_at else None,
                "completed_at": signal.completed_at.isoformat() if signal.completed_at else None,
                "claimed_by": signal.claimed_by,
                "claimed_at": signal.claimed_at.isoformat() if signal.claimed_at else None,
            })

        query = """
        UNWIND $signals AS data
        CREATE (s:Signal {
            id: data.id,
            url: data.url,
            domain: data.domain,
            raw_markdown: data.raw_markdown,
            raw_word_count: data.raw_word_count,
            raw_token_count: data.raw_token_count,
            content_fingerprint: data.content_fingerprint,
            source_type: data.source_type,
            processing_status: data.processing_status,
            failure_stage: data.failure_stage,
            failure_message: data.failure_message,
            alternate_urls: data.alternate_urls,
            entity_ids: data.entity_ids,
            hero_image_url: data.hero_image_url,
            author: data.author,
            card: data.card,
            extracted_at: data.extracted_at,
            structured_at: data.structured_at,
            completed_at: data.completed_at,
            claimed_by: data.claimed_by,
            claimed_at: data.claimed_at
        })
        RETURN s.id AS id
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"signals": signal_data})
            ids = []
            async for record in result:
                ids.append(record["id"])
            return ids

    async def delete_by_id(self, signal_id: str) -> bool:
        query = """
        MATCH (s:Signal {id: $id})
        DETACH DELETE s
        RETURN count(s) AS deleted
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"id": signal_id})
            record = await result.single()
            return record["deleted"] > 0

    async def search(
        self, query: str, limit: int = 20, offset: int = 0
    ) -> PaginatedResult:
        count_query = """
        CALL db.index.fulltext.queryNodes('signal_fulltext', $query)
        YIELD node
        RETURN count(node) AS total
        """
        data_query = """
        CALL db.index.fulltext.queryNodes('signal_fulltext', $query)
        YIELD node AS s, score
        RETURN s, score
        ORDER BY score DESC
        SKIP $offset LIMIT $limit
        """
        async with self._driver.session() as session:
            count_result = await session.run(count_query, {"query": query})
            count_record = await count_result.single()
            total = count_record["total"]

            data_result = await session.run(
                data_query, {"query": query, "offset": offset, "limit": limit}
            )
            signals = []
            async for record in data_result:
                signals.append(self._record_to_signal(record["s"]))

            return PaginatedResult(
                items=signals, total=total, limit=limit, offset=offset
            )

    async def find_related_signals(
        self, signal_id: str, limit: int = 10,
    ) -> list[Signal]:
        query = """
        MATCH (s:Signal {id: $signal_id})-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(related:Signal)
        WHERE related.id <> $signal_id
        RETURN related, count(e) AS shared_count
        ORDER BY shared_count DESC
        LIMIT $limit
        """
        async with self._driver.session() as session:
            result = await session.run(
                query, {"signal_id": signal_id, "limit": limit}
            )
            signals = []
            async for record in result:
                signals.append(self._record_to_signal(record["related"]))
            return signals

    async def find_signals_by_entity(
        self, entity_id: str, limit: int = 20, offset: int = 0,
    ) -> PaginatedResult:
        count_query = """
        MATCH (s:Signal)-[:MENTIONS]->(e:Entity {id: $entity_id})
        RETURN count(s) AS total
        """
        data_query = """
        MATCH (s:Signal)-[:MENTIONS]->(e:Entity {id: $entity_id})
        RETURN s
        ORDER BY s.extracted_at DESC
        SKIP $offset LIMIT $limit
        """
        async with self._driver.session() as session:
            count_result = await session.run(count_query, {"entity_id": entity_id})
            count_record = await count_result.single()
            total = count_record["total"]

            data_result = await session.run(
                data_query, {"entity_id": entity_id, "offset": offset, "limit": limit}
            )
            signals = []
            async for record in data_result:
                signals.append(self._record_to_signal(record["s"]))
            return PaginatedResult(
                items=signals, total=total, limit=limit, offset=offset
            )

    @staticmethod
    def _to_python_datetime(value: object) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            return datetime.fromisoformat(value)
        if hasattr(value, "to_native"):
            return value.to_native()  # type: ignore[union-attr]
        return None

    def _record_to_signal(self, node: dict) -> Signal:
        card = None
        if node.get("card"):
            card = SignalCard.model_validate_json(node["card"])

        extracted_at = self._to_python_datetime(node.get("extracted_at"))
        structured_at = self._to_python_datetime(node.get("structured_at"))
        completed_at = self._to_python_datetime(node.get("completed_at"))
        claimed_at = self._to_python_datetime(node.get("claimed_at"))

        return Signal(
            id=node["id"],
            url=node["url"],
            domain=node["domain"],
            raw_markdown=node["raw_markdown"],
            raw_word_count=node["raw_word_count"],
            raw_token_count=node["raw_token_count"],
            content_fingerprint=node["content_fingerprint"],
            source_type=node["source_type"],
            processing_status=ProcessingStatus(node["processing_status"]),
            failure_stage=node.get("failure_stage"),
            failure_message=node.get("failure_message"),
            alternate_urls=json.loads(node.get("alternate_urls", "[]")),
            entity_ids=json.loads(node.get("entity_ids", "[]")),
            hero_image_url=node.get("hero_image_url"),
            author=node.get("author"),
            card=card,
            extracted_at=extracted_at,
            structured_at=structured_at,
            completed_at=completed_at,
            claimed_by=node.get("claimed_by"),
            claimed_at=claimed_at,
        )
