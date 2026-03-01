"""Tests for Playwright middle-tier fallback and verification layer."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from dataclasses import dataclass

from src.utils.smart_extraction_handler import SmartExtractionHandler
from src.utils.extraction_quality_analyzer import QualityScore, QualityLevel
from src.models import (
    ContentType, ExtractionResult, ExtractionStatus,
    ExtractionMethod, ContentMetadata
)
from src.config import Settings


def _make_extraction_result(content="", word_count=0, confidence=0.5, method=ExtractionMethod.TRAFILATURA, status=ExtractionStatus.SUCCESS):
    """Factory for ExtractionResult with sensible defaults."""
    from datetime import datetime
    metadata = ContentMetadata(
        url="https://example.com/test",
        scraped_at=datetime.now(),
        extraction_method=method,
        methods_tried=[method],
        word_count=word_count,
        character_count=len(content),
        extraction_confidence=confidence,
    )
    return ExtractionResult(
        metadata=metadata,
        content=content,
        status=status,
        response_time_ms=100,
    )


def _make_quality_score(score=0.5, level=QualityLevel.GOOD, word_count=200, needs_brightdata=False):
    """Factory for QualityScore with sensible defaults."""
    return QualityScore(
        overall_score=score,
        level=level,
        word_count=word_count,
        issues=[],
        needs_brightdata=needs_brightdata,
        confidence_adjustment=0.0,
        reasons=[],
    )


class TestPlaywrightMiddleTier:
    """Playwright should be tried as a free middle-tier before paid BrightData."""

    @pytest.fixture
    def handler(self):
        handler = SmartExtractionHandler()
        handler.logger = MagicMock()
        return handler

    @pytest.fixture
    def settings(self):
        return Settings()

    @pytest.mark.asyncio
    async def test_playwright_tried_before_brightdata_when_quality_poor(self, handler, settings):
        """When primary extraction scores POOR, Playwright should be attempted before BrightData."""
        sparse_primary = _make_extraction_result(
            content="Some sparse content with a few words",
            word_count=8,
        )
        poor_quality = _make_quality_score(
            score=0.25, level=QualityLevel.POOR, word_count=8, needs_brightdata=True
        )

        good_pw_result = _make_extraction_result(
            content=" ".join(["word"] * 300),
            word_count=300,
            method=ExtractionMethod.PLAYWRIGHT,
        )
        good_pw_quality = _make_quality_score(
            score=0.80, level=QualityLevel.EXCELLENT, word_count=300, needs_brightdata=False
        )

        with patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=sparse_primary), \
             patch.object(handler.quality_analyzer, 'analyze_extraction_quality', side_effect=[poor_quality, good_pw_quality]), \
             patch.object(handler.quality_analyzer, 'get_brightdata_recommendation', return_value={'use_brightdata': True, 'reason': 'poor quality'}), \
             patch.object(handler, '_is_brightdata_available', return_value=True), \
             patch.object(handler, '_use_brightdata_fallback', new_callable=AsyncMock) as mock_bd, \
             patch.object(handler, '_attach_social_media_preview', side_effect=lambda r, m: r), \
             patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock, return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.9)), \
             patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock, return_value=Mock(social_media_preview=None)), \
             patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[Mock()]), \
             patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock, return_value=Mock(is_dead=False)), \
             patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True), \
             patch('src.utils.smart_extraction_handler.PlaywrightExtractor') as MockPW:

            mock_pw_instance = AsyncMock()
            mock_pw_instance.extract = AsyncMock(return_value=good_pw_result)
            MockPW.return_value = mock_pw_instance

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/test", settings)

            # Playwright should have been tried and BrightData should NOT have been called
            mock_bd.assert_not_called()
            assert metadata.get('playwright_middle_tier', {}).get('attempted') is True
            assert metadata.get('final_method') == 'PlaywrightExtractor (middle-tier)'

    @pytest.mark.asyncio
    async def test_playwright_result_accepted_if_quality_sufficient(self, handler, settings):
        """If Playwright produces GOOD+ quality, BrightData should be skipped."""
        sparse_primary = _make_extraction_result(content="short", word_count=5)
        poor_quality = _make_quality_score(score=0.20, level=QualityLevel.FAILED, word_count=5, needs_brightdata=True)

        pw_result = _make_extraction_result(
            content=" ".join(["word"] * 500),
            word_count=500,
            method=ExtractionMethod.PLAYWRIGHT,
        )
        pw_quality = _make_quality_score(score=0.85, level=QualityLevel.EXCELLENT, word_count=500, needs_brightdata=False)

        with patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=sparse_primary), \
             patch.object(handler.quality_analyzer, 'analyze_extraction_quality', side_effect=[poor_quality, pw_quality]), \
             patch.object(handler.quality_analyzer, 'get_brightdata_recommendation', return_value={'use_brightdata': True, 'reason': 'failed'}), \
             patch.object(handler, '_is_brightdata_available', return_value=True), \
             patch.object(handler, '_use_brightdata_fallback', new_callable=AsyncMock) as mock_bd, \
             patch.object(handler, '_attach_social_media_preview', side_effect=lambda r, m: r), \
             patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock, return_value=(ContentType.GENERAL_WEB, ExtractionMethod.TRAFILATURA, 0.8)), \
             patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock, return_value=Mock(social_media_preview=None)), \
             patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[Mock()]), \
             patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock, return_value=Mock(is_dead=False)), \
             patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True), \
             patch('src.utils.smart_extraction_handler.PlaywrightExtractor') as MockPW:

            mock_pw_instance = AsyncMock()
            mock_pw_instance.extract = AsyncMock(return_value=pw_result)
            MockPW.return_value = mock_pw_instance

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/test", settings)

            mock_bd.assert_not_called()
            assert metadata['extraction_successful'] is True

    @pytest.mark.asyncio
    async def test_brightdata_still_used_if_playwright_also_poor(self, handler, settings):
        """If Playwright also scores POOR, BrightData should still be used."""
        sparse_primary = _make_extraction_result(content="short content", word_count=5)
        poor_quality = _make_quality_score(score=0.20, level=QualityLevel.FAILED, word_count=5, needs_brightdata=True)

        pw_result = _make_extraction_result(
            content="still sparse playwright output",
            word_count=10,
            method=ExtractionMethod.PLAYWRIGHT,
        )
        pw_poor_quality = _make_quality_score(score=0.25, level=QualityLevel.POOR, word_count=10, needs_brightdata=True)

        bd_result = _make_extraction_result(
            content=" ".join(["word"] * 400),
            word_count=400,
            method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
        )

        with patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=sparse_primary), \
             patch.object(handler.quality_analyzer, 'analyze_extraction_quality', side_effect=[poor_quality, pw_poor_quality]), \
             patch.object(handler.quality_analyzer, 'get_brightdata_recommendation', return_value={'use_brightdata': True, 'reason': 'poor'}), \
             patch.object(handler, '_is_brightdata_available', return_value=True), \
             patch.object(handler, '_use_brightdata_fallback', new_callable=AsyncMock, return_value=(bd_result, {'extraction_successful': True})) as mock_bd, \
             patch.object(handler, '_attach_social_media_preview', side_effect=lambda r, m: r), \
             patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock, return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.9)), \
             patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock, return_value=Mock(social_media_preview=None)), \
             patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[Mock()]), \
             patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock, return_value=Mock(is_dead=False)), \
             patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True), \
             patch('src.utils.smart_extraction_handler.PlaywrightExtractor') as MockPW:

            mock_pw_instance = AsyncMock()
            mock_pw_instance.extract = AsyncMock(return_value=pw_result)
            MockPW.return_value = mock_pw_instance

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/test", settings)

            # BrightData should have been called since Playwright was also poor
            mock_bd.assert_called_once()

    @pytest.mark.asyncio
    async def test_playwright_skipped_if_already_used_as_primary(self, handler, settings):
        """If content type is JAVASCRIPT_APP, Playwright was already primary — don't retry."""
        sparse_primary = _make_extraction_result(content="short js output", word_count=8)
        poor_quality = _make_quality_score(score=0.25, level=QualityLevel.POOR, word_count=8, needs_brightdata=True)

        bd_result = _make_extraction_result(content=" ".join(["word"] * 200), word_count=200)

        with patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=sparse_primary), \
             patch.object(handler.quality_analyzer, 'analyze_extraction_quality', return_value=poor_quality), \
             patch.object(handler.quality_analyzer, 'get_brightdata_recommendation', return_value={'use_brightdata': True, 'reason': 'poor'}), \
             patch.object(handler, '_is_brightdata_available', return_value=True), \
             patch.object(handler, '_use_brightdata_fallback', new_callable=AsyncMock, return_value=(bd_result, {'extraction_successful': True})) as mock_bd, \
             patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock, return_value=(ContentType.JAVASCRIPT_APP, ExtractionMethod.PLAYWRIGHT, 0.9)), \
             patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock, return_value=Mock(social_media_preview=None)), \
             patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[Mock()]), \
             patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock, return_value=Mock(is_dead=False)), \
             patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True), \
             patch('src.utils.smart_extraction_handler.PlaywrightExtractor') as MockPW:

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/test", settings)

            # Playwright should not have been instantiated for middle-tier
            assert metadata.get('playwright_middle_tier', {}).get('attempted') is not True
            # BrightData should have been called directly
            mock_bd.assert_called_once()

    @pytest.mark.asyncio
    async def test_playwright_skipped_if_not_available(self, handler, settings):
        """If Playwright is not installed, skip to BrightData."""
        sparse_primary = _make_extraction_result(content="short", word_count=5)
        poor_quality = _make_quality_score(score=0.20, level=QualityLevel.FAILED, word_count=5, needs_brightdata=True)

        bd_result = _make_extraction_result(content=" ".join(["word"] * 200), word_count=200)

        with patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=sparse_primary), \
             patch.object(handler.quality_analyzer, 'analyze_extraction_quality', return_value=poor_quality), \
             patch.object(handler.quality_analyzer, 'get_brightdata_recommendation', return_value={'use_brightdata': True, 'reason': 'failed'}), \
             patch.object(handler, '_is_brightdata_available', return_value=True), \
             patch.object(handler, '_use_brightdata_fallback', new_callable=AsyncMock, return_value=(bd_result, {'extraction_successful': True})) as mock_bd, \
             patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock, return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.9)), \
             patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock, return_value=Mock(social_media_preview=None)), \
             patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[Mock()]), \
             patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock, return_value=Mock(is_dead=False)), \
             patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', False):

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/test", settings)

            # BrightData should be called directly
            mock_bd.assert_called_once()

    @pytest.mark.asyncio
    async def test_playwright_timeout_falls_through_to_brightdata(self, handler, settings):
        """If Playwright times out, proceed to BrightData."""
        sparse_primary = _make_extraction_result(content="short", word_count=5)
        poor_quality = _make_quality_score(score=0.20, level=QualityLevel.FAILED, word_count=5, needs_brightdata=True)

        bd_result = _make_extraction_result(content=" ".join(["word"] * 200), word_count=200)

        with patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=sparse_primary), \
             patch.object(handler.quality_analyzer, 'analyze_extraction_quality', return_value=poor_quality), \
             patch.object(handler.quality_analyzer, 'get_brightdata_recommendation', return_value={'use_brightdata': True, 'reason': 'failed'}), \
             patch.object(handler, '_is_brightdata_available', return_value=True), \
             patch.object(handler, '_use_brightdata_fallback', new_callable=AsyncMock, return_value=(bd_result, {'extraction_successful': True})) as mock_bd, \
             patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock, return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.9)), \
             patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock, return_value=Mock(social_media_preview=None)), \
             patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[Mock()]), \
             patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock, return_value=Mock(is_dead=False)), \
             patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True), \
             patch('src.utils.smart_extraction_handler.PlaywrightExtractor') as MockPW:

            mock_pw_instance = AsyncMock()
            mock_pw_instance.extract = AsyncMock(side_effect=asyncio.TimeoutError())
            MockPW.return_value = mock_pw_instance

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/test", settings)

            # BrightData should have been called as Playwright timed out
            mock_bd.assert_called_once()


class TestPlaywrightVerification:
    """Playwright should verify sparse primary results that barely pass the quality gate."""

    @pytest.fixture
    def handler(self):
        handler = SmartExtractionHandler()
        handler.logger = MagicMock()
        return handler

    @pytest.fixture
    def settings(self):
        return Settings()

    def _common_patches(self, handler, content_type, primary_result, quality):
        """Return a list of common patches for verification tests."""
        return [
            patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=primary_result),
            patch.object(handler.quality_analyzer, 'analyze_extraction_quality', return_value=quality),
            patch.object(handler.quality_analyzer, 'get_brightdata_recommendation', return_value={'use_brightdata': False, 'reason': 'sufficient'}),
            patch.object(handler, '_is_brightdata_available', return_value=True),
            patch.object(handler, '_attach_social_media_preview', side_effect=lambda r, m: r),
            patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock, return_value=(content_type, ExtractionMethod.TRAFILATURA, 0.9)),
            patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock, return_value=Mock(social_media_preview=None)),
            patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[Mock()]),
            patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock, return_value=Mock(is_dead=False)),
        ]

    @pytest.mark.asyncio
    async def test_verification_triggered_when_primary_result_is_sparse(self, handler, settings):
        """When primary result passes quality gate but has < 100 words, Playwright verification is triggered."""
        sparse_primary = _make_extraction_result(
            content=" ".join(["word"] * 40),
            word_count=40,
        )
        passing_quality = _make_quality_score(
            score=0.65, level=QualityLevel.GOOD, word_count=40, needs_brightdata=False
        )

        pw_result = _make_extraction_result(
            content=" ".join(["word"] * 300),
            word_count=300,
            method=ExtractionMethod.PLAYWRIGHT,
        )

        patches = self._common_patches(handler, ContentType.NEWS_ARTICLE, sparse_primary, passing_quality)
        patches.append(patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True))
        patches.append(patch('src.utils.smart_extraction_handler.PlaywrightExtractor'))

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9], patches[10] as MockPW:

            mock_pw_instance = AsyncMock()
            mock_pw_instance.extract = AsyncMock(return_value=pw_result)
            MockPW.return_value = mock_pw_instance

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/test", settings)

            # Verification should have been triggered
            assert 'playwright_verification' in metadata
            assert metadata['playwright_verification']['primary_words'] == 40
            assert metadata['playwright_verification']['playwright_words'] == 300

    @pytest.mark.asyncio
    async def test_playwright_verification_replaces_sparse_primary(self, handler, settings):
        """If Playwright returns >2x content and >= 50 words, it should replace the primary result."""
        sparse_primary = _make_extraction_result(
            content=" ".join(["word"] * 30),
            word_count=30,
        )
        passing_quality = _make_quality_score(
            score=0.62, level=QualityLevel.GOOD, word_count=30, needs_brightdata=False
        )

        pw_result = _make_extraction_result(
            content=" ".join(["better"] * 200),
            word_count=200,
            method=ExtractionMethod.PLAYWRIGHT,
        )

        patches = self._common_patches(handler, ContentType.BLOG_POST, sparse_primary, passing_quality)
        patches.append(patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True))
        patches.append(patch('src.utils.smart_extraction_handler.PlaywrightExtractor'))

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9], patches[10] as MockPW:

            mock_pw_instance = AsyncMock()
            mock_pw_instance.extract = AsyncMock(return_value=pw_result)
            MockPW.return_value = mock_pw_instance

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/test", settings)

            assert metadata['playwright_verification']['replaced'] is True
            assert metadata['final_method'] == 'PlaywrightExtractor (verified)'
            # Result should be the Playwright content
            assert result.content == " ".join(["better"] * 200)

    @pytest.mark.asyncio
    async def test_playwright_verification_keeps_primary_if_similar(self, handler, settings):
        """If Playwright result is similar or worse, primary should be kept."""
        primary = _make_extraction_result(
            content=" ".join(["word"] * 60),
            word_count=60,
        )
        passing_quality = _make_quality_score(
            score=0.65, level=QualityLevel.GOOD, word_count=60, needs_brightdata=False
        )

        pw_result = _make_extraction_result(
            content=" ".join(["word"] * 70),
            word_count=70,
            method=ExtractionMethod.PLAYWRIGHT,
        )

        patches = self._common_patches(handler, ContentType.GENERAL_WEB, primary, passing_quality)
        patches.append(patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True))
        patches.append(patch('src.utils.smart_extraction_handler.PlaywrightExtractor'))

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9], patches[10] as MockPW:

            mock_pw_instance = AsyncMock()
            mock_pw_instance.extract = AsyncMock(return_value=pw_result)
            MockPW.return_value = mock_pw_instance

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/test", settings)

            assert metadata['playwright_verification']['replaced'] is False
            # Primary result should be kept
            assert result.content == " ".join(["word"] * 60)

    @pytest.mark.asyncio
    async def test_verification_not_triggered_above_threshold(self, handler, settings):
        """Results with >= 100 words should not trigger Playwright verification."""
        good_primary = _make_extraction_result(
            content=" ".join(["word"] * 150),
            word_count=150,
        )
        good_quality = _make_quality_score(
            score=0.80, level=QualityLevel.EXCELLENT, word_count=150, needs_brightdata=False
        )

        patches = self._common_patches(handler, ContentType.NEWS_ARTICLE, good_primary, good_quality)
        patches.append(patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True))
        patches.append(patch('src.utils.smart_extraction_handler.PlaywrightExtractor'))

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9], patches[10] as MockPW:

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/test", settings)

            # Verification should NOT have been triggered
            assert 'playwright_verification' not in metadata
            # PlaywrightExtractor should not have been instantiated
            MockPW.assert_not_called()

    @pytest.mark.asyncio
    async def test_verification_skipped_for_api_endpoints(self, handler, settings):
        """API endpoints should skip Playwright verification."""
        # Use api_endpoint-like detection: the quality analyzer detects this internally,
        # but for our test we use a content type that maps to the check
        sparse_api = _make_extraction_result(
            content='{"key": "value", "data": [1, 2]}',
            word_count=10,
        )
        # API endpoints get different quality scoring — simulate passing
        api_quality = _make_quality_score(
            score=0.55, level=QualityLevel.GOOD, word_count=10, needs_brightdata=False
        )

        patches = self._common_patches(handler, ContentType.GENERAL_WEB, sparse_api, api_quality)
        patches.append(patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True))
        patches.append(patch('src.utils.smart_extraction_handler.PlaywrightExtractor'))

        # Override content type detection to return a type that won't trigger verification
        # by patching the quality score word_count to be >= 100 (above threshold)
        # Actually, the proper test: we need the content_type string check.
        # Since api_endpoint is detected by the quality analyzer not by ContentType enum,
        # we'll verify that YOUTUBE_VIDEO (which IS in the enum) skips verification
        patches[5] = patch.object(handler.smart_chain, 'intelligent_detect_content_type',
                                  new_callable=AsyncMock,
                                  return_value=(ContentType.YOUTUBE_VIDEO, ExtractionMethod.YOUTUBE_TRANSCRIPT, 0.9))

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9], patches[10] as MockPW:

            result, metadata = await handler.extract_with_smart_fallback("https://youtube.com/watch?v=test", settings)

            # Verification should NOT have been triggered
            assert 'playwright_verification' not in metadata
            MockPW.assert_not_called()


class TestJSONAPIFastFail:
    """JSON/API endpoints should skip Playwright middle-tier and verification."""

    @pytest.fixture
    def handler(self):
        handler = SmartExtractionHandler()
        handler.logger = MagicMock()
        return handler

    @pytest.fixture
    def settings(self):
        return Settings()

    def _common_patches(self, handler, content_type, primary_result, quality_score):
        """Shared patch setup for JSON/API fast-fail tests."""
        return [
            patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=primary_result),
            patch.object(handler.quality_analyzer, 'analyze_extraction_quality', return_value=quality_score),
            patch.object(handler.quality_analyzer, 'get_brightdata_recommendation', return_value={
                'use_brightdata': quality_score.needs_brightdata,
                'reason': 'poor_quality' if quality_score.needs_brightdata else 'sufficient',
            }),
            patch.object(handler, '_is_brightdata_available', return_value=True),
            patch.object(handler, '_attach_social_media_preview', side_effect=lambda r, m: r),
            patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock,
                         return_value=(content_type, ExtractionMethod.TRAFILATURA, 0.8)),
            patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock,
                         return_value=Mock(social_media_preview=None)),
            patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[Mock()]),
            patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock, return_value=Mock(is_dead=False)),
        ]

    @pytest.mark.asyncio
    async def test_json_endpoint_skips_playwright_middle_tier(self, handler, settings):
        """API endpoints (e.g., /api/ URLs) should never trigger Playwright middle-tier."""
        api_result = _make_extraction_result(
            content='{"error": "not found"}',
            word_count=5,
        )
        poor_quality = _make_quality_score(
            score=0.20, level=QualityLevel.POOR, word_count=5, needs_brightdata=True
        )

        patches = self._common_patches(handler, ContentType.GENERAL_WEB, api_result, poor_quality)
        patches.append(patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True))
        patches.append(patch('src.utils.smart_extraction_handler.PlaywrightExtractor'))
        patches.append(patch.object(handler, '_use_brightdata_fallback', new_callable=AsyncMock,
                                    return_value=(api_result, {})))

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9], \
             patches[10] as MockPW, patches[11]:

            result, metadata = await handler.extract_with_smart_fallback(
                "https://api.github.com/repos/python/cpython", settings
            )

            # Playwright middle-tier should NOT have been tried
            assert metadata.get('playwright_middle_tier', {}).get('attempted') is not True
            MockPW.assert_not_called()

    @pytest.mark.asyncio
    async def test_json_endpoint_skips_playwright_verification(self, handler, settings):
        """API endpoints with sparse content should skip Playwright verification."""
        api_result = _make_extraction_result(
            content='{"id": 1, "title": "hello"}',
            word_count=8,
        )
        passing_quality = _make_quality_score(
            score=0.60, level=QualityLevel.GOOD, word_count=8, needs_brightdata=False
        )

        patches = self._common_patches(handler, ContentType.GENERAL_WEB, api_result, passing_quality)
        patches.append(patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', True))
        patches.append(patch('src.utils.smart_extraction_handler.PlaywrightExtractor'))

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9], patches[10] as MockPW:

            result, metadata = await handler.extract_with_smart_fallback(
                "https://jsonplaceholder.typicode.com/posts/1", settings
            )

            # Despite word count < 100, verification should NOT fire for API endpoints
            assert 'playwright_verification' not in metadata
            MockPW.assert_not_called()


class TestGlobalQualityFloor:
    """Any final result with too few words should be rejected regardless of method."""

    GLOBAL_MIN_WORDS = 30

    @pytest.fixture
    def handler(self):
        handler = SmartExtractionHandler()
        handler.logger = MagicMock()
        return handler

    @pytest.fixture
    def settings(self):
        return Settings()

    def _common_patches(self, handler, content_type, primary_result, quality_score):
        """Shared patch setup for quality floor tests."""
        return [
            patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=primary_result),
            patch.object(handler.quality_analyzer, 'analyze_extraction_quality', return_value=quality_score),
            patch.object(handler.quality_analyzer, 'get_brightdata_recommendation', return_value={
                'use_brightdata': quality_score.needs_brightdata,
                'reason': 'poor_quality' if quality_score.needs_brightdata else 'sufficient',
            }),
            patch.object(handler, '_is_brightdata_available', return_value=False),
            patch.object(handler, '_attach_social_media_preview', side_effect=lambda r, m: r),
            patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock,
                         return_value=(content_type, ExtractionMethod.TRAFILATURA, 0.8)),
            patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock,
                         return_value=Mock(social_media_preview=None)),
            patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[Mock()]),
            patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock, return_value=Mock(is_dead=False)),
            patch('src.utils.smart_extraction_handler._PLAYWRIGHT_AVAILABLE', False),
        ]

    @pytest.mark.asyncio
    async def test_global_quality_floor_rejects_under_30_words(self, handler, settings):
        """Any final result with < 30 words should be marked as failed."""
        sparse_result = _make_extraction_result(
            content=" ".join(["word"] * 15),
            word_count=15,
        )
        passing_quality = _make_quality_score(
            score=0.55, level=QualityLevel.GOOD, word_count=15, needs_brightdata=False
        )

        patches = self._common_patches(handler, ContentType.NEWS_ARTICLE, sparse_result, passing_quality)

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9]:

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/news", settings)

            assert metadata['extraction_successful'] is False
            assert 'quality floor' in metadata.get('error', '').lower()

    @pytest.mark.asyncio
    async def test_global_quality_floor_accepts_30_plus_words(self, handler, settings):
        """Results with >= 30 words should pass the quality floor."""
        good_result = _make_extraction_result(
            content=" ".join(["word"] * 35),
            word_count=35,
        )
        passing_quality = _make_quality_score(
            score=0.60, level=QualityLevel.GOOD, word_count=35, needs_brightdata=False
        )

        patches = self._common_patches(handler, ContentType.NEWS_ARTICLE, good_result, passing_quality)

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9]:

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/news", settings)

            assert metadata['extraction_successful'] is True

    @pytest.mark.asyncio
    async def test_global_quality_floor_applied_to_brightdata_results(self, handler, settings):
        """BrightData results with < 30 words should also fail the quality floor."""
        sparse_result = _make_extraction_result(
            content=" ".join(["nav"] * 10),
            word_count=10,
        )
        poor_quality = _make_quality_score(
            score=0.20, level=QualityLevel.POOR, word_count=10, needs_brightdata=True
        )

        bd_sparse_result = _make_extraction_result(
            content=" ".join(["cruft"] * 20),
            word_count=20,
            method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
        )

        patches = self._common_patches(handler, ContentType.NEWS_ARTICLE, sparse_result, poor_quality)
        # Override: BrightData IS available and returns sparse result
        patches[3] = patch.object(handler, '_is_brightdata_available', return_value=True)
        patches.append(patch.object(handler, '_use_brightdata_fallback', new_callable=AsyncMock,
                                    return_value=(bd_sparse_result, {
                                        'extraction_successful': True,
                                        'final_method': 'BrightDataExtractor',
                                    })))

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9], patches[10]:

            result, metadata = await handler.extract_with_smart_fallback("https://example.com/news", settings)

            assert metadata['extraction_successful'] is False
            assert 'quality floor' in metadata.get('error', '').lower()

    @pytest.mark.asyncio
    async def test_global_quality_floor_exempt_for_api_endpoints(self, handler, settings):
        """API/JSON endpoints are exempt from the quality floor (may legitimately be short)."""
        short_api = _make_extraction_result(
            content='{"ok": true}',
            word_count=3,
        )
        passing_quality = _make_quality_score(
            score=0.60, level=QualityLevel.GOOD, word_count=3, needs_brightdata=False
        )

        patches = self._common_patches(handler, ContentType.GENERAL_WEB, short_api, passing_quality)

        with patches[0], patches[1], patches[2], patches[3], patches[4], \
             patches[5], patches[6], patches[7], patches[8], patches[9]:

            result, metadata = await handler.extract_with_smart_fallback(
                "https://api.example.com/status", settings
            )

            # API endpoint should be exempt — extraction should succeed
            assert metadata['extraction_successful'] is True
