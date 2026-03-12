import asyncio

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.models.signal import ProcessingStatus, SignalCard
from tests.conftest import (
    FakeLLMClient,
    InMemoryCommunityRepository,
    InMemorySignalRepository,
    make_community,
    make_signal,
)


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def community_repo() -> InMemoryCommunityRepository:
    return InMemoryCommunityRepository()


@pytest.fixture
def client(
    signal_repo: InMemorySignalRepository,
    community_repo: InMemoryCommunityRepository,
) -> TestClient:
    app = create_app(
        signal_repo=signal_repo,
        llm_client=FakeLLMClient(),
        community_repo=community_repo,
    )
    return TestClient(app)


def _seed_signal(
    signal_repo: InMemorySignalRepository,
    url: str = "https://example.com/1",
) -> str:
    signal = make_signal({
        "url": url,
        "processing_status": ProcessingStatus.COMPLETED,
        "card": SignalCard(
            title="Test",
            source_domain="example.com",
            source_url=url,
        ),
    })
    return asyncio.get_event_loop().run_until_complete(signal_repo.create(signal))


class TestListProjects:
    def test_returns_single_default_project(
        self, client: TestClient
    ) -> None:
        response = client.get("/projects")
        assert response.status_code == 200
        body = response.json()
        assert len(body) == 1
        assert body[0]["id"] == "default"
        assert body[0]["name"] == "Forage"

    def test_returns_live_signal_count(
        self,
        client: TestClient,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        _seed_signal(signal_repo, url="https://example.com/1")
        _seed_signal(signal_repo, url="https://example.com/2")

        response = client.get("/projects")
        body = response.json()
        assert body[0]["signal_count"] == 2

    def test_returns_live_community_count(
        self,
        client: TestClient,
        community_repo: InMemoryCommunityRepository,
    ) -> None:
        for i in range(3):
            community = make_community({"name": f"Community {i}", "level": 0})
            asyncio.get_event_loop().run_until_complete(
                community_repo.create(community)
            )

        response = client.get("/projects")
        body = response.json()
        assert body[0]["community_count"] == 3


class TestGetProject:
    def test_returns_default_project(
        self, client: TestClient
    ) -> None:
        response = client.get("/projects/default")
        assert response.status_code == 200
        body = response.json()
        assert body["id"] == "default"

    def test_returns_404_for_unknown_project(
        self, client: TestClient
    ) -> None:
        response = client.get("/projects/unknown")
        assert response.status_code == 404


class TestListProjectCommunities:
    def test_returns_top_level_communities(
        self,
        client: TestClient,
        community_repo: InMemoryCommunityRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        sid = _seed_signal(signal_repo)
        community = make_community({
            "name": "AI Research",
            "level": 0,
            "description": "AI community",
        })
        community_id = asyncio.get_event_loop().run_until_complete(
            community_repo.create(community)
        )
        asyncio.get_event_loop().run_until_complete(
            community_repo.set_signal_memberships(community_id, [sid])
        )

        response = client.get("/projects/default/communities")
        assert response.status_code == 200
        body = response.json()
        assert len(body) == 1
        assert body[0]["name"] == "AI Research"
        assert body[0]["signal_count"] == 1

    def test_returns_404_for_unknown_project(
        self, client: TestClient
    ) -> None:
        response = client.get("/projects/unknown/communities")
        assert response.status_code == 404


class TestListProjectSignals:
    def test_returns_completed_signals(
        self,
        client: TestClient,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        _seed_signal(signal_repo, url="https://example.com/1")
        _seed_signal(signal_repo, url="https://example.com/2")

        response = client.get("/projects/default/signals")
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 2
        assert len(body["results"]) == 2

    def test_excludes_non_completed_signals(
        self,
        client: TestClient,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        _seed_signal(signal_repo, url="https://example.com/1")
        pending = make_signal({
            "url": "https://example.com/pending",
            "processing_status": ProcessingStatus.PENDING,
        })
        asyncio.get_event_loop().run_until_complete(signal_repo.create(pending))

        response = client.get("/projects/default/signals")
        body = response.json()
        assert body["total"] == 1

    def test_supports_pagination(
        self,
        client: TestClient,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        for i in range(5):
            _seed_signal(signal_repo, url=f"https://example.com/{i}")

        response = client.get("/projects/default/signals?limit=2&offset=0")
        body = response.json()
        assert body["total"] == 5
        assert len(body["results"]) == 2

    def test_returns_404_for_unknown_project(
        self, client: TestClient
    ) -> None:
        response = client.get("/projects/unknown/signals")
        assert response.status_code == 404
