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

        with patch(
            "src.fetcher.web_extractor_fetcher._extract_og_image_fallback",
            new_callable=AsyncMock,
            return_value=None,
        ):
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

        with patch(
            "src.fetcher.web_extractor_fetcher._extract_og_image_fallback",
            new_callable=AsyncMock,
            return_value=None,
        ):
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

        with patch(
            "src.fetcher.web_extractor_fetcher._extract_og_image_fallback",
            new_callable=AsyncMock,
            return_value=None,
        ):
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

        with patch(
            "src.fetcher.web_extractor_fetcher._extract_og_image_fallback",
            new_callable=AsyncMock,
            return_value=None,
        ):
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


class TestOgImageFallback:
    async def test_uses_fallback_when_web_extractor_returns_no_og_image(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        extraction = _FakeExtractionResult(
            _make_extraction_result(content="Some content here.", word_count=4)
        )
        fetcher._service.extract_with_metadata = AsyncMock(
            return_value=(extraction, {})
        )
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        with patch(
            "src.fetcher.web_extractor_fetcher._extract_og_image_fallback",
            new_callable=AsyncMock,
            return_value="https://example.com/og-fallback.jpg",
        ):
            result = await fetcher.fetch("https://example.com/article")

        assert result.hero_image_url == "https://example.com/og-fallback.jpg"

    async def test_skips_fallback_when_web_extractor_provides_og_image(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        extraction = _FakeExtractionResult(
            _make_extraction_result(
                content="Some content here.",
                word_count=4,
                og_image="https://example.com/from-extractor.jpg",
            )
        )
        fetcher._service.extract_with_metadata = AsyncMock(
            return_value=(extraction, {})
        )
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        with patch(
            "src.fetcher.web_extractor_fetcher._extract_og_image_fallback",
            new_callable=AsyncMock,
        ) as mock_fallback:
            result = await fetcher.fetch("https://example.com/article")

        mock_fallback.assert_not_called()
        assert result.hero_image_url == "https://example.com/from-extractor.jpg"

    async def test_returns_none_when_fallback_also_fails(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        extraction = _FakeExtractionResult(
            _make_extraction_result(content="Some content here.", word_count=4)
        )
        fetcher._service.extract_with_metadata = AsyncMock(
            return_value=(extraction, {})
        )
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        with patch(
            "src.fetcher.web_extractor_fetcher._extract_og_image_fallback",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await fetcher.fetch("https://example.com/article")

        assert result.hero_image_url is None

    async def test_skips_fallback_when_extraction_returns_none(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        fetcher._service.extract_with_metadata = AsyncMock(
            return_value=(None, {})
        )
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        with patch(
            "src.fetcher.web_extractor_fetcher._extract_og_image_fallback",
            new_callable=AsyncMock,
        ) as mock_fallback:
            result = await fetcher.fetch("https://example.com/article")

        mock_fallback.assert_not_called()
        assert result.hero_image_url is None

    async def test_skips_fallback_when_extraction_status_is_failed(self) -> None:
        fetcher = WebExtractorContentFetcher.__new__(WebExtractorContentFetcher)
        fetcher._service = AsyncMock()
        failed = _FakeExtractionResult(
            _make_extraction_result(content="", word_count=0, status="failed")
        )
        fetcher._service.extract_with_metadata = AsyncMock(
            return_value=(failed, {})
        )
        fetcher._settings = None
        import tiktoken
        fetcher._encoding = tiktoken.get_encoding("cl100k_base")

        with patch(
            "src.fetcher.web_extractor_fetcher._extract_og_image_fallback",
            new_callable=AsyncMock,
        ) as mock_fallback:
            result = await fetcher.fetch("https://example.com/article")

        mock_fallback.assert_not_called()
        assert result.hero_image_url is None


class TestExtractOgImageFallback:
    async def test_extracts_image_from_trafilatura_document(self) -> None:
        from src.fetcher.web_extractor_fetcher import _extract_og_image_fallback

        mock_doc = MagicMock()
        mock_doc.image = "https://cdn.example.com/hero.jpg"

        mock_response = MagicMock()
        mock_response.text = "<html><head></head><body></body></html>"
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)

        with patch("src.fetcher.web_extractor_fetcher.httpx.AsyncClient", return_value=mock_client), \
             patch("src.fetcher.web_extractor_fetcher.trafilatura.bare_extraction", return_value=mock_doc):
            result = await _extract_og_image_fallback("https://example.com/article")

        assert result == "https://cdn.example.com/hero.jpg"

    async def test_returns_none_when_trafilatura_returns_no_image(self) -> None:
        from src.fetcher.web_extractor_fetcher import _extract_og_image_fallback

        mock_doc = MagicMock()
        mock_doc.image = None

        mock_response = MagicMock()
        mock_response.text = "<html><head></head><body></body></html>"
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)

        with patch("src.fetcher.web_extractor_fetcher.httpx.AsyncClient", return_value=mock_client), \
             patch("src.fetcher.web_extractor_fetcher.trafilatura.bare_extraction", return_value=mock_doc):
            result = await _extract_og_image_fallback("https://example.com/article")

        assert result is None

    async def test_returns_none_when_trafilatura_returns_none(self) -> None:
        from src.fetcher.web_extractor_fetcher import _extract_og_image_fallback

        mock_response = MagicMock()
        mock_response.text = ""
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)

        with patch("src.fetcher.web_extractor_fetcher.httpx.AsyncClient", return_value=mock_client), \
             patch("src.fetcher.web_extractor_fetcher.trafilatura.bare_extraction", return_value=None):
            result = await _extract_og_image_fallback("https://example.com/article")

        assert result is None

    async def test_returns_none_when_http_request_fails(self) -> None:
        from src.fetcher.web_extractor_fetcher import _extract_og_image_fallback

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(side_effect=Exception("Connection failed"))

        with patch("src.fetcher.web_extractor_fetcher.httpx.AsyncClient", return_value=mock_client):
            result = await _extract_og_image_fallback("https://example.com/article")

        assert result is None

    async def test_returns_none_when_image_is_empty_string(self) -> None:
        from src.fetcher.web_extractor_fetcher import _extract_og_image_fallback

        mock_doc = MagicMock()
        mock_doc.image = ""

        mock_response = MagicMock()
        mock_response.text = "<html></html>"
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)

        with patch("src.fetcher.web_extractor_fetcher.httpx.AsyncClient", return_value=mock_client), \
             patch("src.fetcher.web_extractor_fetcher.trafilatura.bare_extraction", return_value=mock_doc):
            result = await _extract_og_image_fallback("https://example.com/article")

        assert result is None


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
