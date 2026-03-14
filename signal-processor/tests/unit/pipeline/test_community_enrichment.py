from __future__ import annotations

import json

import pytest

from src.models.entity import Entity, EntityRelationship
from src.models.signal import SignalCard
from src.pipeline.community.enrichment_service import CommunityEnrichmentService
from src.repositories.protocols import LLMResponse
from tests.conftest import (
    FakeLLMClient,
    InMemoryCommunityRepository,
    InMemoryEntityRepository,
    InMemoryRelationshipRepository,
    InMemorySignalRepository,
    make_community,
    make_entity,
    make_signal,
)

LLM_RESPONSE_JSON = json.dumps({
    "name": "AI Safety Research Ecosystem",
    "description": (
        "This community centers on AI safety research, connecting major labs "
        "like OpenAI and Anthropic with alignment researchers. "
        "Key dynamics include competitive safety benchmarking and "
        "collaborative policy development."
    ),
})


class DefaultCommunityLLMClient(FakeLLMClient):
    def __init__(self, response_text: str | None = None) -> None:
        content = response_text or LLM_RESPONSE_JSON
        self._default_response = LLMResponse(content=content, model="test-model")
        super().__init__()

    async def complete(
        self,
        model: str,
        messages: list[dict],
        response_format: type | None = None,
    ) -> LLMResponse:
        self.calls.append({"model": model, "messages": messages})
        return self._default_response


@pytest.fixture
def community_repo() -> InMemoryCommunityRepository:
    return InMemoryCommunityRepository()


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def entity_repo() -> InMemoryEntityRepository:
    return InMemoryEntityRepository()


@pytest.fixture
def relationship_repo() -> InMemoryRelationshipRepository:
    return InMemoryRelationshipRepository()


@pytest.fixture
def llm_client() -> DefaultCommunityLLMClient:
    return DefaultCommunityLLMClient()


@pytest.fixture
def service(
    community_repo: InMemoryCommunityRepository,
    signal_repo: InMemorySignalRepository,
    entity_repo: InMemoryEntityRepository,
    relationship_repo: InMemoryRelationshipRepository,
    llm_client: DefaultCommunityLLMClient,
) -> CommunityEnrichmentService:
    return CommunityEnrichmentService(
        community_repo=community_repo,
        signal_repo=signal_repo,
        entity_repo=entity_repo,
        relationship_repo=relationship_repo,
        llm_client=llm_client,
    )


async def _setup_community_with_members(
    community_repo: InMemoryCommunityRepository,
    entity_repo: InMemoryEntityRepository,
    relationship_repo: InMemoryRelationshipRepository,
    signal_repo: InMemorySignalRepository,
) -> str:
    community = make_community({"id": "comm-1", "name": "OpenAI, Anthropic (+3)"})
    await community_repo.create(community)

    ent1 = make_entity({"id": "ent-1", "name": "OpenAI", "type": "organization"})
    ent2 = make_entity({"id": "ent-2", "name": "Anthropic", "type": "organization"})
    ent3 = make_entity({"id": "ent-3", "name": "AI Safety", "type": "concept"})
    await entity_repo.create(ent1)
    await entity_repo.create(ent2)
    await entity_repo.create(ent3)

    await community_repo.set_entity_memberships("comm-1", ["ent-1", "ent-2", "ent-3"])

    rel = EntityRelationship(
        source_entity_id="ent-1",
        target_entity_id="ent-2",
        relationship_type="COMPETES_WITH",
        strength=0.8,
    )
    await relationship_repo.create(rel)

    sig1 = make_signal({
        "id": "sig-1",
        "domain": "techcrunch.com",
        "entity_ids": ["ent-1", "ent-2"],
        "card": SignalCard(
            title="OpenAI and Anthropic Race for AI Safety",
            source_domain="techcrunch.com",
            source_url="https://techcrunch.com/ai-safety",
            topics=["AI safety", "alignment"],
            date="2025-06-15",
        ),
    })
    sig2 = make_signal({
        "id": "sig-2",
        "domain": "arxiv.org",
        "entity_ids": ["ent-3"],
        "card": SignalCard(
            title="New Alignment Benchmarks Released",
            source_domain="arxiv.org",
            source_url="https://arxiv.org/alignment",
            topics=["AI safety", "benchmarking"],
            date="2025-07-01",
        ),
    })
    await signal_repo.create(sig1)
    await signal_repo.create(sig2)
    await community_repo.set_signal_memberships("comm-1", ["sig-1", "sig-2"])

    return "comm-1"


class TestCommunityEnrichmentSuccess:
    async def test_generates_name_and_description(
        self,
        service: CommunityEnrichmentService,
        community_repo: InMemoryCommunityRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        await _setup_community_with_members(
            community_repo, entity_repo, relationship_repo, signal_repo
        )

        await service.enrich("comm-1")

        stored = await community_repo.get_by_id("comm-1")
        assert stored is not None
        assert stored.name == "AI Safety Research Ecosystem"
        assert "AI safety research" in stored.description

    async def test_sets_description_generated_at(
        self,
        service: CommunityEnrichmentService,
        community_repo: InMemoryCommunityRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        await _setup_community_with_members(
            community_repo, entity_repo, relationship_repo, signal_repo
        )

        await service.enrich("comm-1")

        stored = await community_repo.get_by_id("comm-1")
        assert stored is not None
        assert stored.description_generated_at is not None

    async def test_populates_tier2_profile_fields(
        self,
        service: CommunityEnrichmentService,
        community_repo: InMemoryCommunityRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        await _setup_community_with_members(
            community_repo, entity_repo, relationship_repo, signal_repo
        )

        await service.enrich("comm-1")

        stored = await community_repo.get_by_id("comm-1")
        assert stored is not None
        assert stored.signal_count == 2
        assert stored.source_diversity == 2
        assert "AI safety" in stored.dominant_topics
        assert "organization" in stored.dominant_entity_types
        assert "COMPETES_WITH" in stored.dominant_relationship_types

    async def test_caps_signal_context_to_max(
        self,
        community_repo: InMemoryCommunityRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        signal_repo: InMemorySignalRepository,
        llm_client: DefaultCommunityLLMClient,
    ) -> None:
        community = make_community({"id": "comm-1", "name": "Big Community"})
        await community_repo.create(community)

        ent = make_entity({"id": "ent-1", "name": "TestEntity", "type": "concept"})
        await entity_repo.create(ent)
        await community_repo.set_entity_memberships("comm-1", ["ent-1"])

        signal_ids = []
        for i in range(30):
            sig = make_signal({
                "id": f"sig-{i}",
                "domain": "example.com",
                "card": SignalCard(
                    title=f"Signal {i}",
                    source_domain="example.com",
                    source_url=f"https://example.com/{i}",
                ),
            })
            await signal_repo.create(sig)
            signal_ids.append(f"sig-{i}")

        await community_repo.set_signal_memberships("comm-1", signal_ids)

        service = CommunityEnrichmentService(
            community_repo=community_repo,
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            llm_client=llm_client,
        )

        await service.enrich("comm-1")

        assert len(llm_client.calls) == 1
        user_msg = next(
            m for m in llm_client.calls[0]["messages"] if m["role"] == "user"
        )
        signal_section = user_msg["content"].split("Signal Summaries:")[-1]
        signal_lines = [
            line for line in signal_section.split("\n")
            if line.startswith("- ")
        ]
        assert len(signal_lines) <= 20


class TestCommunityEnrichmentModelInjection:
    async def test_uses_injected_model(
        self,
        community_repo: InMemoryCommunityRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        await _setup_community_with_members(
            community_repo, entity_repo, relationship_repo, signal_repo
        )

        llm_client = DefaultCommunityLLMClient()
        service = CommunityEnrichmentService(
            community_repo=community_repo,
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            llm_client=llm_client,
            model="test/custom-enrichment-model",
        )

        await service.enrich("comm-1")

        assert len(llm_client.calls) == 1
        assert llm_client.calls[0]["model"] == "test/custom-enrichment-model"


class TestCommunityEnrichmentSkipsWhenNoMembers:
    async def test_skips_when_no_member_entities(
        self,
        service: CommunityEnrichmentService,
        community_repo: InMemoryCommunityRepository,
        llm_client: DefaultCommunityLLMClient,
    ) -> None:
        community = make_community({"id": "comm-1", "name": "Empty"})
        await community_repo.create(community)

        await service.enrich("comm-1")

        assert len(llm_client.calls) == 0
        stored = await community_repo.get_by_id("comm-1")
        assert stored is not None
        assert stored.name == "Empty"


class TestCommunityEnrichmentErrorHandling:
    async def test_keeps_existing_name_on_bad_llm_json(
        self,
        community_repo: InMemoryCommunityRepository,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        await _setup_community_with_members(
            community_repo, entity_repo, relationship_repo, signal_repo
        )

        llm_client = DefaultCommunityLLMClient(response_text="not valid json {{{")
        service = CommunityEnrichmentService(
            community_repo=community_repo,
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            llm_client=llm_client,
        )

        await service.enrich("comm-1")

        stored = await community_repo.get_by_id("comm-1")
        assert stored is not None
        assert stored.name == "OpenAI, Anthropic (+3)"
        assert stored.signal_count == 2

    async def test_skips_nonexistent_community(
        self,
        service: CommunityEnrichmentService,
        llm_client: DefaultCommunityLLMClient,
    ) -> None:
        await service.enrich("nonexistent")

        assert len(llm_client.calls) == 0
