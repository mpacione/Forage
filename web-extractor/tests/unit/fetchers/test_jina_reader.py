"""Tests for Jina Reader HTTP fetcher."""

from unittest.mock import AsyncMock, patch, MagicMock

import httpx
import pytest

from web_extractor.fetchers.jina_reader import fetch_via_jina, JinaReaderResult


class TestJinaReaderSuccess:

    async def test_returns_markdown_on_successful_fetch(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "# Article Title\n\nThis is article content."

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com/article")

        assert result.content == "# Article Title\n\nThis is article content."

    async def test_word_count_populated_on_success(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "one two three four five"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com")

        assert result.word_count == 5

    async def test_records_response_time(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "content"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com")

        assert result.response_time_ms >= 0

    async def test_failure_mode_is_none_on_success(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "content"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com")

        assert result.failure_mode is None


class TestJinaReaderHeaders:

    async def test_sends_authorization_header_when_api_key_provided(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "content"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            await fetch_via_jina("https://example.com", api_key="jina_test_key")

        call_kwargs = mock_client.get.call_args
        headers = call_kwargs.kwargs.get("headers", call_kwargs[1].get("headers", {}))
        assert headers.get("Authorization") == "Bearer jina_test_key"

    async def test_sends_accept_markdown_header(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "content"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            await fetch_via_jina("https://example.com")

        call_kwargs = mock_client.get.call_args
        headers = call_kwargs.kwargs.get("headers", call_kwargs[1].get("headers", {}))
        assert headers.get("Accept") == "text/markdown"

    async def test_sends_no_cache_header(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "content"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            await fetch_via_jina("https://example.com")

        call_kwargs = mock_client.get.call_args
        headers = call_kwargs.kwargs.get("headers", call_kwargs[1].get("headers", {}))
        assert headers.get("X-No-Cache") == "true"

    async def test_skips_auth_header_when_no_api_key(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "content"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            await fetch_via_jina("https://example.com", api_key=None)

        call_kwargs = mock_client.get.call_args
        headers = call_kwargs.kwargs.get("headers", call_kwargs[1].get("headers", {}))
        assert "Authorization" not in headers


class TestJinaReaderUrlConstruction:

    async def test_constructs_correct_jina_url(self):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "content"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            await fetch_via_jina(
                "https://example.com/article",
                base_url="https://r.jina.ai/",
            )

        call_args = mock_client.get.call_args
        requested_url = call_args.args[0] if call_args.args else call_args.kwargs.get("url", "")
        assert requested_url == "https://r.jina.ai/https://example.com/article"


class TestJinaReaderFailures:

    async def test_returns_none_content_on_http_error(self):
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com")

        assert result.content is None
        assert result.word_count == 0

    async def test_returns_none_content_on_timeout(self):
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=httpx.TimeoutException("timed out"))
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com")

        assert result.content is None
        assert result.word_count == 0

    async def test_returns_none_content_on_connection_error(self):
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=httpx.ConnectError("connection refused"))
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com")

        assert result.content is None
        assert result.word_count == 0


class TestJinaReaderFailureModes:

    async def test_returns_failure_mode_timeout_on_timeout(self):
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=httpx.TimeoutException("timed out"))
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com")

        assert result.failure_mode == "timeout"

    async def test_returns_failure_mode_anti_bot_block_on_403(self):
        mock_response = MagicMock()
        mock_response.status_code = 403
        mock_response.text = "Forbidden"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com")

        assert result.failure_mode == "anti_bot_block"

    async def test_returns_failure_mode_http_error_on_500(self):
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Server Error"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com")

        assert result.failure_mode == "http_error"

    async def test_returns_status_code_on_http_error(self):
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_response.text = "Rate limited"

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)

        with patch("web_extractor.fetchers.jina_reader.httpx.AsyncClient", return_value=mock_client):
            result = await fetch_via_jina("https://example.com")

        assert result.status_code == 429
