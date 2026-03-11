import asyncio

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.models.entity import EntityRelationship
from src.models.signal import ProcessingStatus, SignalCard
from tests.conftest import (
    FakeLLMClient,
    InMemoryEntityRepository,
    InMemoryRelationshipRepository,
    InMemorySignalRepository,
    make_entity,
    make_signal,
)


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
def client(
    signal_repo: InMemorySignalRepository,
    entity_repo: InMemoryEntityRepository,
    relationship_repo: InMemoryRelationshipRepository,
) -> TestClient:
    app = create_app(
        signal_repo=signal_repo,
        llm_client=FakeLLMClient(),
        entity_repo=entity_repo,
        relationship_repo=relationship_repo,
    )
    return TestClient(app)


def _seed_entity(
    entity_repo: InMemoryEntityRepository,
    name: str = "Test Entity",
    entity_type: str = "TECHNOLOGY",
    description: str = "A test entity",
) -> str:
    entity = make_entity({
        "name": name,
        "type": entity_type,
        "description": description,
    })
    return asyncio.get_event_loop().run_until_complete(entity_repo.create(entity))


def _seed_relationship(
    relationship_repo: InMemoryRelationshipRepository,
    source_id: str,
    target_id: str,
    relationship_type: str = "RELATES_TO",
    strength: float = 0.8,
) -> str:
    rel = EntityRelationship(
        source_entity_id=source_id,
        target_entity_id=target_id,
        relationship_type=relationship_type,
        strength=strength,
    )
    return asyncio.get_event_loop().run_until_complete(
        relationship_repo.create(rel)
    )


class TestGetEntity:
    def test_returns_entity_detail(
        self,
        client: TestClient,
        entity_repo: InMemoryEntityRepository,
    ) -> None:
        entity_id = _seed_entity(entity_repo, name="GPT-4", entity_type="TECHNOLOGY")

        response = client.get(f"/entities/{entity_id}")
        assert response.status_code == 200
        body = response.json()
        assert body["entity"]["name"] == "GPT-4"
        assert body["entity"]["type"] == "TECHNOLOGY"
        assert body["signal_count"] == 0
        assert body["connected_entities"] == []

    def test_returns_connected_entities_grouped_by_relationship(
        self,
        client: TestClient,
        entity_repo: InMemoryEntityRepository,
        relationship_repo: InMemoryRelationshipRepository,
    ) -> None:
        e1 = _seed_entity(entity_repo, name="OpenAI", entity_type="ORGANIZATION")
        e2 = _seed_entity(entity_repo, name="GPT-4", entity_type="TECHNOLOGY")
        e3 = _seed_entity(entity_repo, name="Anthropic", entity_type="ORGANIZATION")
        _seed_relationship(relationship_repo, e1, e2, "DEVELOPS")
        _seed_relationship(relationship_repo, e1, e3, "COMPETES_WITH")

        response = client.get(f"/entities/{e1}")
        body = response.json()
        groups = body["connected_entities"]
        assert len(groups) == 2

        group_map = {g["relationship_type"]: g["entities"] for g in groups}
        assert len(group_map["DEVELOPS"]) == 1
        assert group_map["DEVELOPS"][0]["name"] == "GPT-4"
        assert len(group_map["COMPETES_WITH"]) == 1
        assert group_map["COMPETES_WITH"][0]["name"] == "Anthropic"

    def test_returns_signal_count(
        self,
        client: TestClient,
        entity_repo: InMemoryEntityRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        entity_id = _seed_entity(entity_repo, name="GPT-4")
        signal = make_signal({
            "url": "https://example.com/1",
            "processing_status": ProcessingStatus.COMPLETED,
            "card": SignalCard(
                title="AI Article",
                source_domain="example.com",
                source_url="https://example.com/1",
            ),
            "entity_ids": [entity_id],
        })
        asyncio.get_event_loop().run_until_complete(signal_repo.create(signal))

        response = client.get(f"/entities/{entity_id}")
        body = response.json()
        assert body["signal_count"] == 1

    def test_returns_404_for_nonexistent_entity(
        self, client: TestClient
    ) -> None:
        response = client.get("/entities/nonexistent")
        assert response.status_code == 404
        body = response.json()
        assert body["error"]["code"] == "ENTITY_NOT_FOUND"
