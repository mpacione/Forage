from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from src.models.community import Community
from src.models.dead_letter import DeadLetterEntry, ErrorType
from src.models.entity import Entity
from src.models.signal import ProcessingStatus, Signal, SignalCard
from src.repositories.protocols import (
    LLMResponse,
    PaginatedResult,
    SignalFilters,
)


def make_signal(overrides: dict | None = None) -> Signal:
    defaults: dict = {
        "url": "https://example.com/article",
        "domain": "example.com",
        "raw_markdown": "# Test Article\n\nThis is test content for the signal processor.",
        "raw_word_count": 10,
        "raw_token_count": 14,
        "content_fingerprint": "abc123def456",
        "source_type": "user_submitted",
        "processing_status": ProcessingStatus.EXTRACTED,
    }
    if overrides:
        defaults.update(overrides)
    return Signal(**defaults)


def make_entity(overrides: dict | None = None) -> Entity:
    defaults: dict = {
        "name": "Test Entity",
        "type": "technology",
        "description": "A test entity for unit tests",
        "mention_count": 1,
    }
    if overrides:
        defaults.update(overrides)
    return Entity(**defaults)


def make_dead_letter_entry(overrides: dict | None = None) -> DeadLetterEntry:
    defaults: dict = {
        "url": "https://example.com/failed-article",
        "stage": "structuring",
        "error_type": ErrorType.RETRYABLE,
        "error_message": "LLM timeout after 60 seconds",
        "retry_count": 0,
        "max_retries": 4,
    }
    if overrides:
        defaults.update(overrides)
    return DeadLetterEntry(**defaults)


def make_community(overrides: dict | None = None) -> Community:
    defaults: dict = {
        "name": "Test Community",
        "level": 0,
    }
    if overrides:
        defaults.update(overrides)
    return Community(**defaults)


class InMemoryCommunityRepository:
    def __init__(self) -> None:
        self._communities: dict[str, Community] = {}

    async def create(self, community: Community) -> str:
        community_id = community.id or str(uuid4())
        community.id = community_id
        self._communities[community_id] = community
        return community_id

    async def get_by_id(self, community_id: str) -> Community | None:
        return self._communities.get(community_id)

    async def get_all_by_level(self, level: int) -> list[Community]:
        return [
            c for c in self._communities.values() if c.level == level
        ]

    async def delete_all(self) -> int:
        count = len(self._communities)
        self._communities.clear()
        return count

    async def upsert_batch(
        self, communities: list[Community]
    ) -> list[str]:
        ids = []
        for community in communities:
            community_id = community.id or str(uuid4())
            community.id = community_id
            self._communities[community_id] = community
            ids.append(community_id)
        return ids


class InMemorySignalRepository:
    def __init__(self) -> None:
        self._signals: dict[str, Signal] = {}

    async def create(self, signal: Signal) -> str:
        signal_id = signal.id or str(uuid4())
        signal.id = signal_id
        self._signals[signal_id] = signal
        return signal_id

    async def get_by_id(self, signal_id: str) -> Signal | None:
        return self._signals.get(signal_id)

    async def get_by_url(self, url: str) -> Signal | None:
        return next(
            (s for s in self._signals.values() if s.url == url),
            None,
        )

    async def get_by_content_fingerprint(
        self, fingerprint: str
    ) -> Signal | None:
        return next(
            (
                s
                for s in self._signals.values()
                if s.content_fingerprint == fingerprint
            ),
            None,
        )

    async def update_status(
        self, signal_id: str, status: str
    ) -> None:
        signal = self._signals.get(signal_id)
        if signal is not None:
            signal.processing_status = ProcessingStatus(status)

    async def save_card(
        self, signal_id: str, card: SignalCard
    ) -> None:
        signal = self._signals.get(signal_id)
        if signal is not None:
            signal.card = card

    async def save_content(
        self,
        signal_id: str,
        raw_markdown: str,
        raw_word_count: int,
        raw_token_count: int,
        hero_image_url: str | None = None,
        author: str | None = None,
    ) -> None:
        signal = self._signals.get(signal_id)
        if signal is not None:
            signal.raw_markdown = raw_markdown
            signal.raw_word_count = raw_word_count
            signal.raw_token_count = raw_token_count
            signal.hero_image_url = hero_image_url
            signal.author = author

    async def save_entity_ids(
        self, signal_id: str, entity_ids: list[str]
    ) -> None:
        signal = self._signals.get(signal_id)
        if signal is not None:
            signal.entity_ids = entity_ids

    async def reset_for_retry(
        self, signal_id: str, target_status: str
    ) -> None:
        signal = self._signals.get(signal_id)
        if signal is not None:
            signal.processing_status = ProcessingStatus(target_status)
            signal.failure_stage = None
            signal.failure_message = None

    async def set_failure_info(
        self,
        signal_id: str,
        failure_stage: str,
        failure_message: str,
    ) -> None:
        signal = self._signals.get(signal_id)
        if signal is not None:
            signal.failure_stage = failure_stage
            signal.failure_message = failure_message

    async def list_signals(
        self, filters: SignalFilters
    ) -> PaginatedResult:
        signals = list(self._signals.values())

        if filters.topic:
            signals = [
                s
                for s in signals
                if s.card is not None and filters.topic in s.card.topics
            ]

        if filters.status:
            signals = [
                s for s in signals if s.processing_status.value == filters.status
            ]

        total = len(signals)
        page = signals[filters.offset : filters.offset + filters.limit]
        return PaginatedResult(
            items=page,
            total=total,
            limit=filters.limit,
            offset=filters.offset,
        )

    async def fetch_next_actionable(self) -> Signal | None:
        from src.models.signal import ACTIONABLE_STATUSES

        actionable = [
            s
            for s in self._signals.values()
            if s.processing_status in ACTIONABLE_STATUSES
        ]
        if not actionable:
            return None
        actionable.sort(key=lambda s: s.extracted_at)
        return actionable[0]

    async def count_by_status(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for signal in self._signals.values():
            status = signal.processing_status.value
            counts[status] = counts.get(status, 0) + 1
        return counts

    async def fetch_next_actionable_batch(
        self, limit: int
    ) -> list[Signal]:
        from src.models.signal import ACTIONABLE_STATUSES

        actionable = [
            s
            for s in self._signals.values()
            if s.processing_status in ACTIONABLE_STATUSES
        ]
        actionable.sort(key=lambda s: s.extracted_at)
        return actionable[:limit]

    async def create_batch(
        self, signals: list[Signal]
    ) -> list[str]:
        ids = []
        for signal in signals:
            signal_id = await self.create(signal)
            ids.append(signal_id)
        return ids


class InMemoryDeadLetterRepository:
    def __init__(self) -> None:
        self._entries: dict[str, DeadLetterEntry] = {}

    async def create(self, entry: DeadLetterEntry) -> str:
        entry_id = str(uuid4())
        entry.id = entry_id
        self._entries[entry_id] = entry
        return entry_id

    async def list_retryable(self) -> list[DeadLetterEntry]:
        now = datetime.now(UTC)
        return [
            e
            for e in self._entries.values()
            if (
                e.error_type == ErrorType.RETRYABLE
                and e.retry_count < e.max_retries
                and (e.next_retry_at is None or e.next_retry_at <= now)
            )
        ]

    async def mark_retried(self, entry_id: str) -> None:
        entry = self._entries.get(entry_id)
        if entry is not None:
            entry.retry_count += 1


class FakeLLMClient:
    def __init__(
        self, responses: dict[str, LLMResponse] | None = None
    ) -> None:
        self._responses = responses or {}
        if not hasattr(self, "_default_response"):
            self._default_response: LLMResponse | None = None
        self.calls: list[dict] = []

    async def complete(
        self,
        model: str,
        messages: list[dict],
        response_format: type | None = None,
    ) -> LLMResponse:
        self.calls.append({"model": model, "messages": messages})
        key = messages[-1].get("content", "")[:100]
        if key in self._responses:
            return self._responses[key]
        if self._default_response is not None:
            return self._default_response
        return LLMResponse(content="{}", model=model)

    async def complete_batch(
        self, requests: list
    ) -> str:
        self.calls.append({"batch": True, "count": len(requests)})
        return "fake-batch-id"

    async def get_batch_results(
        self, batch_id: str
    ) -> list[LLMResponse] | None:
        return None
