"""TDD tests for Playwright fallback when primary extraction returns empty content."""

import pytest
from unittest.mock import AsyncMock, Mock, patch
from datetime import datetime
from src.utils.smart_extraction_handler import SmartExtractionHandler
from src.config import Settings
from src.models import (
    ExtractionResult, ExtractionStatus, ContentMetadata, ExtractionMethod,
    SocialMediaPreview, ContentAnalysisResult, ContentType
)


def _healthy_link_result():
    from src.utils.dead_link_detection import DeadLinkDetectionResult
    return DeadLinkDetectionResult(
        is_dead=False,
        error_type="none",
        status_code=200,
        response_time_ms=100,
        error_message=""
    )


def _mock_analysis_result():
    return ContentAnalysisResult(
        detected_content_type=ContentType.NEWS_ARTICLE,
        confidence=0.85,
        detection_signals=["og:type=article"],
        conflicting_signals=[],
        requires_javascript=False,
        recommended_extractor=ExtractionMethod.NEWSPAPER3K,
        analysis_time_ms=100,
        social_media_preview=SocialMediaPreview(extraction_successful=False),
    )


def _playwright_extraction_result(url):
    return ExtractionResult(
        metadata=ContentMetadata(
            url=url,
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.PLAYWRIGHT,
            methods_tried=[ExtractionMethod.PLAYWRIGHT],
            word_count=500,
            character_count=3000,
            extraction_confidence=0.85,
        ),
        content="Full article content extracted by Playwright with enough words to pass the quality floor and provide meaningful content for downstream processing in the pipeline",
        status=ExtractionStatus.SUCCESS,
        response_time_ms=2000,
    )


class TestPlaywrightFallbackOnEmptyPrimaryContent:
    """When primary extraction returns empty content, Playwright should be tried before BrightData."""

    def setup_method(self):
        self.handler = SmartExtractionHandler()
        self.settings = Settings(enable_dead_link_recovery=False)
        self.test_url = "https://js-heavy-site.example.com/article"

    @pytest.mark.asyncio
    async def test_tries_playwright_when_primary_returns_none(self):
        """Should try Playwright as free middle-tier when primary extraction returns None."""
        pw_result = _playwright_extraction_result(self.test_url)

        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type',
                         return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.85)):
            with patch.object(self.handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction',
                             return_value=_mock_analysis_result()):
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=None):
                    with patch.object(self.handler, '_try_playwright_middle_tier',
                                     return_value=pw_result) as mock_playwright:
                        with patch.object(self.handler.dead_link_detector, 'analyze_link',
                                         return_value=_healthy_link_result()):

                            result, metadata = await self.handler.extract_with_smart_fallback(
                                self.test_url, self.settings
                            )

                            mock_playwright.assert_called_once()
                            assert result is not None
                            assert result.metadata.extraction_method == ExtractionMethod.PLAYWRIGHT

    @pytest.mark.asyncio
    async def test_tries_playwright_when_primary_returns_empty_content(self):
        """Should try Playwright when primary extraction returns result with empty content."""
        empty_result = ExtractionResult(
            metadata=ContentMetadata(
                url=self.test_url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.TRAFILATURA,
                methods_tried=[ExtractionMethod.TRAFILATURA],
                word_count=0,
                character_count=0,
                extraction_confidence=0.0,
            ),
            content="",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=100,
        )
        pw_result = _playwright_extraction_result(self.test_url)

        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type',
                         return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.85)):
            with patch.object(self.handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction',
                             return_value=_mock_analysis_result()):
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=empty_result):
                    with patch.object(self.handler, '_try_playwright_middle_tier',
                                     return_value=pw_result) as mock_playwright:
                        with patch.object(self.handler.dead_link_detector, 'analyze_link',
                                         return_value=_healthy_link_result()):

                            result, metadata = await self.handler.extract_with_smart_fallback(
                                self.test_url, self.settings
                            )

                            mock_playwright.assert_called_once()
                            assert result is not None

    @pytest.mark.asyncio
    async def test_falls_back_to_brightdata_when_playwright_fails_on_empty_primary(self):
        """When primary is empty and Playwright also fails, should fall through to BrightData."""
        brightdata_result = ExtractionResult(
            metadata=ContentMetadata(
                url=self.test_url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
                word_count=400,
                character_count=2400,
                extraction_confidence=0.9,
            ),
            content="Content from BrightData with enough words to be valid.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=3000,
        )

        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type',
                         return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.85)):
            with patch.object(self.handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction',
                             return_value=_mock_analysis_result()):
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=None):
                    with patch.object(self.handler, '_try_playwright_middle_tier',
                                     return_value=None) as mock_playwright:
                        with patch.object(self.handler, '_is_brightdata_available',
                                         return_value=True):
                            with patch.object(self.handler.brightdata_extractor, 'extract',
                                             return_value=brightdata_result):
                                with patch.object(self.handler.content_cleaner, 'clean_content',
                                                 return_value="Content from BrightData with enough words to be valid."):
                                    with patch.object(self.handler.dead_link_detector, 'analyze_link',
                                                     return_value=_healthy_link_result()):

                                        settings = Settings(
                                            brightdata_api_key="test-key",
                                            enable_dead_link_recovery=False,
                                        )
                                        result, metadata = await self.handler.extract_with_smart_fallback(
                                            self.test_url, settings
                                        )

                                        mock_playwright.assert_called_once()
                                        assert result is not None
