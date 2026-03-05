"""TDD tests for Playwright/Wayback fallback when primary extraction returns empty content
and when dead link detection triggers recovery paths."""

import pytest
from unittest.mock import AsyncMock, Mock, patch
from datetime import datetime
from src.utils.smart_extraction_handler import SmartExtractionHandler
from src.utils.dead_link_detection import DeadLinkDetectionResult
from src.config import Settings
from src.models import (
    ExtractionResult, ExtractionStatus, ContentMetadata, ExtractionMethod,
    SocialMediaPreview, ContentAnalysisResult, ContentType,
    ArchiveRecoveryResult,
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


def _dead_link_403():
    return DeadLinkDetectionResult(
        is_dead=True,
        error_type="403_forbidden",
        status_code=403,
        response_time_ms=200,
        error_message="Forbidden"
    )


def _dead_link_404():
    return DeadLinkDetectionResult(
        is_dead=True,
        error_type="404_not_found",
        status_code=404,
        response_time_ms=200,
        error_message="Not Found"
    )


class TestPlaywrightInDeadLinkRecoveryPath:
    """When dead link detection finds a blocked/timeout URL, Playwright should be tried before BrightData."""

    def setup_method(self):
        self.handler = SmartExtractionHandler()
        self.test_url = "https://bot-protected-site.example.com/article"

    @pytest.mark.asyncio
    async def test_tries_playwright_before_brightdata_on_403_dead_link(self):
        """When dead link detector returns 403 and Playwright succeeds, BrightData is never called."""
        pw_result = _playwright_extraction_result(self.test_url)
        settings = Settings(
            enable_dead_link_recovery=True,
            brightdata_api_key="test-key",
        )

        with patch.object(self.handler.dead_link_detector, 'analyze_link',
                         return_value=_dead_link_403()):
            with patch.object(self.handler, '_try_playwright_for_dead_link',
                             return_value=pw_result) as mock_pw:
                with patch.object(self.handler, '_use_brightdata_fallback') as mock_bd:
                    with patch.object(self.handler, '_handle_dead_link_recovery',
                                     return_value=(None, {})) as mock_recovery:

                        result, metadata = await self.handler.extract_with_smart_fallback(
                            self.test_url, settings
                        )

                        mock_pw.assert_called_once()
                        mock_bd.assert_not_called()
                        assert result is not None
                        assert result.metadata.extraction_method == ExtractionMethod.PLAYWRIGHT

    @pytest.mark.asyncio
    async def test_falls_through_to_brightdata_when_playwright_fails_on_dead_link(self):
        """When Playwright returns None for dead link, BrightData attempt follows."""
        bd_result = ExtractionResult(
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
        settings = Settings(
            enable_dead_link_recovery=True,
            brightdata_api_key="test-key",
        )

        with patch.object(self.handler.dead_link_detector, 'analyze_link',
                         return_value=_dead_link_403()):
            with patch.object(self.handler, '_try_playwright_for_dead_link',
                             return_value=None) as mock_pw:
                with patch.object(self.handler, '_is_brightdata_available',
                                 return_value=True):
                    with patch.object(self.handler.smart_chain, 'detect_content_type',
                                     return_value=ContentType.NEWS_ARTICLE):
                        with patch.object(self.handler, '_use_brightdata_fallback',
                                         return_value=(bd_result, {'extraction_successful': True})) as mock_bd:

                            result, metadata = await self.handler.extract_with_smart_fallback(
                                self.test_url, settings
                            )

                            mock_pw.assert_called_once()
                            mock_bd.assert_called_once()
                            assert result is not None

    @pytest.mark.asyncio
    async def test_skips_playwright_on_dead_link_when_not_available(self):
        """When _PLAYWRIGHT_AVAILABLE=False, goes straight to BrightData (current behavior preserved)."""
        bd_result = ExtractionResult(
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
        settings = Settings(
            enable_dead_link_recovery=True,
            brightdata_api_key="test-key",
        )

        with patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', False):
            with patch.object(self.handler.dead_link_detector, 'analyze_link',
                             return_value=_dead_link_403()):
                with patch.object(self.handler, '_try_playwright_for_dead_link') as mock_pw:
                    with patch.object(self.handler, '_is_brightdata_available',
                                     return_value=True):
                        with patch.object(self.handler.smart_chain, 'detect_content_type',
                                         return_value=ContentType.NEWS_ARTICLE):
                            with patch.object(self.handler, '_use_brightdata_fallback',
                                             return_value=(bd_result, {'extraction_successful': True})) as mock_bd:

                                result, metadata = await self.handler.extract_with_smart_fallback(
                                    self.test_url, settings
                                )

                                mock_pw.assert_not_called()
                                mock_bd.assert_called_once()

    @pytest.mark.asyncio
    async def test_tries_playwright_on_404_dead_link(self):
        """Bot-protected sites often return 404 to non-browser agents. Playwright should be tried."""
        pw_result = _playwright_extraction_result(self.test_url)
        settings = Settings(
            enable_dead_link_recovery=True,
            brightdata_api_key="test-key",
        )

        with patch.object(self.handler.dead_link_detector, 'analyze_link',
                         return_value=_dead_link_404()):
            with patch.object(self.handler, '_try_playwright_for_dead_link',
                             return_value=pw_result) as mock_pw:
                with patch.object(self.handler, '_use_brightdata_fallback') as mock_bd:
                    with patch.object(self.handler, '_handle_dead_link_recovery',
                                     return_value=(None, {})):

                        result, metadata = await self.handler.extract_with_smart_fallback(
                            self.test_url, settings
                        )

                        mock_pw.assert_called_once()
                        mock_bd.assert_not_called()
                        assert result is not None


def _wayback_extraction_result(url):
    return ExtractionResult(
        metadata=ContentMetadata(
            url=url,
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=500,
            character_count=3000,
            extraction_confidence=0.85,
        ),
        content="Full article content recovered from Wayback Machine with enough words to pass the quality floor and provide meaningful content for downstream processing in the pipeline",
        status=ExtractionStatus.SUCCESS,
        response_time_ms=3000,
    )


class TestWaybackMiddleTierFallback:
    """Wayback Machine should be tried after Playwright but before BrightData in quality escalation."""

    def setup_method(self):
        self.handler = SmartExtractionHandler()
        self.settings = Settings(enable_dead_link_recovery=False, enable_wayback_machine=True)
        self.test_url = "https://paywalled-site.example.com/article"

    @pytest.mark.asyncio
    async def test_tries_wayback_when_playwright_fails_and_primary_empty(self):
        """Primary=None, Playwright=None → Wayback attempted before BrightData."""
        wb_result = _wayback_extraction_result(self.test_url)

        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type',
                         return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.85)):
            with patch.object(self.handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction',
                             return_value=_mock_analysis_result()):
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=None):
                    with patch.object(self.handler, '_try_playwright_middle_tier',
                                     return_value=None):
                        with patch.object(self.handler, '_try_wayback_middle_tier',
                                         return_value=wb_result) as mock_wb:
                            with patch.object(self.handler.dead_link_detector, 'analyze_link',
                                             return_value=_healthy_link_result()):

                                result, metadata = await self.handler.extract_with_smart_fallback(
                                    self.test_url, self.settings
                                )

                                mock_wb.assert_called_once()
                                assert result is not None

    @pytest.mark.asyncio
    async def test_tries_wayback_when_playwright_fails_in_quality_escalation(self):
        """Primary poor quality, Playwright=None → Wayback tried before BrightData."""
        poor_result = ExtractionResult(
            metadata=ContentMetadata(
                url=self.test_url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.TRAFILATURA,
                methods_tried=[ExtractionMethod.TRAFILATURA],
                word_count=10,
                character_count=60,
                extraction_confidence=0.2,
            ),
            content="Very short content insufficient for quality.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=100,
        )
        wb_result = _wayback_extraction_result(self.test_url)

        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type',
                         return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.85)):
            with patch.object(self.handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction',
                             return_value=_mock_analysis_result()):
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=poor_result):
                    with patch.object(self.handler, '_try_playwright_middle_tier',
                                     return_value=None):
                        with patch.object(self.handler, '_try_wayback_middle_tier',
                                         return_value=wb_result) as mock_wb:
                            with patch.object(self.handler, '_use_brightdata_fallback') as mock_bd:
                                with patch.object(self.handler.dead_link_detector, 'analyze_link',
                                                 return_value=_healthy_link_result()):

                                    result, metadata = await self.handler.extract_with_smart_fallback(
                                        self.test_url, self.settings
                                    )

                                    mock_wb.assert_called_once()
                                    mock_bd.assert_not_called()
                                    assert result is not None

    @pytest.mark.asyncio
    async def test_falls_through_to_brightdata_when_wayback_returns_none(self):
        """Wayback returns None → BrightData called."""
        bd_result = ExtractionResult(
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
                                     return_value=None):
                        with patch.object(self.handler, '_try_wayback_middle_tier',
                                         return_value=None) as mock_wb:
                            with patch.object(self.handler, '_is_brightdata_available',
                                             return_value=True):
                                with patch.object(self.handler, '_use_brightdata_fallback',
                                                 return_value=(bd_result, {'extraction_successful': True})) as mock_bd:
                                    with patch.object(self.handler.dead_link_detector, 'analyze_link',
                                                     return_value=_healthy_link_result()):

                                        settings = Settings(
                                            brightdata_api_key="test-key",
                                            enable_dead_link_recovery=False,
                                            enable_wayback_machine=True,
                                        )
                                        result, metadata = await self.handler.extract_with_smart_fallback(
                                            self.test_url, settings
                                        )

                                        mock_wb.assert_called_once()
                                        mock_bd.assert_called_once()
                                        assert result is not None

    @pytest.mark.asyncio
    async def test_skips_wayback_when_feature_flag_disabled(self):
        """enable_wayback_machine=False → _try_wayback_middle_tier never called."""
        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type',
                         return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.85)):
            with patch.object(self.handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction',
                             return_value=_mock_analysis_result()):
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=None):
                    with patch.object(self.handler, '_try_playwright_middle_tier',
                                     return_value=None):
                        with patch.object(self.handler, '_try_wayback_middle_tier',
                                         return_value=None) as mock_wb:
                            with patch.object(self.handler.dead_link_detector, 'analyze_link',
                                             return_value=_healthy_link_result()):

                                settings = Settings(
                                    enable_dead_link_recovery=False,
                                    enable_wayback_machine=False,
                                )
                                result, metadata = await self.handler.extract_with_smart_fallback(
                                    self.test_url, settings
                                )

                                mock_wb.assert_not_called()
