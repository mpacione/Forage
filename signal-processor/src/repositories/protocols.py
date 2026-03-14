from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.models.community import Community
from src.models.dead_letter import DeadLetterEntry
from src.models.entity import Entity, EntityRelationship
from src.models.signal import Signal, SignalCard


@dataclass
class FetchedContent:
    markdown: str
    word_count: int
    token_count: int
    hero_image_url: str | None = None
    author: str | None = None
    redirect_detected: bool = False
    extraction_method: str | None = None
    methods_tried: list[str] | None = None
    extraction_errors: list[str] | None = None
    extraction_warnings: list[str] | None = None


class SignalFilters:
    def __init__(
        self,
        topic: str | None = None,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> None:
        self.topic = topic
        self.status = status
        self.limit = limit
        self.offset = offset


class PaginatedResult:
    def __init__(
        self,
        items: list[Signal],
        total: int,
        limit: int,
        offset: int,
    ) -> None:
        self.items = items
        self.total = total
        self.limit = limit
        self.offset = offset


class SignalRepository(Protocol):
    async def create(self, signal: Signal) -> str: ...

    async def get_by_id(self, signal_id: str) -> Signal | None: ...

    async def get_by_ids(self, signal_ids: list[str]) -> list[Signal]: ...

    async def get_by_url(self, url: str) -> Signal | None: ...

    async def get_by_content_fingerprint(
        self, fingerprint: str
    ) -> Signal | None: ...

    async def update_status(
        self, signal_id: str, status: str
    ) -> None: ...

    async def save_card(
        self, signal_id: str, card: SignalCard
    ) -> None: ...

    async def save_content(
        self,
        signal_id: str,
        raw_markdown: str,
        raw_word_count: int,
        raw_token_count: int,
        hero_image_url: str | None = None,
        author: str | None = None,
    ) -> None: ...

    async def save_entity_ids(
        self, signal_id: str, entity_ids: list[str],
        entity_names: list[str] | None = None,
    ) -> None: ...

    async def save_relationship_text(
        self, signal_id: str, text: str,
    ) -> None: ...

    async def set_failure_info(
        self,
        signal_id: str,
        failure_stage: str,
        failure_message: str,
    ) -> None: ...

    async def list_signals(
        self, filters: SignalFilters
    ) -> PaginatedResult: ...

    async def reset_for_retry(
        self, signal_id: str, target_status: str
    ) -> None: ...

    async def claim_next_actionable(
        self, worker_id: str,
    ) -> Signal | None: ...

    async def claim_by_id(
        self, signal_id: str, worker_id: str,
    ) -> Signal | None: ...

    async def claim_next_actionable_batch(
        self, worker_id: str, limit: int,
    ) -> list[Signal]: ...

    async def compare_and_swap_status(
        self, signal_id: str, expected_status: str, new_status: str,
    ) -> bool: ...

    async def recover_stuck_signals(
        self, ttl_minutes: int,
    ) -> int: ...

    async def count_by_status(self) -> dict[str, int]: ...

    async def create_batch(
        self, signals: list[Signal]
    ) -> list[str]: ...

    async def search(
        self, query: str, limit: int = 20, offset: int = 0
    ) -> PaginatedResult: ...

    async def find_related_signals(
        self, signal_id: str, limit: int = 10,
    ) -> list[Signal]: ...

    async def find_signals_by_entity(
        self, entity_id: str, limit: int = 20, offset: int = 0,
    ) -> PaginatedResult: ...


class EntityRepository(Protocol):
    async def create(self, entity: Entity) -> str: ...

    async def get_by_ids(self, entity_ids: list[str]) -> list[Entity]: ...

    async def find_by_name(self, name: str) -> Entity | None: ...

    async def find_similar_by_embedding(
        self, embedding: list[float], threshold: float
    ) -> list[Entity]: ...

    async def merge_descriptions(
        self, entity_id: str, new_description: str
    ) -> None: ...


class RelationshipRepository(Protocol):
    async def create(self, relationship: EntityRelationship) -> str: ...

    async def find_by_entity(
        self, entity_id: str
    ) -> list[EntityRelationship]: ...

    async def find_by_entities(
        self, entity_ids: list[str]
    ) -> list[EntityRelationship]: ...

    async def find_by_signal(
        self, signal_id: str
    ) -> list[EntityRelationship]: ...


class CommunityRepository(Protocol):
    async def create(self, community: Community) -> str: ...

    async def get_by_id(self, community_id: str) -> Community | None: ...

    async def get_all_by_level(self, level: int) -> list[Community]: ...

    async def delete_by_id(self, community_id: str) -> bool: ...

    async def upsert_batch(
        self, communities: list[Community]
    ) -> list[str]: ...

    async def set_entity_memberships(
        self, community_id: str, entity_ids: list[str]
    ) -> None: ...

    async def get_member_entity_ids(self, community_id: str) -> list[str]: ...

    async def set_signal_memberships(
        self, community_id: str, signal_ids: list[str]
    ) -> None: ...

    async def get_member_signal_ids(self, community_id: str) -> list[str]: ...

    async def get_member_signal_ids_batch(
        self, community_ids: list[str]
    ) -> dict[str, list[str]]: ...

    async def get_children_counts(
        self, parent_ids: list[str]
    ) -> dict[str, int]: ...

    async def get_signal_community_ids(self, signal_id: str) -> list[str]: ...

    async def cleanup_empty_communities(self) -> int: ...

    async def update(self, community: Community) -> None: ...

    async def get_all_with_entity_ids(
        self, level: int
    ) -> list: ...


class LLMResponse:
    def __init__(self, content: str, model: str, usage: dict | None = None) -> None:
        self.content = content
        self.model = model
        self.usage = usage or {}


class BatchRequest:
    def __init__(self, model: str, messages: list[dict], custom_id: str) -> None:
        self.model = model
        self.messages = messages
        self.custom_id = custom_id


class LLMClient(Protocol):
    async def complete(
        self,
        model: str,
        messages: list[dict],
        response_format: type | None = None,
    ) -> LLMResponse: ...

    async def complete_batch(
        self, requests: list[BatchRequest]
    ) -> str: ...

    async def get_batch_results(
        self, batch_id: str
    ) -> list[LLMResponse] | None: ...


class ContentFetcher(Protocol):
    async def fetch(self, url: str) -> FetchedContent: ...


class DeadLetterRepository(Protocol):
    async def create(self, entry: DeadLetterEntry) -> str: ...

    async def list_retryable(self) -> list[DeadLetterEntry]: ...

    async def mark_retried(self, entry_id: str) -> None: ...

    async def has_entry_for_url(self, url: str, stage: str) -> bool: ...
