from __future__ import annotations

import math
from datetime import UTC, datetime
from uuid import uuid4

from src.batch.community_detection import CommunityWithMembers
from src.models.community import Community
from src.models.dead_letter import DeadLetterEntry, ErrorType
from src.models.entity import Entity, EntityRelationship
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
        self._entity_memberships: dict[str, set[str]] = {}
        self._signal_memberships: dict[str, set[str]] = {}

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

    async def delete_by_id(self, community_id: str) -> bool:
        if community_id not in self._communities:
            return False
        del self._communities[community_id]
        self._entity_memberships.pop(community_id, None)
        self._signal_memberships.pop(community_id, None)
        return True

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

    async def set_entity_memberships(
        self, community_id: str, entity_ids: list[str]
    ) -> None:
        self._entity_memberships[community_id] = set(entity_ids)

    async def get_member_entity_ids(self, community_id: str) -> list[str]:
        return list(self._entity_memberships.get(community_id, set()))

    async def set_signal_memberships(
        self, community_id: str, signal_ids: list[str]
    ) -> None:
        self._signal_memberships[community_id] = set(signal_ids)

    async def get_member_signal_ids(self, community_id: str) -> list[str]:
        return list(self._signal_memberships.get(community_id, set()))

    async def get_member_signal_ids_batch(
        self, community_ids: list[str]
    ) -> dict[str, list[str]]:
        return {
            cid: list(self._signal_memberships.get(cid, set()))
            for cid in community_ids
        }

    async def get_children_counts(
        self, parent_ids: list[str]
    ) -> dict[str, int]:
        counts: dict[str, int] = {pid: 0 for pid in parent_ids}
        parent_set = set(parent_ids)
        for community in self._communities.values():
            if community.parent_community_id in parent_set:
                counts[community.parent_community_id] += 1
        return counts

    async def get_signal_community_ids(self, signal_id: str) -> list[str]:
        return [
            cid for cid, sids in self._signal_memberships.items()
            if signal_id in sids
        ]

    async def cleanup_empty_communities(self) -> int:
        empty_ids = [
            cid for cid in self._communities
            if not self._entity_memberships.get(cid)
        ]
        for cid in empty_ids:
            del self._communities[cid]
            self._entity_memberships.pop(cid, None)
            self._signal_memberships.pop(cid, None)
        return len(empty_ids)

    async def update(self, community: Community) -> None:
        if community.id is not None and community.id in self._communities:
            self._communities[community.id] = community

    async def get_all_with_entity_ids(
        self, level: int
    ) -> list[CommunityWithMembers]:
        results: list[CommunityWithMembers] = []
        for community in self._communities.values():
            if community.level != level:
                continue
            entity_ids = self._entity_memberships.get(community.id or "", set())
            results.append(CommunityWithMembers(
                community=community,
                entity_ids=frozenset(entity_ids),
            ))
        return results


class InMemorySignalRepository:
    def __init__(self) -> None:
        self._signals: dict[str, Signal] = {}
        self._entity_names_for_search: dict[str, str] = {}
        self._relationship_text_for_search: dict[str, str] = {}

    async def create(self, signal: Signal) -> str:
        signal_id = signal.id or str(uuid4())
        signal.id = signal_id
        self._signals[signal_id] = signal
        return signal_id

    async def get_by_id(self, signal_id: str) -> Signal | None:
        return self._signals.get(signal_id)

    async def get_by_ids(self, signal_ids: list[str]) -> list[Signal]:
        return [
            self._signals[sid]
            for sid in signal_ids
            if sid in self._signals
        ]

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
        self, signal_id: str, entity_ids: list[str],
        entity_names: list[str] | None = None,
    ) -> None:
        signal = self._signals.get(signal_id)
        if signal is not None:
            signal.entity_ids = entity_ids
        if entity_names is not None:
            self._entity_names_for_search[signal_id] = " ".join(entity_names)

    async def save_relationship_text(
        self, signal_id: str, text: str,
    ) -> None:
        self._relationship_text_for_search[signal_id] = text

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

    async def claim_next_actionable(
        self, worker_id: str,
    ) -> Signal | None:
        from datetime import UTC, datetime

        from src.models.signal import ACTIONABLE_STATUSES
        from src.worker.dispatcher import STATUS_TO_IN_PROGRESS

        actionable = [
            s
            for s in self._signals.values()
            if s.processing_status in ACTIONABLE_STATUSES
        ]
        if not actionable:
            return None
        actionable.sort(key=lambda s: s.extracted_at)
        signal = actionable[0]
        in_progress = STATUS_TO_IN_PROGRESS[signal.processing_status]
        signal.processing_status = in_progress
        signal.claimed_by = worker_id
        signal.claimed_at = datetime.now(UTC)
        return signal

    async def claim_by_id(
        self, signal_id: str, worker_id: str,
    ) -> Signal | None:
        from datetime import UTC, datetime

        from src.models.signal import ACTIONABLE_STATUSES
        from src.worker.dispatcher import STATUS_TO_IN_PROGRESS

        signal = self._signals.get(signal_id)
        if signal is None or signal.processing_status not in ACTIONABLE_STATUSES:
            return None
        in_progress = STATUS_TO_IN_PROGRESS[signal.processing_status]
        signal.processing_status = in_progress
        signal.claimed_by = worker_id
        signal.claimed_at = datetime.now(UTC)
        return signal

    async def claim_next_actionable_batch(
        self, worker_id: str, limit: int,
    ) -> list[Signal]:
        from datetime import UTC, datetime

        from src.models.signal import ACTIONABLE_STATUSES
        from src.worker.dispatcher import STATUS_TO_IN_PROGRESS

        actionable = [
            s
            for s in self._signals.values()
            if s.processing_status in ACTIONABLE_STATUSES
        ]
        actionable.sort(key=lambda s: s.extracted_at)
        claimed = []
        for signal in actionable[:limit]:
            in_progress = STATUS_TO_IN_PROGRESS[signal.processing_status]
            signal.processing_status = in_progress
            signal.claimed_by = worker_id
            signal.claimed_at = datetime.now(UTC)
            claimed.append(signal)
        return claimed

    async def compare_and_swap_status(
        self, signal_id: str, expected_status: str, new_status: str,
    ) -> bool:
        signal = self._signals.get(signal_id)
        if signal is None:
            return False
        if signal.processing_status.value != expected_status:
            return False
        signal.processing_status = ProcessingStatus(new_status)
        return True

    async def recover_stuck_signals(
        self, ttl_minutes: int,
    ) -> int:
        from datetime import UTC, datetime, timedelta

        from src.models.signal import IN_PROGRESS_STATUSES, IN_PROGRESS_TO_ACTIONABLE

        now = datetime.now(UTC)
        cutoff = now - timedelta(minutes=ttl_minutes)
        recovered = 0
        for signal in self._signals.values():
            if (
                signal.processing_status in IN_PROGRESS_STATUSES
                and signal.claimed_at is not None
                and signal.claimed_at < cutoff
            ):
                target = IN_PROGRESS_TO_ACTIONABLE.get(signal.processing_status)
                if target is not None:
                    signal.processing_status = target
                    signal.claimed_by = None
                    signal.claimed_at = None
                    recovered += 1
        return recovered

    async def count_by_status(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for signal in self._signals.values():
            status = signal.processing_status.value
            counts[status] = counts.get(status, 0) + 1
        return counts

    async def create_batch(
        self, signals: list[Signal]
    ) -> list[str]:
        ids = []
        for signal in signals:
            signal_id = await self.create(signal)
            ids.append(signal_id)
        return ids

    async def search(
        self, query: str, limit: int = 20, offset: int = 0
    ) -> PaginatedResult:
        query_lower = query.lower()
        matching = []
        for signal_id, signal in self._signals.items():
            if signal.card is None:
                continue
            searchable_parts = [
                signal.card.title,
                signal.card.description,
                signal.card.implications,
                " ".join(signal.card.topics) if signal.card.topics else None,
                self._entity_names_for_search.get(signal_id),
                self._relationship_text_for_search.get(signal_id),
            ]
            searchable = " ".join(filter(None, searchable_parts)).lower()
            if query_lower in searchable:
                matching.append(signal)
        total = len(matching)
        page = matching[offset:offset + limit]
        return PaginatedResult(items=page, total=total, limit=limit, offset=offset)

    async def find_related_signals(
        self, signal_id: str, limit: int = 10,
    ) -> list[Signal]:
        source = self._signals.get(signal_id)
        if source is None or not source.entity_ids:
            return []
        source_entities = set(source.entity_ids)
        scored = []
        for sid, signal in self._signals.items():
            if sid == signal_id:
                continue
            shared = source_entities & set(signal.entity_ids)
            if shared:
                scored.append((len(shared), signal))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [signal for _, signal in scored[:limit]]

    async def find_signals_by_entity(
        self, entity_id: str, limit: int = 20, offset: int = 0,
    ) -> PaginatedResult:
        matching = [
            s for s in self._signals.values()
            if entity_id in s.entity_ids
        ]
        total = len(matching)
        page = matching[offset:offset + limit]
        return PaginatedResult(items=page, total=total, limit=limit, offset=offset)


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

    async def has_entry_for_url(self, url: str, stage: str) -> bool:
        return any(
            e.url == url and e.stage == stage
            for e in self._entries.values()
        )


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class InMemoryEntityRepository:
    def __init__(self) -> None:
        self._entities: dict[str, Entity] = {}
        self._counter = 0

    async def create(self, entity: Entity) -> str:
        self._counter += 1
        entity_id = entity.id or f"ent-{self._counter}"
        entity.id = entity_id
        self._entities[entity_id] = entity
        return entity_id

    async def get_by_ids(self, entity_ids: list[str]) -> list[Entity]:
        return [
            self._entities[eid]
            for eid in entity_ids
            if eid in self._entities
        ]

    async def find_by_name(self, name: str) -> Entity | None:
        name_lower = name.lower()
        return next(
            (e for e in self._entities.values() if e.name.lower() == name_lower),
            None,
        )

    async def find_similar_by_embedding(
        self, embedding: list[float], threshold: float
    ) -> list[Entity]:
        results = []
        for entity in self._entities.values():
            if entity.embedding is None:
                continue
            score = _cosine_similarity(embedding, entity.embedding)
            if score >= threshold:
                results.append(entity)
        return results

    async def merge_descriptions(
        self, entity_id: str, new_description: str
    ) -> None:
        entity = self._entities.get(entity_id)
        if entity is not None:
            if new_description:
                if entity.description:
                    entity.description = f"{entity.description}|||{new_description}"
                else:
                    entity.description = new_description
            entity.mention_count += 1


class InMemoryRelationshipRepository:
    def __init__(self) -> None:
        self._relationships: list[EntityRelationship] = []

    async def create(self, relationship: EntityRelationship) -> str:
        from uuid import uuid4

        rel_id = str(uuid4())
        self._relationships.append(relationship)
        return rel_id

    async def find_by_entity(self, entity_id: str) -> list[EntityRelationship]:
        return [
            r
            for r in self._relationships
            if r.source_entity_id == entity_id or r.target_entity_id == entity_id
        ]

    async def find_by_entities(self, entity_ids: list[str]) -> list[EntityRelationship]:
        if not entity_ids:
            return []
        id_set = set(entity_ids)
        seen: set[int] = set()
        results: list[EntityRelationship] = []
        for r in self._relationships:
            obj_id = id(r)
            if obj_id in seen:
                continue
            if r.source_entity_id in id_set or r.target_entity_id in id_set:
                seen.add(obj_id)
                results.append(r)
        return results

    async def find_by_signal(self, signal_id: str) -> list[EntityRelationship]:
        return [
            r for r in self._relationships if r.signal_id == signal_id
        ]


class FakeLLMClient:
    def __init__(
        self,
        responses: dict[str, LLMResponse] | None = None,
        error: Exception | None = None,
    ) -> None:
        self._responses = responses or {}
        self._error = error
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
        if self._error is not None:
            raise self._error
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
