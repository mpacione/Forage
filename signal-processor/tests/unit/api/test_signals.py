import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.models.signal import ProcessingStatus, SignalCard
from tests.conftest import FakeLLMClient, InMemorySignalRepository, make_signal


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def llm_client() -> FakeLLMClient:
    return FakeLLMClient()


@pytest.fixture
def client(signal_repo: InMemorySignalRepository, llm_client: FakeLLMClient) -> TestClient:
    app = create_app(signal_repo=signal_repo, llm_client=llm_client)
    return TestClient(app)


class TestPostSignals:
    def test_returns_201_with_signal_id(
        self, client: TestClient
    ) -> None:
        response = client.post("/signals", json={"url": "https://example.com/article"})
        assert response.status_code == 201
        body = response.json()
        assert "signal_id" in body
        assert body["signal_id"] is not None

    def test_returns_processing_status_pending(
        self, client: TestClient
    ) -> None:
        response = client.post("/signals", json={"url": "https://example.com/article"})
        body = response.json()
        assert body["processing_status"] == "pending"

    def test_returns_400_for_invalid_url(
        self, client: TestClient
    ) -> None:
        response = client.post("/signals", json={"url": "not-a-valid-url"})
        assert response.status_code == 400
        body = response.json()
        assert body["error"]["code"] == "INVALID_URL"

    def test_returns_400_for_missing_url(
        self, client: TestClient
    ) -> None:
        response = client.post("/signals", json={})
        assert response.status_code == 422

    def test_returns_409_for_duplicate_url(
        self, client: TestClient
    ) -> None:
        client.post("/signals", json={"url": "https://example.com/article"})
        response = client.post("/signals", json={"url": "https://example.com/article"})
        assert response.status_code == 409
        body = response.json()
        assert body["error"]["code"] == "DUPLICATE_URL"
        assert "existing_signal_id" in body["error"]

    def test_signal_persisted_in_repository(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        response = client.post("/signals", json={"url": "https://example.com/article"})
        signal_id = response.json()["signal_id"]
        signal = signal_repo._signals.get(signal_id)
        assert signal is not None
        assert signal.url == "https://example.com/article"

    def test_normalizes_amp_url_before_creating_signal(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        amp_url = "https://amp-example-com.cdn.ampproject.org/c/s/www.example.com/news/story"
        response = client.post("/signals", json={"url": amp_url})
        assert response.status_code == 201

        signal_id = response.json()["signal_id"]
        signal = signal_repo._signals.get(signal_id)
        assert signal is not None
        assert signal.url == "https://www.example.com/news/story"

    def test_stores_original_url_in_alternate_urls_when_normalized(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        amp_url = "https://www.google.com/amp/s/www.bbc.co.uk/news/article-123"
        response = client.post("/signals", json={"url": amp_url})
        signal_id = response.json()["signal_id"]
        signal = signal_repo._signals.get(signal_id)
        assert signal is not None
        assert amp_url in signal.alternate_urls

    def test_does_not_set_alternate_urls_when_url_unchanged(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        url = "https://www.example.com/article"
        response = client.post("/signals", json={"url": url})
        signal_id = response.json()["signal_id"]
        signal = signal_repo._signals.get(signal_id)
        assert signal is not None
        assert signal.alternate_urls == []

    def test_dedup_uses_normalized_url(
        self, client: TestClient
    ) -> None:
        client.post("/signals", json={"url": "https://www.example.com/article"})
        response = client.post(
            "/signals",
            json={"url": "https://www.example.com/article?utm_source=twitter"},
        )
        assert response.status_code == 409

    def test_normalizes_redirect_url_before_creating_signal(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        redirect_url = "https://l.facebook.com/l.php?u=https%3A%2F%2Fwww.example.com%2Fpost&h=abc"
        response = client.post("/signals", json={"url": redirect_url})
        assert response.status_code == 201

        signal_id = response.json()["signal_id"]
        signal = signal_repo._signals.get(signal_id)
        assert signal is not None
        assert signal.url == "https://www.example.com/post"


class TestGetSignalById:
    def test_returns_200_for_existing_signal(
        self, client: TestClient
    ) -> None:
        post_response = client.post(
            "/signals", json={"url": "https://example.com/article"}
        )
        signal_id = post_response.json()["signal_id"]

        response = client.get(f"/signals/{signal_id}")
        assert response.status_code == 200

    def test_returns_signal_with_status(
        self, client: TestClient
    ) -> None:
        post_response = client.post(
            "/signals", json={"url": "https://example.com/article"}
        )
        signal_id = post_response.json()["signal_id"]

        response = client.get(f"/signals/{signal_id}")
        body = response.json()
        assert body["signal_id"] == signal_id
        assert body["processing_status"] == "pending"

    def test_returns_404_for_nonexistent_signal(
        self, client: TestClient
    ) -> None:
        response = client.get("/signals/nonexistent-id")
        assert response.status_code == 404
        body = response.json()
        assert body["error"]["code"] == "SIGNAL_NOT_FOUND"


class TestGetStatusSummary:
    def test_returns_counts_from_repository(
        self, client: TestClient
    ) -> None:
        client.post("/signals", json={"url": "https://example.com/a"})
        client.post("/signals", json={"url": "https://example.com/b"})

        response = client.get("/signals/status-summary")
        assert response.status_code == 200
        body = response.json()
        assert body["counts"]["pending"] == 2
        assert body["total"] == 2

    def test_returns_empty_counts_when_no_signals(
        self, client: TestClient
    ) -> None:
        response = client.get("/signals/status-summary")
        assert response.status_code == 200
        body = response.json()
        assert body["counts"] == {}
        assert body["total"] == 0


class TestCORS:
    def test_cors_allows_localhost_3000(
        self, client: TestClient
    ) -> None:
        response = client.options(
            "/signals/search",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


class TestGetHealth:
    def test_returns_200(self, client: TestClient) -> None:
        response = client.get("/health")
        assert response.status_code == 200

    def test_returns_healthy_status(self, client: TestClient) -> None:
        response = client.get("/health")
        body = response.json()
        assert body["status"] == "healthy"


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
    import asyncio
    return asyncio.get_event_loop().run_until_complete(signal_repo.create(signal))


class TestSearchSignals:
    def test_returns_200_with_matching_results(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        _seed_signal(
            signal_repo,
            card=SignalCard(
                title="Artificial Intelligence Breakthrough",
                source_domain="example.com",
                source_url="https://example.com/1",
                topics=["ai"],
            ),
        )

        response = client.get("/signals/search?q=Artificial")
        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) == 1
        assert body["results"][0]["title"] == "Artificial Intelligence Breakthrough"

    def test_returns_200_with_empty_results_when_no_match(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        _seed_signal(
            signal_repo,
            card=SignalCard(
                title="AI Update",
                source_domain="example.com",
                source_url="https://example.com/1",
            ),
        )

        response = client.get("/signals/search?q=blockchain")
        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) == 0

    def test_returns_422_when_query_missing(
        self, client: TestClient
    ) -> None:
        response = client.get("/signals/search")
        assert response.status_code == 422

    def test_respects_limit_parameter(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        for i in range(5):
            _seed_signal(
                signal_repo,
                url=f"https://example.com/{i}",
                card=SignalCard(
                    title="AI Update",
                    source_domain="example.com",
                    source_url=f"https://example.com/{i}",
                ),
            )

        response = client.get("/signals/search?q=AI&limit=2")
        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) == 2
        assert body["total"] == 5

    def test_search_result_contains_expected_fields(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        _seed_signal(
            signal_repo,
            card=SignalCard(
                title="AI in Healthcare",
                description="Major AI advances",
                source_domain="example.com",
                source_url="https://example.com/1",
                topics=["ai", "healthcare"],
                date="2025-01-15",
                hero_image="https://example.com/hero.jpg",
            ),
        )

        response = client.get("/signals/search?q=AI")
        body = response.json()
        result = body["results"][0]
        assert "signal_id" in result
        assert result["title"] == "AI in Healthcare"
        assert result["description"] == "Major AI advances"
        assert result["topics"] == ["ai", "healthcare"]
        assert result["processing_status"] == "completed"
        assert result["source_domain"] == "example.com"
        assert result["source_url"] == "https://example.com/1"
        assert result["date"] == "2025-01-15"
        assert result["hero_image"] == "https://example.com/hero.jpg"


class TestHeroImageResolution:
    def test_search_returns_local_hero_image_as_servable_path(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        _seed_signal(
            signal_repo,
            card=SignalCard(
                title="AI Article",
                source_domain="example.com",
                source_url="https://example.com/1",
                hero_image="/some/local/path/data/hero-images/abc123.png",
            ),
        )

        response = client.get("/signals/search?q=AI")
        body = response.json()
        assert body["results"][0]["hero_image"] == "/hero-images/abc123.png"

    def test_search_preserves_absolute_url_hero_image(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        _seed_signal(
            signal_repo,
            card=SignalCard(
                title="AI Article",
                source_domain="example.com",
                source_url="https://example.com/1",
                hero_image="https://example.com/hero.jpg",
            ),
        )

        response = client.get("/signals/search?q=AI")
        body = response.json()
        assert body["results"][0]["hero_image"] == "https://example.com/hero.jpg"

    def test_get_signal_returns_local_hero_image_as_servable_path(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        signal_id = _seed_signal(
            signal_repo,
            card=SignalCard(
                title="AI Article",
                source_domain="example.com",
                source_url="https://example.com/1",
                hero_image="/data/hero-images/xyz789.png",
            ),
        )

        response = client.get(f"/signals/{signal_id}")
        body = response.json()
        assert body["card"]["hero_image"] == "/hero-images/xyz789.png"

    def test_get_signal_preserves_absolute_url_hero_image(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        signal_id = _seed_signal(
            signal_repo,
            card=SignalCard(
                title="AI Article",
                source_domain="example.com",
                source_url="https://example.com/1",
                hero_image="https://cdn.example.com/img.jpg",
            ),
        )

        response = client.get(f"/signals/{signal_id}")
        body = response.json()
        assert body["card"]["hero_image"] == "https://cdn.example.com/img.jpg"


class TestRelatedSignals:
    def test_returns_200_with_related_signals(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        id_a = _seed_signal(
            signal_repo,
            url="https://example.com/a",
            card=SignalCard(title="A", source_domain="a.com", source_url="https://a.com"),
            entity_ids=["e1", "e2"],
        )
        _seed_signal(
            signal_repo,
            url="https://example.com/b",
            card=SignalCard(title="B", source_domain="b.com", source_url="https://b.com"),
            entity_ids=["e2", "e3"],
        )

        response = client.get(f"/signals/{id_a}/related")
        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) == 1

    def test_returns_200_empty_when_no_related(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        id_a = _seed_signal(
            signal_repo,
            url="https://example.com/a",
            card=SignalCard(title="A", source_domain="a.com", source_url="https://a.com"),
            entity_ids=["e1"],
        )

        response = client.get(f"/signals/{id_a}/related")
        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) == 0

    def test_returns_404_when_signal_not_found(
        self, client: TestClient
    ) -> None:
        response = client.get("/signals/nonexistent/related")
        assert response.status_code == 404


class TestSignalsByEntity:
    def test_returns_200_with_signals_mentioning_entity(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        _seed_signal(
            signal_repo,
            url="https://example.com/1",
            card=SignalCard(title="A", source_domain="a.com", source_url="https://a.com"),
            entity_ids=["e1", "e2"],
        )
        _seed_signal(
            signal_repo,
            url="https://example.com/2",
            card=SignalCard(title="B", source_domain="b.com", source_url="https://b.com"),
            entity_ids=["e3"],
        )

        response = client.get("/signals/by-entity/e1")
        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) == 1
        assert body["total"] == 1

    def test_returns_200_empty_when_no_signals(
        self, client: TestClient
    ) -> None:
        response = client.get("/signals/by-entity/e99")
        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) == 0
        assert body["total"] == 0

    def test_respects_pagination(
        self, client: TestClient, signal_repo: InMemorySignalRepository
    ) -> None:
        for i in range(5):
            _seed_signal(
                signal_repo,
                url=f"https://example.com/{i}",
                card=SignalCard(
                    title=f"Signal {i}",
                    source_domain="example.com",
                    source_url=f"https://example.com/{i}",
                ),
                entity_ids=["e1"],
            )

        response = client.get("/signals/by-entity/e1?limit=2&offset=1")
        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) == 2
        assert body["total"] == 5
