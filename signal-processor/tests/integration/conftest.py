from __future__ import annotations

import json

import pytest
from neo4j import AsyncDriver, AsyncGraphDatabase

from src.models.signal import ProcessingStatus, Signal
from src.repositories.neo4j.community_repo import Neo4jCommunityRepository
from src.repositories.neo4j.dead_letter_repo import Neo4jDeadLetterRepository
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository
from src.repositories.neo4j.schema import ensure_schema
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.repositories.protocols import (
    FetchedContent,
    LLMResponse,
)

NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "forage-dev-password"


STRUCTURING_RESPONSE = json.dumps({
    "title": "Integration Test Signal",
    "subtitle": "Testing the full pipeline",
    "date": "2026-03-01",
    "topics": ["integration_testing", "pipelines"],
    "sentiment": {"polarity": 0.5, "confidence": 0.9},
    "signal_strength": 0.75,
    "maturity": "emerging",
    "signal_horizon_type": "near_term",
    "effective_freshness": 0.8,
    "description": "A test signal used to verify the full pipeline.",
    "implications": "Initial implications from structuring.",
    "author": "LLM Fallback Author",
    "content_type": "news_article",
})

ENTITY_EXTRACTION_RESPONSE = json.dumps({
    "entities": [
        {"name": "Acme Corp", "type": "ORGANIZATION", "confidence": 0.95},
        {"name": "WidgetX", "type": "PRODUCT", "confidence": 0.88},
    ]
})

RELATIONSHIP_EXTRACTION_RESPONSE = json.dumps({
    "relationships": [
        {
            "source_entity_name": "Acme Corp",
            "target_entity_name": "WidgetX",
            "relationship_type": "PRODUCES",
            "strength": 0.9,
            "reasoning": "Acme Corp produces WidgetX",
        },
    ]
})

IMPLICATIONS_RESPONSE = json.dumps({
    "implications": (
        "Acme Corp's release of WidgetX signals a strategic shift. "
        "Competitors should watch for market share erosion."
    ),
})


class FakeContentFetcher:
    def __init__(
        self,
        markdown: str = "",
        hero_image_url: str | None = None,
        author: str | None = None,
    ) -> None:
        self._markdown = markdown
        self._hero_image_url = hero_image_url
        self._author = author

    async def fetch(self, url: str) -> FetchedContent:
        words = self._markdown.split()
        return FetchedContent(
            markdown=self._markdown,
            word_count=len(words),
            token_count=len(words),
            hero_image_url=self._hero_image_url,
            author=self._author,
        )


class StagedLLMClient:
    def __init__(self) -> None:
        self._responses: list[str] = [
            STRUCTURING_RESPONSE,
            ENTITY_EXTRACTION_RESPONSE,
            RELATIONSHIP_EXTRACTION_RESPONSE,
            IMPLICATIONS_RESPONSE,
        ]
        self._call_index = 0
        self.calls: list[dict] = []

    async def complete(
        self,
        model: str,
        messages: list[dict],
        response_format: type | None = None,
    ) -> LLMResponse:
        self.calls.append({"model": model, "messages": messages})
        content = self._responses[self._call_index]
        self._call_index += 1
        return LLMResponse(content=content, model=model)

    async def complete_batch(self, requests: list) -> str:
        raise NotImplementedError

    async def get_batch_results(self, batch_id: str) -> list | None:
        raise NotImplementedError


_schema_initialized = False


@pytest.fixture
async def neo4j_driver() -> AsyncDriver:
    global _schema_initialized
    driver = AsyncGraphDatabase.driver(
        NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD)
    )
    if not _schema_initialized:
        await ensure_schema(driver)
        _schema_initialized = True
    return driver


@pytest.fixture
def signal_repo(neo4j_driver: AsyncDriver) -> Neo4jSignalRepository:
    return Neo4jSignalRepository(neo4j_driver)


@pytest.fixture
def entity_repo(neo4j_driver: AsyncDriver) -> Neo4jEntityRepository:
    return Neo4jEntityRepository(neo4j_driver)


@pytest.fixture
def relationship_repo(neo4j_driver: AsyncDriver) -> Neo4jRelationshipRepository:
    return Neo4jRelationshipRepository(neo4j_driver)


@pytest.fixture
def community_repo(neo4j_driver: AsyncDriver) -> Neo4jCommunityRepository:
    return Neo4jCommunityRepository(neo4j_driver)


@pytest.fixture
def dead_letter_repo(neo4j_driver: AsyncDriver) -> Neo4jDeadLetterRepository:
    return Neo4jDeadLetterRepository(neo4j_driver)


@pytest.fixture
def llm_client() -> StagedLLMClient:
    return StagedLLMClient()


@pytest.fixture
def content_fetcher() -> FakeContentFetcher:
    return FakeContentFetcher(
        markdown=(
            "Acme Corp announced WidgetX today. The product is revolutionary "
            "and will transform the industry. Engineers have been working on "
            "this innovative solution for over two years. Early adopters report "
            "significant improvements in productivity and efficiency. The launch "
            "event attracted hundreds of attendees from around the world. Industry "
            "analysts predict strong demand throughout the coming quarters. Acme "
            "Corp plans to expand WidgetX availability to additional markets by "
            "the end of the fiscal year. Competitors are expected to respond with "
            "their own offerings in the near future."
        ),
        hero_image_url="https://example.com/hero.jpg",
        author="Jane Reporter",
    )


def make_pending_signal(url: str = "https://integration-test.example.com/article") -> Signal:
    return Signal(
        url=url,
        domain="integration-test.example.com",
        raw_markdown="",
        raw_word_count=0,
        raw_token_count=0,
        content_fingerprint="int-test-fingerprint",
        processing_status=ProcessingStatus.PENDING,
    )
