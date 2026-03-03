import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from tests.conftest import FakeLLMClient, InMemorySignalRepository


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


class TestGetHealth:
    def test_returns_200(self, client: TestClient) -> None:
        response = client.get("/health")
        assert response.status_code == 200

    def test_returns_healthy_status(self, client: TestClient) -> None:
        response = client.get("/health")
        body = response.json()
        assert body["status"] == "healthy"
