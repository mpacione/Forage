from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.fetcher.httpx_fetcher import HttpxContentFetcher

SAMPLE_HTML = """
<!DOCTYPE html>
<html>
<head><title>Test Article</title></head>
<body>
<article>
<h1>Big News in Tech</h1>
<p>Artificial intelligence continues to reshape the technology landscape.
Companies are investing heavily in large language models and autonomous systems.</p>
<p>Experts predict significant breakthroughs in the coming years.</p>
</article>
<nav><a href="/other">Other page</a></nav>
<footer>Copyright 2026</footer>
</body>
</html>
"""

EXTRACTED_TEXT = (
    "# Big News in Tech\n\n"
    "Artificial intelligence continues to reshape the technology landscape. "
    "Companies are investing heavily in large language models and autonomous systems.\n\n"
    "Experts predict significant breakthroughs in the coming years."
)


class TestHttpxContentFetcherSuccess:
    async def test_returns_extracted_markdown(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_response = AsyncMock()
        mock_response.text = SAMPLE_HTML
        mock_response.raise_for_status = lambda: None

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient") as mock_client_cls,
            patch("src.fetcher.httpx_fetcher.trafilatura.extract", return_value=EXTRACTED_TEXT),
        ):
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_response
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            result = await fetcher.fetch("https://example.com/article")

        assert result.markdown == EXTRACTED_TEXT

    async def test_calculates_word_count(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_response = AsyncMock()
        mock_response.text = SAMPLE_HTML
        mock_response.raise_for_status = lambda: None

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient") as mock_client_cls,
            patch("src.fetcher.httpx_fetcher.trafilatura.extract", return_value=EXTRACTED_TEXT),
        ):
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_response
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            result = await fetcher.fetch("https://example.com/article")

        expected_word_count = len(EXTRACTED_TEXT.split())
        assert result.word_count == expected_word_count

    async def test_calculates_token_count(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_response = AsyncMock()
        mock_response.text = SAMPLE_HTML
        mock_response.raise_for_status = lambda: None

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient") as mock_client_cls,
            patch("src.fetcher.httpx_fetcher.trafilatura.extract", return_value=EXTRACTED_TEXT),
        ):
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_response
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            result = await fetcher.fetch("https://example.com/article")

        assert result.token_count > 0
        assert result.token_count >= result.word_count

    async def test_passes_url_to_httpx(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_response = AsyncMock()
        mock_response.text = SAMPLE_HTML
        mock_response.raise_for_status = lambda: None

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient") as mock_client_cls,
            patch("src.fetcher.httpx_fetcher.trafilatura.extract", return_value=EXTRACTED_TEXT),
        ):
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_response
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            await fetcher.fetch("https://techcrunch.com/story")

        mock_client.get.assert_called_once_with("https://techcrunch.com/story")


class TestHttpxContentFetcherEdgeCases:
    async def test_returns_empty_content_when_extraction_fails(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_response = AsyncMock()
        mock_response.text = "<html><body></body></html>"
        mock_response.raise_for_status = lambda: None

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient") as mock_client_cls,
            patch("src.fetcher.httpx_fetcher.trafilatura.extract", return_value=None),
        ):
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_response
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            result = await fetcher.fetch("https://example.com/empty")

        assert result.markdown == ""
        assert result.word_count == 0
        assert result.token_count == 0

    async def test_raises_on_http_error(self) -> None:
        import httpx

        fetcher = HttpxContentFetcher()
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "404 Not Found",
            request=httpx.Request("GET", "https://example.com/missing"),
            response=httpx.Response(404),
        )

        with patch("src.fetcher.httpx_fetcher.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_response
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            with pytest.raises(httpx.HTTPStatusError):
                await fetcher.fetch("https://example.com/missing")
