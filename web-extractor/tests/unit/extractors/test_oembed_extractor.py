"""Tests for oEmbed YouTube extractor."""

from unittest.mock import AsyncMock, patch, MagicMock

import httpx
import pytest

from web_extractor.extractors.oembed_extractor import OEmbedExtractor
from web_extractor.models import ExtractionMethod, ExtractionStatus


@pytest.fixture
def extractor():
    return OEmbedExtractor()


@pytest.fixture
def settings(make_settings):
    return make_settings()


class TestExtractionMethod:

    def test_returns_oembed_method(self, extractor):
        assert extractor.extraction_method == ExtractionMethod.OEMBED


class TestOEmbedExtraction:

    @pytest.mark.asyncio
    async def test_successful_extraction_includes_title_and_author(
        self, extractor, settings
    ):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "title": "My Great Video",
            "author_name": "Test Channel",
            "type": "video",
        }

        with patch("web_extractor.extractors.oembed_extractor.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.SUCCESS
        assert "My Great Video" in result.content
        assert "Test Channel" in result.content

    @pytest.mark.asyncio
    async def test_missing_author_returns_title_only(self, extractor, settings):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "title": "My Great Video",
            "type": "video",
        }

        with patch("web_extractor.extractors.oembed_extractor.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.SUCCESS
        assert "My Great Video" in result.content

    @pytest.mark.asyncio
    async def test_404_response_returns_failed(self, extractor, settings):
        mock_response = MagicMock()
        mock_response.status_code = 404

        with patch("web_extractor.extractors.oembed_extractor.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.FAILED

    @pytest.mark.asyncio
    async def test_timeout_returns_failed(self, extractor, settings):
        with patch("web_extractor.extractors.oembed_extractor.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(side_effect=httpx.TimeoutException("timeout"))
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.FAILED

    @pytest.mark.asyncio
    async def test_confidence_is_low_for_minimal_content(self, extractor, settings):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "title": "Video Title",
            "author_name": "Author",
        }

        with patch("web_extractor.extractors.oembed_extractor.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.metadata.extraction_confidence == 0.15

    @pytest.mark.asyncio
    async def test_extraction_method_in_metadata(self, extractor, settings):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "title": "Video Title",
            "author_name": "Author",
        }

        with patch("web_extractor.extractors.oembed_extractor.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client_cls.return_value = mock_client

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.metadata.extraction_method == ExtractionMethod.OEMBED
