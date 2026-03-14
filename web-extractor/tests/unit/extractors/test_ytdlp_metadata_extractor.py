"""Tests for yt-dlp metadata extractor."""

from unittest.mock import patch, MagicMock

import pytest

from web_extractor.extractors.ytdlp_metadata_extractor import YtDlpMetadataExtractor
from web_extractor.models import ExtractionMethod, ExtractionStatus


@pytest.fixture
def extractor():
    return YtDlpMetadataExtractor()


@pytest.fixture
def settings(make_settings):
    return make_settings()


def _make_info_dict(**overrides):
    defaults = {
        "title": "Test Video Title",
        "description": "This is a detailed description of the test video with enough words to test the confidence calculation properly.",
        "uploader": "Test Channel",
        "upload_date": "20240315",
        "duration": 600,
        "view_count": 50000,
        "tags": ["python", "programming"],
    }
    defaults.update(overrides)
    return defaults


class TestExtractionMethod:

    def test_returns_ytdlp_metadata_method(self, extractor):
        assert extractor.extraction_method == ExtractionMethod.YTDLP_METADATA


class TestYtDlpMetadataExtraction:

    @pytest.mark.asyncio
    async def test_full_metadata_produces_markdown(self, extractor, settings):
        info = _make_info_dict()
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_metadata_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.SUCCESS
        assert "Test Video Title" in result.content
        assert "Test Channel" in result.content
        assert "detailed description" in result.content

    @pytest.mark.asyncio
    async def test_missing_description_still_succeeds(self, extractor, settings):
        info = _make_info_dict(description=None)
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_metadata_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.SUCCESS
        assert "Test Video Title" in result.content

    @pytest.mark.asyncio
    async def test_missing_description_has_lower_confidence(self, extractor, settings):
        info = _make_info_dict(description=None)
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_metadata_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.metadata.extraction_confidence == 0.3

    @pytest.mark.asyncio
    async def test_long_description_has_higher_confidence(self, extractor, settings):
        long_desc = " ".join(["word"] * 250)
        info = _make_info_dict(description=long_desc)
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_metadata_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.metadata.extraction_confidence == 0.4

    @pytest.mark.asyncio
    async def test_download_error_returns_failed(self, extractor, settings):
        import yt_dlp

        mock_ydl = MagicMock()
        mock_ydl.extract_info.side_effect = yt_dlp.DownloadError("blocked")

        with patch("web_extractor.extractors.ytdlp_metadata_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.FAILED

    @pytest.mark.asyncio
    async def test_generic_exception_returns_failed(self, extractor, settings):
        mock_ydl = MagicMock()
        mock_ydl.extract_info.side_effect = RuntimeError("unexpected")

        with patch("web_extractor.extractors.ytdlp_metadata_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.FAILED

    @pytest.mark.asyncio
    async def test_extraction_method_in_metadata(self, extractor, settings):
        info = _make_info_dict()
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_metadata_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.metadata.extraction_method == ExtractionMethod.YTDLP_METADATA
