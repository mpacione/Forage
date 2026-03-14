from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4

from neo4j import AsyncDriver

from src.models.dead_letter import DeadLetterEntry, ErrorType


class Neo4jDeadLetterRepository:
    def __init__(self, driver: AsyncDriver) -> None:
        self._driver = driver

    async def create(self, entry: DeadLetterEntry) -> str:
        entry_id = str(uuid4())
        query = """
        CREATE (d:DeadLetterEntry {
            id: $id,
            url: $url,
            stage: $stage,
            error_type: $error_type,
            error_message: $error_message,
            retry_count: $retry_count,
            max_retries: $max_retries,
            next_retry_at: $next_retry_at,
            created_at: $created_at,
            payload_snapshot: $payload_snapshot
        })
        RETURN d.id AS id
        """
        params = {
            "id": entry_id,
            "url": entry.url,
            "stage": entry.stage,
            "error_type": entry.error_type.value,
            "error_message": entry.error_message,
            "retry_count": entry.retry_count,
            "max_retries": entry.max_retries,
            "next_retry_at": entry.next_retry_at.isoformat() if entry.next_retry_at else None,
            "created_at": entry.created_at.isoformat(),
            "payload_snapshot": json.dumps(entry.payload_snapshot) if entry.payload_snapshot else None,
        }

        async with self._driver.session() as session:
            result = await session.run(query, params)
            record = await result.single()
            return record["id"]

    async def list_retryable(self) -> list[DeadLetterEntry]:
        query = """
        MATCH (d:DeadLetterEntry)
        WHERE d.error_type = 'retryable'
          AND d.retry_count < d.max_retries
          AND (d.next_retry_at IS NULL OR d.next_retry_at <= $now)
        RETURN d
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"now": datetime.now(UTC).isoformat()})
            entries = []
            async for record in result:
                entries.append(self._record_to_entry(record["d"]))
            return entries

    async def mark_retried(self, entry_id: str) -> None:
        query = """
        MATCH (d:DeadLetterEntry {id: $id})
        SET d.retry_count = d.retry_count + 1
        """
        async with self._driver.session() as session:
            await session.run(query, {"id": entry_id})

    async def has_entry_for_url(self, url: str, stage: str) -> bool:
        query = """
        MATCH (d:DeadLetterEntry {url: $url, stage: $stage})
        RETURN count(d) > 0 AS exists
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"url": url, "stage": stage})
            record = await result.single()
            return record["exists"] if record else False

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

    def _record_to_entry(self, node: dict) -> DeadLetterEntry:
        next_retry_at = self._to_python_datetime(node.get("next_retry_at"))

        created_at = self._to_python_datetime(node.get("created_at")) or datetime.now(UTC)

        payload = node.get("payload_snapshot")
        if isinstance(payload, str):
            payload = json.loads(payload)

        return DeadLetterEntry(
            id=node["id"],
            url=node["url"],
            stage=node["stage"],
            error_type=ErrorType(node["error_type"]),
            error_message=node["error_message"],
            retry_count=node["retry_count"],
            max_retries=node["max_retries"],
            next_retry_at=next_retry_at,
            created_at=created_at,
            payload_snapshot=payload,
        )
