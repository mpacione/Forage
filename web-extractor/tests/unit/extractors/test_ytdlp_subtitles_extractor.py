"""Tests for yt-dlp subtitles extractor."""

from unittest.mock import patch, MagicMock

import pytest

from web_extractor.extractors.ytdlp_subtitles_extractor import YtDlpSubtitlesExtractor
from web_extractor.models import ExtractionMethod, ExtractionStatus


@pytest.fixture
def extractor():
    return YtDlpSubtitlesExtractor()


@pytest.fixture
def settings(make_settings):
    return make_settings()


SAMPLE_VTT = (
    "WEBVTT\n"
    "\n"
    "00:00:01.000 --> 00:00:04.000\n"
    "Hello world this is a test\n"
    "\n"
    "00:00:05.000 --> 00:00:08.000\n"
    "More content follows here\n"
)


def _make_info_with_subs(vtt_content=SAMPLE_VTT, auto_only=False, no_subs=False):
    info = {
        "title": "Test Video",
        "uploader": "Test Channel",
    }

    if no_subs:
        info["requested_subtitles"] = None
        info["subtitles"] = {}
        info["automatic_captions"] = {}
        return info

    sub_data = {"ext": "vtt", "data": vtt_content}

    if auto_only:
        info["requested_subtitles"] = {"en": sub_data}
        info["subtitles"] = {}
        info["automatic_captions"] = {"en": [sub_data]}
    else:
        info["requested_subtitles"] = {"en": sub_data}
        info["subtitles"] = {"en": [sub_data]}
        info["automatic_captions"] = {}

    return info


class TestExtractionMethod:

    def test_returns_ytdlp_subtitles_method(self, extractor):
        assert extractor.extraction_method == ExtractionMethod.YTDLP_SUBTITLES


class TestYtDlpSubtitlesExtraction:

    @pytest.mark.asyncio
    async def test_manual_subtitles_extracted_and_parsed(self, extractor, settings):
        info = _make_info_with_subs()
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_subtitles_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.SUCCESS
        assert "Hello world" in result.content
        assert "More content" in result.content

    @pytest.mark.asyncio
    async def test_auto_generated_subs_still_extracted(self, extractor, settings):
        info = _make_info_with_subs(auto_only=True)
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_subtitles_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.SUCCESS

    @pytest.mark.asyncio
    async def test_no_subtitles_returns_failed(self, extractor, settings):
        info = _make_info_with_subs(no_subs=True)
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_subtitles_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.FAILED

    @pytest.mark.asyncio
    async def test_title_prepended_to_subtitle_content(self, extractor, settings):
        info = _make_info_with_subs()
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_subtitles_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.content.startswith("# Test Video")

    @pytest.mark.asyncio
    async def test_download_error_returns_failed(self, extractor, settings):
        import yt_dlp

        mock_ydl = MagicMock()
        mock_ydl.extract_info.side_effect = yt_dlp.DownloadError("blocked")

        with patch("web_extractor.extractors.ytdlp_subtitles_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.status == ExtractionStatus.FAILED

    @pytest.mark.asyncio
    async def test_confidence_scales_with_word_count(self, extractor, settings):
        long_vtt = (
            "WEBVTT\n\n"
            + "\n\n".join(
                f"00:00:{i:02d}.000 --> 00:00:{i+1:02d}.000\n"
                + " ".join(f"word{i}_{j}" for j in range(10))
                for i in range(60)
            )
        )
        info = _make_info_with_subs(vtt_content=long_vtt)
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_subtitles_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.metadata.extraction_confidence >= 0.7

    @pytest.mark.asyncio
    async def test_extraction_method_in_metadata(self, extractor, settings):
        info = _make_info_with_subs()
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = info

        with patch("web_extractor.extractors.ytdlp_subtitles_extractor.yt_dlp.YoutubeDL") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)

            result = await extractor.extract(
                "https://www.youtube.com/watch?v=abc123", settings
            )

        assert result.metadata.extraction_method == ExtractionMethod.YTDLP_SUBTITLES
