from __future__ import annotations

import json
from datetime import datetime
from uuid import uuid4

from neo4j import AsyncDriver

from src.models.signal import (
    ACTIONABLE_STATUSES,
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
            completed_at: $completed_at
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
        query = "MATCH (s:Signal {id: $id}) SET s.card = $card"
        async with self._driver.session() as session:
            await session.run(query, {
                "id": signal_id,
                "card": card.model_dump_json(),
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
        self, signal_id: str, entity_ids: list[str]
    ) -> None:
        query = "MATCH (s:Signal {id: $id}) SET s.entity_ids = $entity_ids"
        async with self._driver.session() as session:
            await session.run(query, {
                "id": signal_id,
                "entity_ids": json.dumps(entity_ids),
            })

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
                signal = self._record_to_signal(record["s"])
                if filters.topic and (
                    signal.card is None or filters.topic not in signal.card.topics
                ):
                    continue
                signals.append(signal)

            return PaginatedResult(
                items=signals,
                total=total,
                limit=filters.limit,
                offset=filters.offset,
            )

    async def fetch_next_actionable(self) -> Signal | None:
        statuses = [s.value for s in ACTIONABLE_STATUSES]
        query = """
        MATCH (s:Signal)
        WHERE s.processing_status IN $statuses
        RETURN s
        ORDER BY s.extracted_at ASC
        LIMIT 1
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"statuses": statuses})
            record = await result.single()
            if record is None:
                return None
            return self._record_to_signal(record["s"])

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

    async def fetch_next_actionable_batch(
        self, limit: int
    ) -> list[Signal]:
        statuses = [s.value for s in ACTIONABLE_STATUSES]
        query = """
        MATCH (s:Signal)
        WHERE s.processing_status IN $statuses
        RETURN s
        ORDER BY s.extracted_at ASC
        LIMIT $limit
        """
        async with self._driver.session() as session:
            result = await session.run(
                query, {"statuses": statuses, "limit": limit}
            )
            signals = []
            async for record in result:
                signals.append(self._record_to_signal(record["s"]))
            return signals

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
            completed_at: data.completed_at
        })
        RETURN s.id AS id
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"signals": signal_data})
            ids = []
            async for record in result:
                ids.append(record["id"])
            return ids

    def _record_to_signal(self, node: dict) -> Signal:
        card = None
        if node.get("card"):
            card = SignalCard.model_validate_json(node["card"])

        extracted_at = node["extracted_at"]
        if isinstance(extracted_at, str):
            extracted_at = datetime.fromisoformat(extracted_at)

        structured_at = node.get("structured_at")
        if isinstance(structured_at, str):
            structured_at = datetime.fromisoformat(structured_at)

        completed_at = node.get("completed_at")
        if isinstance(completed_at, str):
            completed_at = datetime.fromisoformat(completed_at)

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
        )
