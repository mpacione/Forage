"""Tests for V2 extraction pipeline (smart router)."""

from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

import pytest

from web_extractor.models import ExtractionResult, ExtractionStatus, ExtractionMethod, ContentMetadata
from web_extractor.fetchers.jina_reader import JinaReaderResult
from web_extractor.utils.content_validator import ValidationResult


def _make_good_content(word_count: int = 200) -> str:
    return " ".join(["substantial"] * word_count)


def _make_error_page_content() -> str:
    return "Page not found. The page you were looking for does not exist."


def _make_thin_content() -> str:
    return " ".join(["word"] * 30)


def _make_extraction_result(
    content: str = "",
    word_count: int | None = None,
    method: ExtractionMethod = ExtractionMethod.TRAFILATURA,
    status: ExtractionStatus = ExtractionStatus.SUCCESS,
) -> ExtractionResult:
    if word_count is None:
        word_count = len(content.split())
    return ExtractionResult(
        metadata=ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=method,
            methods_tried=[method],
            word_count=word_count,
            character_count=len(content),
            extraction_confidence=0.8,
        ),
        content=content,
        status=status,
        errors=[],
        warnings=[],
        response_time_ms=100,
    )


class TestContentTypeRouting:

    async def test_youtube_url_routes_to_transcript_api(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()

        good_content = _make_good_content()
        yt_result = _make_extraction_result(
            content=good_content,
            method=ExtractionMethod.YOUTUBE_TRANSCRIPT,
        )

        with patch.object(pipeline, "_try_youtube_transcript", new_callable=AsyncMock) as mock_yt:
            mock_yt.return_value = yt_result
            with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
                result, metadata = await pipeline.extract(
                    "https://www.youtube.com/watch?v=abc123", settings
                )
                mock_yt.assert_called_once()
                mock_traf.assert_not_called()

        assert result is not None
        assert result.status == ExtractionStatus.SUCCESS

    async def test_pdf_url_routes_to_pdf_handler(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()

        good_content = _make_good_content()
        pdf_result = _make_extraction_result(
            content=good_content,
            method=ExtractionMethod.PDF_EXTRACTION,
        )

        with patch.object(pipeline, "_try_pdf_extraction", new_callable=AsyncMock) as mock_pdf:
            mock_pdf.return_value = pdf_result
            with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
                result, metadata = await pipeline.extract(
                    "https://example.com/paper.pdf", settings
                )
                mock_pdf.assert_called_once()
                mock_traf.assert_not_called()

    async def test_normal_url_routes_through_standard_pipeline(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()

        good_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = _make_extraction_result(content=good_content)
            with patch.object(pipeline, "_try_youtube_transcript", new_callable=AsyncMock) as mock_yt:
                result, metadata = await pipeline.extract(
                    "https://example.com/article", settings
                )
                mock_traf.assert_called_once()
                mock_yt.assert_not_called()


class TestTrafilaturaTier:

    async def test_trafilatura_success_returns_result(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()

        good_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = _make_extraction_result(content=good_content)
            result, metadata = await pipeline.extract("https://example.com", settings)

        assert result is not None
        assert result.status == ExtractionStatus.SUCCESS
        assert result.content == good_content

    async def test_successful_trafilatura_stops_pipeline(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()

        good_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = _make_extraction_result(content=good_content)
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                    result, metadata = await pipeline.extract("https://example.com", settings)
                    mock_jina.assert_not_called()
                    mock_bd.assert_not_called()

    async def test_trafilatura_empty_content_triggers_jina(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="test_key")

        good_jina_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = _make_extraction_result(
                    content=good_jina_content,
                    method=ExtractionMethod.JINA_READER,
                )
                result, metadata = await pipeline.extract("https://example.com", settings)
                mock_jina.assert_called_once()

        assert result is not None
        assert result.content == good_jina_content

    async def test_trafilatura_error_page_triggers_wayback(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="test_key")

        error_content = _make_error_page_content()
        good_wayback = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = _make_extraction_result(content=error_content)
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                    with patch.object(pipeline, "_try_wayback", new_callable=AsyncMock) as mock_wb:
                        mock_wb.return_value = _make_extraction_result(content=good_wayback)
                        result, metadata = await pipeline.extract("https://example.com", settings)
                        mock_jina.assert_not_called()
                        mock_bd.assert_not_called()
                        mock_wb.assert_called_once()

    async def test_trafilatura_thin_content_triggers_jina(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="test_key")

        thin_content = _make_thin_content()
        good_jina = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = _make_extraction_result(content=thin_content)
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = _make_extraction_result(
                    content=good_jina,
                    method=ExtractionMethod.JINA_READER,
                )
                result, metadata = await pipeline.extract("https://example.com", settings)
                mock_jina.assert_called_once()


class TestJinaReaderTier:

    async def test_jina_success_returns_result(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="test_key")

        good_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = _make_extraction_result(
                    content=good_content,
                    method=ExtractionMethod.JINA_READER,
                )
                result, metadata = await pipeline.extract("https://example.com", settings)

        assert result is not None
        assert result.content == good_content

    async def test_jina_error_page_triggers_wayback(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="test_key")

        error_content = _make_error_page_content()
        good_wayback = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = _make_extraction_result(content=error_content)
                with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                    with patch.object(pipeline, "_try_wayback", new_callable=AsyncMock) as mock_wb:
                        mock_wb.return_value = _make_extraction_result(content=good_wayback)
                        result, metadata = await pipeline.extract("https://example.com", settings)
                        mock_bd.assert_not_called()
                        mock_wb.assert_called_once()

    async def test_jina_timeout_triggers_brightdata(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="test_key", brightdata_api_key="bd_key")

        good_bd_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = None
                with patch.object(pipeline, "_get_last_jina_failure_mode", return_value="timeout"):
                    with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                        mock_bd.return_value = _make_extraction_result(
                            content=good_bd_content,
                            method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                        )
                        result, metadata = await pipeline.extract("https://example.com", settings)
                        mock_bd.assert_called_once()

    async def test_jina_skipped_when_no_api_key(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key=None, brightdata_api_key="bd_key")

        good_bd_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                    mock_bd.return_value = _make_extraction_result(
                        content=good_bd_content,
                        method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                    )
                    result, metadata = await pipeline.extract("https://example.com", settings)
                    mock_jina.assert_not_called()
                    mock_bd.assert_called_once()


class TestBrightDataTier:

    async def test_brightdata_success_returns_result(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key", brightdata_api_key="bd_key")

        good_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = None
                with patch.object(pipeline, "_get_last_jina_failure_mode", return_value="timeout"):
                    with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                        mock_bd.return_value = _make_extraction_result(
                            content=good_content,
                            method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                        )
                        result, metadata = await pipeline.extract("https://example.com", settings)

        assert result is not None
        assert result.content == good_content

    async def test_brightdata_error_page_triggers_wayback(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key", brightdata_api_key="bd_key")

        error_content = _make_error_page_content()
        good_wayback = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = None
                with patch.object(pipeline, "_get_last_jina_failure_mode", return_value="timeout"):
                    with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                        mock_bd.return_value = _make_extraction_result(content=error_content)
                        with patch.object(pipeline, "_try_wayback", new_callable=AsyncMock) as mock_wb:
                            mock_wb.return_value = _make_extraction_result(content=good_wayback)
                            result, metadata = await pipeline.extract("https://example.com", settings)
                            mock_wb.assert_called_once()

    async def test_brightdata_skipped_when_no_api_key(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key", brightdata_api_key=None)

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = None
                with patch.object(pipeline, "_get_last_jina_failure_mode", return_value="timeout"):
                    with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                        with patch.object(pipeline, "_try_wayback", new_callable=AsyncMock) as mock_wb:
                            mock_wb.return_value = None
                            result, metadata = await pipeline.extract("https://example.com", settings)
                            mock_bd.assert_not_called()


class TestWaybackTier:

    async def test_wayback_is_always_final_fallback(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key", brightdata_api_key="bd_key")

        good_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = None
                with patch.object(pipeline, "_get_last_jina_failure_mode", return_value="timeout"):
                    with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                        mock_bd.return_value = None
                        with patch.object(pipeline, "_try_wayback", new_callable=AsyncMock) as mock_wb:
                            mock_wb.return_value = _make_extraction_result(content=good_content)
                            result, metadata = await pipeline.extract("https://example.com", settings)
                            mock_wb.assert_called_once()

        assert result is not None

    async def test_wayback_failure_returns_none(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key", brightdata_api_key="bd_key")

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = None
                with patch.object(pipeline, "_get_last_jina_failure_mode", return_value="timeout"):
                    with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                        mock_bd.return_value = None
                        with patch.object(pipeline, "_try_wayback", new_callable=AsyncMock) as mock_wb:
                            mock_wb.return_value = None
                            result, metadata = await pipeline.extract("https://example.com", settings)

        assert result is None


class TestWaybackBeforeBrightData:

    async def test_tries_wayback_before_brightdata_when_jina_fails(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key", brightdata_api_key="bd_key")

        thin_content = _make_thin_content()
        good_wayback = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = _make_extraction_result(content=thin_content)
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = _make_extraction_result(content=thin_content)
                with patch.object(pipeline, "_try_wayback", new_callable=AsyncMock) as mock_wb:
                    mock_wb.return_value = _make_extraction_result(content=good_wayback)
                    with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                        result, metadata = await pipeline.extract("https://example.com/article", settings)
                        mock_bd.assert_not_called()
                        mock_wb.assert_called_once()

        assert result is not None
        assert result.content == good_wayback

    async def test_falls_through_to_brightdata_when_wayback_also_fails(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key", brightdata_api_key="bd_key")

        good_bd_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = None
                with patch.object(pipeline, "_get_last_jina_failure_mode", return_value=None):
                    with patch.object(pipeline, "_try_wayback", new_callable=AsyncMock) as mock_wb:
                        mock_wb.return_value = None
                        with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                            mock_bd.return_value = _make_extraction_result(
                                content=good_bd_content,
                                method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                            )
                            result, metadata = await pipeline.extract("https://example.com", settings)
                            mock_bd.assert_called_once()

        assert result is not None
        assert result.content == good_bd_content

    async def test_wayback_middle_tier_recorded_in_metadata(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key", brightdata_api_key="bd_key")

        good_wayback = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = None
                with patch.object(pipeline, "_get_last_jina_failure_mode", return_value=None):
                    with patch.object(pipeline, "_try_wayback", new_callable=AsyncMock) as mock_wb:
                        mock_wb.return_value = _make_extraction_result(content=good_wayback)
                        result, metadata = await pipeline.extract("https://example.com", settings)

        assert metadata["final_method"] == "wayback_middle_tier"
        assert "wayback_middle_tier" in metadata["methods_tried"]


class TestPipelineMetadata:

    async def test_metadata_tracks_all_methods_tried(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key", brightdata_api_key="bd_key")

        good_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = None
                with patch.object(pipeline, "_get_last_jina_failure_mode", return_value="timeout"):
                    with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                        mock_bd.return_value = _make_extraction_result(
                            content=good_content,
                            method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                        )
                        result, metadata = await pipeline.extract("https://example.com", settings)

        assert "methods_tried" in metadata
        assert "trafilatura" in metadata["methods_tried"]
        assert "jina_reader" in metadata["methods_tried"]
        assert "brightdata_markdown" in metadata["methods_tried"]

    async def test_metadata_records_final_method(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key")

        good_content = _make_good_content()

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = _make_extraction_result(
                    content=good_content,
                    method=ExtractionMethod.JINA_READER,
                )
                result, metadata = await pipeline.extract("https://example.com", settings)

        assert metadata["final_method"] == "jina_reader"

    async def test_pipeline_returns_none_when_all_tiers_fail(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings(jina_api_key="key", brightdata_api_key="bd_key")

        with patch.object(pipeline, "_try_trafilatura", new_callable=AsyncMock) as mock_traf:
            mock_traf.return_value = None
            with patch.object(pipeline, "_try_jina_reader", new_callable=AsyncMock) as mock_jina:
                mock_jina.return_value = None
                with patch.object(pipeline, "_get_last_jina_failure_mode", return_value="timeout"):
                    with patch.object(pipeline, "_try_brightdata", new_callable=AsyncMock) as mock_bd:
                        mock_bd.return_value = None
                        with patch.object(pipeline, "_try_wayback", new_callable=AsyncMock) as mock_wb:
                            mock_wb.return_value = None
                            result, metadata = await pipeline.extract("https://example.com", settings)

        assert result is None
        assert len(metadata["methods_tried"]) > 0


class TestYouTubeFallbackChain:

    async def test_tier1_succeeds_skips_remaining_tiers(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()
        good_content = _make_good_content()

        with patch.object(pipeline, "_try_youtube_transcript", new_callable=AsyncMock) as mock_t1:
            mock_t1.return_value = _make_extraction_result(
                content=good_content, method=ExtractionMethod.YOUTUBE_TRANSCRIPT
            )
            with patch.object(pipeline, "_try_ytdlp_subtitles", new_callable=AsyncMock) as mock_t2:
                with patch.object(pipeline, "_try_ytdlp_metadata", new_callable=AsyncMock) as mock_t3:
                    with patch.object(pipeline, "_try_oembed", new_callable=AsyncMock) as mock_t4:
                        result, metadata = await pipeline.extract(
                            "https://www.youtube.com/watch?v=abc123", settings
                        )
                        mock_t2.assert_not_called()
                        mock_t3.assert_not_called()
                        mock_t4.assert_not_called()

        assert result is not None
        assert metadata["final_method"] == ExtractionMethod.YOUTUBE_TRANSCRIPT.value

    async def test_tier1_fails_tier2_succeeds(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()
        good_content = _make_good_content()

        with patch.object(pipeline, "_try_youtube_transcript", new_callable=AsyncMock) as mock_t1:
            mock_t1.return_value = None
            with patch.object(pipeline, "_try_ytdlp_subtitles", new_callable=AsyncMock) as mock_t2:
                mock_t2.return_value = _make_extraction_result(
                    content=good_content, method=ExtractionMethod.YTDLP_SUBTITLES
                )
                with patch.object(pipeline, "_try_ytdlp_metadata", new_callable=AsyncMock) as mock_t3:
                    with patch.object(pipeline, "_try_oembed", new_callable=AsyncMock) as mock_t4:
                        result, metadata = await pipeline.extract(
                            "https://www.youtube.com/watch?v=abc123", settings
                        )
                        mock_t3.assert_not_called()
                        mock_t4.assert_not_called()

        assert result is not None
        assert metadata["final_method"] == ExtractionMethod.YTDLP_SUBTITLES.value

    async def test_tiers_1_2_fail_tier3_succeeds(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()
        good_content = _make_good_content()

        with patch.object(pipeline, "_try_youtube_transcript", new_callable=AsyncMock) as mock_t1:
            mock_t1.return_value = None
            with patch.object(pipeline, "_try_ytdlp_subtitles", new_callable=AsyncMock) as mock_t2:
                mock_t2.return_value = None
                with patch.object(pipeline, "_try_ytdlp_metadata", new_callable=AsyncMock) as mock_t3:
                    mock_t3.return_value = _make_extraction_result(
                        content=good_content, method=ExtractionMethod.YTDLP_METADATA
                    )
                    with patch.object(pipeline, "_try_oembed", new_callable=AsyncMock) as mock_t4:
                        result, metadata = await pipeline.extract(
                            "https://www.youtube.com/watch?v=abc123", settings
                        )
                        mock_t4.assert_not_called()

        assert result is not None
        assert metadata["final_method"] == ExtractionMethod.YTDLP_METADATA.value

    async def test_tiers_1_2_3_fail_tier4_succeeds_bypasses_validation(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()

        oembed_result = _make_extraction_result(
            content="# Video Title\n\nBy Some Author",
            method=ExtractionMethod.OEMBED,
        )

        with patch.object(pipeline, "_try_youtube_transcript", new_callable=AsyncMock) as mock_t1:
            mock_t1.return_value = None
            with patch.object(pipeline, "_try_ytdlp_subtitles", new_callable=AsyncMock) as mock_t2:
                mock_t2.return_value = None
                with patch.object(pipeline, "_try_ytdlp_metadata", new_callable=AsyncMock) as mock_t3:
                    mock_t3.return_value = None
                    with patch.object(pipeline, "_try_oembed", new_callable=AsyncMock) as mock_t4:
                        mock_t4.return_value = oembed_result
                        result, metadata = await pipeline.extract(
                            "https://www.youtube.com/watch?v=abc123", settings
                        )

        assert result is not None
        assert metadata["final_method"] == ExtractionMethod.OEMBED.value

    async def test_all_4_tiers_fail_returns_none(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()

        with patch.object(pipeline, "_try_youtube_transcript", new_callable=AsyncMock) as mock_t1:
            mock_t1.return_value = None
            with patch.object(pipeline, "_try_ytdlp_subtitles", new_callable=AsyncMock) as mock_t2:
                mock_t2.return_value = None
                with patch.object(pipeline, "_try_ytdlp_metadata", new_callable=AsyncMock) as mock_t3:
                    mock_t3.return_value = None
                    with patch.object(pipeline, "_try_oembed", new_callable=AsyncMock) as mock_t4:
                        mock_t4.return_value = None
                        result, metadata = await pipeline.extract(
                            "https://www.youtube.com/watch?v=abc123", settings
                        )

        assert result is None

    async def test_methods_tried_records_all_attempted_tiers(self):
        from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2
        from web_extractor.config import Settings

        pipeline = ExtractionPipelineV2()
        settings = Settings()

        with patch.object(pipeline, "_try_youtube_transcript", new_callable=AsyncMock) as mock_t1:
            mock_t1.return_value = None
            with patch.object(pipeline, "_try_ytdlp_subtitles", new_callable=AsyncMock) as mock_t2:
                mock_t2.return_value = None
                with patch.object(pipeline, "_try_ytdlp_metadata", new_callable=AsyncMock) as mock_t3:
                    mock_t3.return_value = None
                    with patch.object(pipeline, "_try_oembed", new_callable=AsyncMock) as mock_t4:
                        mock_t4.return_value = None
                        result, metadata = await pipeline.extract(
                            "https://www.youtube.com/watch?v=abc123", settings
                        )

        assert ExtractionMethod.YOUTUBE_TRANSCRIPT.value in metadata["methods_tried"]
        assert ExtractionMethod.YTDLP_SUBTITLES.value in metadata["methods_tried"]
        assert ExtractionMethod.YTDLP_METADATA.value in metadata["methods_tried"]
        assert ExtractionMethod.OEMBED.value in metadata["methods_tried"]
