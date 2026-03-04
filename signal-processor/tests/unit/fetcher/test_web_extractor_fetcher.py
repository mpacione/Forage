from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from src.fetcher.web_extractor_fetcher import WebExtractorContentFetcher


def _make_extraction_result(
    content: str = "# Article\n\nSome content here.",
    word_count: int = 5,
    status: str = "success",
    og_image: str | None = None,
    article_author: str | None = None,
) -> dict:
    return {
        "content": content,
        "status": status,
        "metadata": {
            "word_count": word_count,
            "social_media_preview": {
                "og_image": og_image,
                "article_author": article_author,
            }
            if og_image is not None or article_author is not None
            else None,
        },
    }


class _FakeExtractionResult:
    def __init__(self, data: dict) -> None:
        self.content = data["content"]
        self.status = type("Status", (), {"value": data["status"]})()
        self.metadata = type("Meta", (), {
            "word_count": data["metadata"]["word_count"],
            "social_media_preview": (
                type("SMP", (), {
                    "og_image": data["metadata"]["social_media_preview"]["og_image"],
                    "article_author": data["metadata"]["social_media_preview"]["article_author"],
                })()
                if data["metadata"]["social_media_preview"] is not None
                else None
            ),
        })()


class TestWebExtractorContentFetcher:
    async def test_returns_empty_when_extraction_returns_none(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        fetcher._service.extract_with_metadata = AsyncMock(return_value=(None, {}))
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        result = await fetcher.fetch("https://example.com")

        assert result.markdown == ""
        assert result.word_count == 0
        assert result.token_count == 0

    async def test_returns_empty_when_extraction_status_is_failed(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        failed_result = _FakeExtractionResult(
            _make_extraction_result(content="", word_count=0, status="failed")
        )
        fetcher._service.extract_with_metadata = AsyncMock(return_value=(failed_result, {}))
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        result = await fetcher.fetch("https://example.com")

        assert result.markdown == ""
        assert result.word_count == 0
        assert result.token_count == 0

    async def test_maps_successful_result_to_fetched_content(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        extraction = _FakeExtractionResult(
            _make_extraction_result(
                content="This is test content with several words.",
                word_count=7,
            )
        )
        fetcher._service.extract_with_metadata = AsyncMock(return_value=(extraction, {}))
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        result = await fetcher.fetch("https://example.com")

        assert result.markdown == "This is test content with several words."
        assert result.word_count == 7
        assert result.token_count > 0

    async def test_extracts_hero_image_from_social_media_preview(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        extraction = _FakeExtractionResult(
            _make_extraction_result(
                og_image="https://example.com/image.jpg",
            )
        )
        fetcher._service.extract_with_metadata = AsyncMock(return_value=(extraction, {}))
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        result = await fetcher.fetch("https://example.com")

        assert result.hero_image_url == "https://example.com/image.jpg"

    async def test_extracts_author_from_social_media_preview(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        extraction = _FakeExtractionResult(
            _make_extraction_result(
                article_author="John Doe",
            )
        )
        fetcher._service.extract_with_metadata = AsyncMock(return_value=(extraction, {}))
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        result = await fetcher.fetch("https://example.com")

        assert result.author == "John Doe"

    async def test_handles_missing_social_media_preview(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        extraction = _FakeExtractionResult(
            _make_extraction_result()
        )
        fetcher._service.extract_with_metadata = AsyncMock(return_value=(extraction, {}))
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        result = await fetcher.fetch("https://example.com")

        assert result.hero_image_url is None
        assert result.author is None


class TestFetchDiagnostics:
    async def test_populates_extraction_method_from_metadata(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        extraction = _FakeExtractionResult(
            _make_extraction_result(content="Some content here.", word_count=4)
        )
        fetcher._service.extract_with_metadata = AsyncMock(
            return_value=(extraction, {"final_method": "trafilatura"})
        )
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        result = await fetcher.fetch("https://example.com")

        assert result.extraction_method == "trafilatura"

    async def test_populates_methods_tried_from_metadata(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        extraction = _FakeExtractionResult(
            _make_extraction_result(content="Some content here.", word_count=4)
        )
        fetcher._service.extract_with_metadata = AsyncMock(
            return_value=(
                extraction,
                {"methods_tried": ["readability", "trafilatura"]},
            )
        )
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        result = await fetcher.fetch("https://example.com")

        assert result.methods_tried == ["readability", "trafilatura"]

    async def test_populates_extraction_errors_on_failure(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        failed_result = _FakeExtractionResult(
            _make_extraction_result(content="", word_count=0, status="failed")
        )
        failed_result.errors = ["timeout"]
        failed_result.warnings = []
        fetcher._service.extract_with_metadata = AsyncMock(
            return_value=(failed_result, {"final_method": "brightdata"})
        )
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        result = await fetcher.fetch("https://example.com")

        assert result.extraction_errors == ["timeout"]

    async def test_returns_diagnostics_when_result_is_none(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        fetcher._service.extract_with_metadata = AsyncMock(
            return_value=(
                None,
                {
                    "final_method": "brightdata",
                    "methods_tried": ["readability", "brightdata"],
                },
            )
        )
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        result = await fetcher.fetch("https://example.com")

        assert result.markdown == ""
        assert result.word_count == 0
        assert result.extraction_method == "brightdata"
        assert result.methods_tried == ["readability", "brightdata"]


class TestBrightDataKeyPropagation:
    def test_passes_brightdata_key_to_create_deps(self) -> None:
        with patch(
            "src.fetcher.web_extractor_fetcher._create_web_extractor_deps"
        ) as mock_create:
            mock_create.return_value = (MagicMock(), MagicMock(), {})
            WebExtractorContentFetcher(brightdata_api_key="test-key-abc")
            mock_create.assert_called_once_with(brightdata_api_key="test-key-abc")

    def test_passes_empty_key_by_default(self) -> None:
        with patch(
            "src.fetcher.web_extractor_fetcher._create_web_extractor_deps"
        ) as mock_create:
            mock_create.return_value = (MagicMock(), MagicMock(), {})
            WebExtractorContentFetcher()
            mock_create.assert_called_once_with(brightdata_api_key="")
