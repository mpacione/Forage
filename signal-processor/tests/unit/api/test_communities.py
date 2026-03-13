import asyncio

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.batch.community_detection import LeidenAssignment
from src.config.settings import PipelineSettings
from src.models.signal import ProcessingStatus, SignalCard
from src.pipeline.community.service import CommunityDetectionService
from tests.conftest import (
    FakeLLMClient,
    InMemoryCommunityRepository,
    InMemorySignalRepository,
    make_community,
    make_signal,
)
from tests.unit.pipeline.test_community_detection_service import FakeGDSService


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


def _seed_community(
    community_repo: InMemoryCommunityRepository,
    name: str = "Test Community",
    level: int = 0,
    signal_ids: list[str] | None = None,
    parent_community_id: str | None = None,
    description: str | None = None,
    hero_image: str | None = None,
) -> str:
    community = make_community({
        "name": name,
        "level": level,
        "parent_community_id": parent_community_id,
        "description": description,
        "hero_image": hero_image,
    })
    community_id = asyncio.get_event_loop().run_until_complete(
        community_repo.create(community)
    )
    if signal_ids:
        asyncio.get_event_loop().run_until_complete(
            community_repo.set_signal_memberships(community_id, signal_ids)
        )
    return community_id


def _seed_signal(
    signal_repo: InMemorySignalRepository,
    url: str = "https://example.com/1",
    card: SignalCard | None = None,
    entity_ids: list[str] | None = None,
) -> str:
    signal = make_signal({
        "url": url,
        "processing_status": ProcessingStatus.COMPLETED,
        "card": card,
        "entity_ids": entity_ids or [],
    })
    return asyncio.get_event_loop().run_until_complete(signal_repo.create(signal))


class TestGetCommunity:
    def test_returns_community_with_computed_fields(
        self,
        client: TestClient,
        community_repo: InMemoryCommunityRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        sid = _seed_signal(
            signal_repo,
            card=SignalCard(
                title="Test",
                source_domain="example.com",
                source_url="https://example.com/1",
                hero_image="https://example.com/hero.jpg",
            ),
        )
        community_id = _seed_community(
            community_repo,
            name="AI Research",
            description="AI community",
            signal_ids=[sid],
        )

        response = client.get(f"/communities/{community_id}")
        assert response.status_code == 200
        body = response.json()
        assert body["name"] == "AI Research"
        assert body["description"] == "AI community"
        assert body["signal_count"] == 1
        assert body["sub_community_count"] == 0
        assert body["thumbnail_urls"] == ["https://example.com/hero.jpg"]
        assert body["sub_communities"] == []

    def test_returns_sub_communities(
        self,
        client: TestClient,
        community_repo: InMemoryCommunityRepository,
    ) -> None:
        parent_id = _seed_community(community_repo, name="Parent", level=0)
        _seed_community(
            community_repo,
            name="Child 1",
            level=1,
            parent_community_id=parent_id,
        )
        _seed_community(
            community_repo,
            name="Child 2",
            level=1,
            parent_community_id=parent_id,
        )

        response = client.get(f"/communities/{parent_id}")
        body = response.json()
        assert body["sub_community_count"] == 2
        assert len(body["sub_communities"]) == 2
        names = {s["name"] for s in body["sub_communities"]}
        assert names == {"Child 1", "Child 2"}

    def test_returns_404_for_nonexistent_community(
        self, client: TestClient
    ) -> None:
        response = client.get("/communities/nonexistent")
        assert response.status_code == 404
        body = response.json()
        assert body["error"]["code"] == "COMMUNITY_NOT_FOUND"


class TestGetCommunitySignals:
    def test_returns_signals_for_community(
        self,
        client: TestClient,
        community_repo: InMemoryCommunityRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        sid = _seed_signal(
            signal_repo,
            card=SignalCard(
                title="AI Article",
                source_domain="example.com",
                source_url="https://example.com/1",
            ),
        )
        community_id = _seed_community(
            community_repo, signal_ids=[sid]
        )

        response = client.get(f"/communities/{community_id}/signals")
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 1
        assert len(body["results"]) == 1
        assert body["results"][0]["title"] == "AI Article"

    def test_returns_404_for_nonexistent_community(
        self, client: TestClient
    ) -> None:
        response = client.get("/communities/nonexistent/signals")
        assert response.status_code == 404

    def test_respects_pagination(
        self,
        client: TestClient,
        community_repo: InMemoryCommunityRepository,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        sids = []
        for i in range(5):
            sid = _seed_signal(
                signal_repo,
                url=f"https://example.com/{i}",
                card=SignalCard(
                    title=f"Signal {i}",
                    source_domain="example.com",
                    source_url=f"https://example.com/{i}",
                ),
            )
            sids.append(sid)
        community_id = _seed_community(
            community_repo, signal_ids=sids
        )

        response = client.get(f"/communities/{community_id}/signals?limit=2&offset=1")
        body = response.json()
        assert body["total"] == 5
        assert len(body["results"]) == 2


class TestDetectCommunities:
    def _make_client_with_detection(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        gds: FakeGDSService,
    ) -> TestClient:
        settings = PipelineSettings(
            community_detection_signal_threshold=5,
            min_community_size=2,
            leiden_resolution=1.5,
            leiden_max_levels=3,
        )
        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
        )
        app = create_app(
            signal_repo=signal_repo,
            llm_client=FakeLLMClient(),
            community_repo=community_repo,
            community_detection_service=service,
        )
        return TestClient(app)

    def test_triggers_detection_and_returns_communities_created(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
    ) -> None:
        for i in range(6):
            _seed_signal(
                signal_repo,
                url=f"https://example.com/{i}",
                card=SignalCard(
                    title=f"Signal {i}",
                    source_domain="example.com",
                    source_url=f"https://example.com/{i}",
                ),
                entity_ids=[f"ent-{i % 2}"],
            )

        gds = FakeGDSService(
            assignments=[
                LeidenAssignment("ent-0", 0, []),
                LeidenAssignment("ent-1", 0, []),
            ],
            entity_names={
                "ent-0": "Alpha",
                "ent-1": "Beta",
            },
        )
        client = self._make_client_with_detection(
            signal_repo, community_repo, gds
        )

        response = client.post("/projects/proj-1/detect-communities")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "completed"
        assert body["communities_created"] >= 1

    def test_returns_skipped_when_below_threshold(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
    ) -> None:
        for i in range(3):
            _seed_signal(
                signal_repo,
                url=f"https://example.com/{i}",
            )

        gds = FakeGDSService()
        client = self._make_client_with_detection(
            signal_repo, community_repo, gds
        )

        response = client.post("/projects/proj-1/detect-communities")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "skipped"
        assert body["communities_created"] == 0

    def test_returns_503_when_no_service_configured(
        self,
        client: TestClient,
    ) -> None:
        response = client.post("/projects/proj-1/detect-communities")
        assert response.status_code == 503
