from __future__ import annotations

from unittest.mock import AsyncMock

import httpx
import pytest

from src.models.signal import ProcessingStatus
from src.pipeline.content_fetching.service import (
    ContentFetchingService,
    DeadURLError,
)
from src.repositories.protocols import FetchedContent
from tests.conftest import InMemorySignalRepository, make_signal


class FakeContentFetcher:
    def __init__(self, content: FetchedContent | None = None) -> None:
        self._content = content or FetchedContent(
            markdown="# Fetched Article\n\nThis is the fetched content with enough words to pass quality gates easily in tests.",
            word_count=100,
            token_count=140,
        )
        self.calls: list[str] = []

    async def fetch(self, url: str) -> FetchedContent:
        self.calls.append(url)
        return self._content


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def content_fetcher() -> FakeContentFetcher:
    return FakeContentFetcher()


@pytest.fixture
def service(
    signal_repo: InMemorySignalRepository,
    content_fetcher: FakeContentFetcher,
) -> ContentFetchingService:
    return ContentFetchingService(
        signal_repo=signal_repo,
        content_fetcher=content_fetcher,
    )


class TestContentFetchingSuccess:
    async def test_updates_signal_status_to_extracted(
        self,
        service: ContentFetchingService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED

    async def test_saves_fetched_markdown_content(
        self,
        service: ContentFetchingService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.raw_markdown == "# Fetched Article\n\nThis is the fetched content with enough words to pass quality gates easily in tests."

    async def test_saves_fetched_word_count(
        self,
        service: ContentFetchingService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.raw_word_count == 100

    async def test_saves_fetched_token_count(
        self,
        service: ContentFetchingService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.raw_token_count == 140


class TestContentFetchingInteraction:
    async def test_fetches_content_using_signal_url(
        self,
        service: ContentFetchingService,
        signal_repo: InMemorySignalRepository,
        content_fetcher: FakeContentFetcher,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "url": "https://techcrunch.com/2026/02/28/big-news",
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert content_fetcher.calls == ["https://techcrunch.com/2026/02/28/big-news"]

    async def test_saves_custom_fetched_content(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        custom_content = FetchedContent(
            markdown="# Custom Content\n\nLots of interesting data here.",
            word_count=100,
            token_count=140,
        )
        fetcher = FakeContentFetcher(content=custom_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.raw_markdown == "# Custom Content\n\nLots of interesting data here."
        assert updated.raw_word_count == 100
        assert updated.raw_token_count == 140


class TestContentFetchingHeroImage:
    async def test_saves_hero_image_url_from_fetched_content(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        content_with_image = FetchedContent(
            markdown="# Article\n\nContent here.",
            word_count=100,
            token_count=140,
            hero_image_url="https://example.com/hero.jpg",
        )
        fetcher = FakeContentFetcher(content=content_with_image)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.hero_image_url == "https://example.com/hero.jpg"

    async def test_saves_none_hero_image_when_not_present(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        content_without_image = FetchedContent(
            markdown="# Article\n\nContent here.",
            word_count=100,
            token_count=140,
        )
        fetcher = FakeContentFetcher(content=content_without_image)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.hero_image_url is None


class TestContentFetchingAuthor:
    async def test_saves_author_from_fetched_content(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        content_with_author = FetchedContent(
            markdown="# Article\n\nContent here.",
            word_count=100,
            token_count=140,
            author="Jane Doe",
        )
        fetcher = FakeContentFetcher(content=content_with_author)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.author == "Jane Doe"

    async def test_saves_none_author_when_not_present(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        content_without_author = FetchedContent(
            markdown="# Article\n\nContent here.",
            word_count=100,
            token_count=140,
        )
        fetcher = FakeContentFetcher(content=content_without_author)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.author is None


class TestContentFetchingEmptyContent:
    async def test_raises_when_word_count_is_zero(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        empty_content = FetchedContent(
            markdown="",
            word_count=0,
            token_count=0,
        )
        fetcher = FakeContentFetcher(content=empty_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match="empty content"):
            await service.process(signal)

    async def test_raises_when_markdown_is_whitespace_only(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        whitespace_content = FetchedContent(
            markdown="   \n  ",
            word_count=0,
            token_count=0,
        )
        fetcher = FakeContentFetcher(content=whitespace_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match="empty content"):
            await service.process(signal)

    async def test_does_not_update_status_when_content_is_empty(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        empty_content = FetchedContent(
            markdown="",
            word_count=0,
            token_count=0,
        )
        fetcher = FakeContentFetcher(content=empty_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        with pytest.raises(ValueError):
            await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.PENDING


class TestContentFetchingRedirectDetection:
    async def test_raises_when_redirect_detected(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        redirected_content = FetchedContent(
            markdown="# Some Content\n\nRedirected landing page.",
            word_count=100,
            token_count=140,
            redirect_detected=True,
        )
        fetcher = FakeContentFetcher(content=redirected_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match="redirect"):
            await service.process(signal)

    async def test_processes_normally_when_no_redirect(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        normal_content = FetchedContent(
            markdown="# Good Article\n\nPlenty of real content here.",
            word_count=100,
            token_count=140,
            redirect_detected=False,
        )
        fetcher = FakeContentFetcher(content=normal_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED


class TestContentFetchingDiagnosticErrorMessages:
    async def test_empty_content_error_includes_extraction_method(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        empty_content = FetchedContent(
            markdown="",
            word_count=0,
            token_count=0,
            extraction_method="trafilatura",
        )
        fetcher = FakeContentFetcher(content=empty_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match="method=trafilatura"):
            await service.process(signal)

    async def test_empty_content_error_includes_methods_tried(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        empty_content = FetchedContent(
            markdown="",
            word_count=0,
            token_count=0,
            methods_tried=["readability", "trafilatura"],
        )
        fetcher = FakeContentFetcher(content=empty_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match=r"tried=.*readability"):
            await service.process(signal)

    async def test_empty_content_error_includes_extraction_errors(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        empty_content = FetchedContent(
            markdown="",
            word_count=0,
            token_count=0,
            extraction_errors=["timeout", "parse_failed"],
        )
        fetcher = FakeContentFetcher(content=empty_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match=r"errors=.*timeout"):
            await service.process(signal)

    async def test_error_graceful_when_no_diagnostics(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        empty_content = FetchedContent(
            markdown="",
            word_count=0,
            token_count=0,
        )
        fetcher = FakeContentFetcher(content=empty_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match="empty content"):
            await service.process(signal)


class TestContentFetchingMinimumWordCount:
    async def test_raises_when_word_count_below_minimum(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        thin_content = FetchedContent(
            markdown="Short content.",
            word_count=20,
            token_count=28,
        )
        fetcher = FakeContentFetcher(content=thin_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match="insufficient content"):
            await service.process(signal)

    async def test_accepts_word_count_at_minimum_boundary(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        boundary_content = FetchedContent(
            markdown="# Article at boundary\n\nExactly enough words.",
            word_count=50,
            token_count=70,
        )
        fetcher = FakeContentFetcher(content=boundary_content)
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "raw_markdown": "",
            "raw_word_count": 0,
            "raw_token_count": 0,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED


class TestPreflightURLCheck:
    async def test_raises_dead_url_error_when_head_returns_404(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        mock_http = AsyncMock(spec=httpx.AsyncClient)
        mock_http.head.return_value = httpx.Response(
            status_code=404, request=httpx.Request("HEAD", "https://example.com/gone")
        )
        fetcher = FakeContentFetcher()
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
            http_client=mock_http,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "url": "https://example.com/gone",
        })
        await signal_repo.create(signal)

        with pytest.raises(DeadURLError, match="404"):
            await service.process(signal)

        assert len(fetcher.calls) == 0

    async def test_raises_dead_url_error_when_head_returns_410(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        mock_http = AsyncMock(spec=httpx.AsyncClient)
        mock_http.head.return_value = httpx.Response(
            status_code=410, request=httpx.Request("HEAD", "https://example.com/old")
        )
        fetcher = FakeContentFetcher()
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
            http_client=mock_http,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "url": "https://example.com/old",
        })
        await signal_repo.create(signal)

        with pytest.raises(DeadURLError, match="410"):
            await service.process(signal)

        assert len(fetcher.calls) == 0

    async def test_proceeds_when_head_returns_200(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        mock_http = AsyncMock(spec=httpx.AsyncClient)
        mock_http.head.return_value = httpx.Response(
            status_code=200, request=httpx.Request("HEAD", "https://example.com/live")
        )
        fetcher = FakeContentFetcher()
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
            http_client=mock_http,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "url": "https://example.com/live",
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert len(fetcher.calls) == 1
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED

    async def test_proceeds_when_head_request_times_out(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        mock_http = AsyncMock(spec=httpx.AsyncClient)
        mock_http.head.side_effect = httpx.TimeoutException("connection timed out")
        fetcher = FakeContentFetcher()
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
            http_client=mock_http,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "url": "https://example.com/slow",
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert len(fetcher.calls) == 1
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED

    async def test_proceeds_when_head_request_connection_fails(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        mock_http = AsyncMock(spec=httpx.AsyncClient)
        mock_http.head.side_effect = httpx.ConnectError("connection refused")
        fetcher = FakeContentFetcher()
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
            http_client=mock_http,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "url": "https://example.com/down",
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert len(fetcher.calls) == 1
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED

    async def test_skips_preflight_for_youtube_urls(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        mock_http = AsyncMock(spec=httpx.AsyncClient)
        fetcher = FakeContentFetcher()
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
            http_client=mock_http,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        mock_http.head.assert_not_called()
        assert len(fetcher.calls) == 1
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED

    async def test_skips_preflight_when_no_http_client_provided(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        fetcher = FakeContentFetcher()
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "url": "https://example.com/article",
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert len(fetcher.calls) == 1
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED

    async def test_proceeds_when_head_returns_403_antibot(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        mock_http = AsyncMock(spec=httpx.AsyncClient)
        mock_http.head.return_value = httpx.Response(
            status_code=403,
            request=httpx.Request("HEAD", "https://example.com/protected"),
        )
        fetcher = FakeContentFetcher()
        service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=fetcher,
            http_client=mock_http,
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.PENDING,
            "url": "https://example.com/protected",
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert len(fetcher.calls) == 1
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.EXTRACTED
