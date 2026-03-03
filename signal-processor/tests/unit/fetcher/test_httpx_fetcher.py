from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from trafilatura.settings import Document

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


def _make_document(
    text: str | None = EXTRACTED_TEXT,
    image: str | None = None,
    author: str | None = None,
) -> Document:
    return Document(text=text, image=image, author=author)


def _make_httpx_mock(html: str = SAMPLE_HTML) -> tuple[AsyncMock, AsyncMock]:
    mock_response = AsyncMock()
    mock_response.text = html
    mock_response.raise_for_status = lambda: None

    mock_client = AsyncMock()
    mock_client.get.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    return mock_client, mock_response


class TestHttpxContentFetcherSuccess:
    async def test_returns_extracted_markdown(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock()

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client),
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=_make_document()),
        ):
            result = await fetcher.fetch("https://example.com/article")

        assert result.markdown == EXTRACTED_TEXT

    async def test_calculates_word_count(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock()

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client),
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=_make_document()),
        ):
            result = await fetcher.fetch("https://example.com/article")

        expected_word_count = len(EXTRACTED_TEXT.split())
        assert result.word_count == expected_word_count

    async def test_calculates_token_count(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock()

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client),
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=_make_document()),
        ):
            result = await fetcher.fetch("https://example.com/article")

        assert result.token_count > 0
        assert result.token_count >= result.word_count

    async def test_passes_url_to_httpx(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock()

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client),
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=_make_document()),
        ):
            await fetcher.fetch("https://techcrunch.com/story")

        mock_client.get.assert_called_once_with("https://techcrunch.com/story")


class TestHttpxContentFetcherHeroImage:
    async def test_returns_hero_image_url_from_og_metadata(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock()
        doc = _make_document(image="https://example.com/hero.jpg")

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client),
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=doc),
        ):
            result = await fetcher.fetch("https://example.com/article")

        assert result.hero_image_url == "https://example.com/hero.jpg"

    async def test_returns_none_hero_image_when_no_og_tag(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock()
        doc = _make_document(image=None)

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client),
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=doc),
        ):
            result = await fetcher.fetch("https://example.com/article")

        assert result.hero_image_url is None


class TestHttpxContentFetcherAuthor:
    async def test_returns_author_from_trafilatura_metadata(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock()
        doc = _make_document(author="Jane Doe")

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client),
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=doc),
        ):
            result = await fetcher.fetch("https://example.com/article")

        assert result.author == "Jane Doe"

    async def test_returns_none_author_when_not_in_metadata(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock()
        doc = _make_document(author=None)

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client),
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=doc),
        ):
            result = await fetcher.fetch("https://example.com/article")

        assert result.author is None


class TestHttpxContentFetcherRedirects:
    async def test_creates_client_with_follow_redirects_enabled(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock()

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client) as mock_constructor,
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=_make_document()),
        ):
            await fetcher.fetch("https://t.co/abc123")

        mock_constructor.assert_called_once_with(follow_redirects=True)


class TestHttpxContentFetcherEdgeCases:
    async def test_returns_empty_content_when_extraction_fails(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock("<html><body></body></html>")

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client),
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=None),
        ):
            result = await fetcher.fetch("https://example.com/empty")

        assert result.markdown == ""
        assert result.word_count == 0
        assert result.token_count == 0
        assert result.hero_image_url is None

    async def test_returns_empty_content_when_text_is_none(self) -> None:
        fetcher = HttpxContentFetcher()
        mock_client, _ = _make_httpx_mock()
        doc = _make_document(text=None, image="https://example.com/hero.jpg")

        with (
            patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client),
            patch("src.fetcher.httpx_fetcher.trafilatura.bare_extraction", return_value=doc),
        ):
            result = await fetcher.fetch("https://example.com/empty")

        assert result.markdown == ""
        assert result.word_count == 0
        assert result.token_count == 0
        assert result.hero_image_url == "https://example.com/hero.jpg"

    async def test_raises_on_http_error(self) -> None:
        import httpx

        fetcher = HttpxContentFetcher()
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "404 Not Found",
            request=httpx.Request("GET", "https://example.com/missing"),
            response=httpx.Response(404),
        )

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("src.fetcher.httpx_fetcher.httpx.AsyncClient", return_value=mock_client):
            with pytest.raises(httpx.HTTPStatusError):
                await fetcher.fetch("https://example.com/missing")
