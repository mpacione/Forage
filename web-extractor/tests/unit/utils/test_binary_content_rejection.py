"""Tests for binary content rejection in the extraction pipeline."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime

from src.utils.smart_extraction_handler import SmartExtractionHandler
from src.models import ExtractionResult, ExtractionStatus, ContentMetadata, ExtractionMethod
from src.config import Settings


def _make_binary_result():
    """Create an ExtractionResult containing binary (PDF) content."""
    binary_content = "A" * 80 + "\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0c\x0e\x0f\x10\x11\x12\x13\x14\x15" * 2
    return ExtractionResult(
        metadata=ContentMetadata(
            url="https://example.com/paper.pdf",
            scraped_at=datetime(2024, 6, 15),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=1000,
            character_count=50000,
            extraction_confidence=0.9,
        ),
        content=binary_content,
        status=ExtractionStatus.SUCCESS,
        errors=[],
        warnings=[],
        response_time_ms=200,
    )


def _make_clean_result(content="This is a clean article about Python programming with enough words to pass."):
    """Create a normal text ExtractionResult."""
    return ExtractionResult(
        metadata=ContentMetadata(
            url="https://example.com/article",
            scraped_at=datetime(2024, 6, 15),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=len(content.split()),
            character_count=len(content),
            extraction_confidence=0.85,
        ),
        content=content,
        status=ExtractionStatus.SUCCESS,
        errors=[],
        warnings=[],
        response_time_ms=150,
    )


class TestBinaryContentRejectionInPipeline:
    """Pipeline should reject binary content from primary extractors and BrightData."""

    @pytest.mark.asyncio
    async def test_binary_primary_result_triggers_brightdata_fallback(self, make_settings):
        handler = SmartExtractionHandler()
        settings = make_settings()
        url = "https://example.com/paper.pdf"

        binary_result = _make_binary_result()
        clean_result = _make_clean_result()

        with patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=binary_result), \
             patch.object(handler, '_is_brightdata_available', return_value=True), \
             patch.object(handler, '_use_brightdata_fallback', new_callable=AsyncMock, return_value=(clean_result, {'extraction_successful': True})) as bd_mock, \
             patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock) as detect_mock, \
             patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock) as analyze_mock, \
             patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[]), \
             patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock) as dead_mock:

            from src.utils.content_detection import ContentType
            detect_mock.return_value = (ContentType.SCIENTIFIC_PAPER, ExtractionMethod.TRAFILATURA, 0.8)
            analyze_mock.return_value = MagicMock(social_media_preview=None)
            dead_mock.return_value = MagicMock(is_dead=False)

            result, metadata = await handler.extract_with_smart_fallback(url, settings)

            bd_mock.assert_called_once()

    @pytest.mark.asyncio
    async def test_binary_primary_result_without_brightdata_returns_none(self, make_settings):
        handler = SmartExtractionHandler()
        settings = make_settings()
        url = "https://example.com/paper.pdf"

        binary_result = _make_binary_result()

        with patch.object(handler, '_extract_with_normal_pipeline', new_callable=AsyncMock, return_value=binary_result), \
             patch.object(handler, '_is_brightdata_available', return_value=False), \
             patch.object(handler.smart_chain, 'intelligent_detect_content_type', new_callable=AsyncMock) as detect_mock, \
             patch.object(handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction', new_callable=AsyncMock) as analyze_mock, \
             patch.object(handler.smart_chain, 'get_extractors_for_url', return_value=[]), \
             patch.object(handler.dead_link_detector, 'analyze_link', new_callable=AsyncMock) as dead_mock:

            from src.utils.content_detection import ContentType
            detect_mock.return_value = (ContentType.SCIENTIFIC_PAPER, ExtractionMethod.TRAFILATURA, 0.8)
            analyze_mock.return_value = MagicMock(social_media_preview=None)
            dead_mock.return_value = MagicMock(is_dead=False)

            result, metadata = await handler.extract_with_smart_fallback(url, settings)

            assert result is None
            assert metadata['extraction_successful'] is False

    @pytest.mark.asyncio
    async def test_binary_brightdata_result_rejected(self, make_settings):
        handler = SmartExtractionHandler()
        settings = make_settings()
        url = "https://example.com/paper.pdf"

        binary_result = _make_binary_result()

        with patch.object(handler.brightdata_extractor, 'extract', new_callable=AsyncMock, return_value=binary_result):

            metadata = {
                'url': url,
                'methods_tried': [],
                'brightdata_used': False,
            }
            result, meta = await handler._use_brightdata_fallback(url, None, 'scientific_paper', settings, metadata)

            assert result is None
            assert meta['extraction_successful'] is False

    @pytest.mark.asyncio
    async def test_clean_brightdata_result_accepted(self, make_settings):
        handler = SmartExtractionHandler()
        settings = make_settings()
        url = "https://example.com/article"

        clean_result = _make_clean_result("This is a good article with plenty of real words in it for testing. " * 10)

        with patch.object(handler.brightdata_extractor, 'extract', new_callable=AsyncMock, return_value=clean_result), \
             patch.object(handler.content_cleaner, 'clean_content', new_callable=AsyncMock, return_value=clean_result.content):

            metadata = {
                'url': url,
                'methods_tried': [],
                'brightdata_used': False,
                'social_media_preview': None,
            }
            result, meta = await handler._use_brightdata_fallback(url, None, 'general_web', settings, metadata)

            assert result is not None
            assert meta['extraction_successful'] is True


class TestBrightDataPostCleaningQualityGate:
    """BrightData fallback should reject content that is too sparse after cleaning."""

    @pytest.mark.asyncio
    async def test_rejects_cleaned_content_below_threshold(self, make_settings):
        """If cleaned content <50 words AND <10% of raw, extraction should fail."""
        handler = SmartExtractionHandler()
        settings = make_settings()
        url = "https://www.rtings.com/headphones/reviews/sony/wh-1000xm5"

        raw_content = "Navigation menu item " * 500  # 1000 words raw
        cleaned_content = "Menu Home About"  # 3 words cleaned (0.3% retention)

        bd_result = _make_clean_result(raw_content)

        with patch.object(handler.brightdata_extractor, 'extract', new_callable=AsyncMock, return_value=bd_result), \
             patch.object(handler.content_cleaner, 'clean_content', new_callable=AsyncMock, return_value=cleaned_content):

            metadata = {
                'url': url,
                'methods_tried': [],
                'brightdata_used': False,
                'social_media_preview': None,
            }
            result, meta = await handler._use_brightdata_fallback(url, None, 'review_site', settings, metadata)

            assert result is None
            assert meta['extraction_successful'] is False

    @pytest.mark.asyncio
    async def test_accepts_sufficient_cleaned_content(self, make_settings):
        """If cleaned content >=50 words, extraction should succeed regardless of retention."""
        handler = SmartExtractionHandler()
        settings = make_settings()
        url = "https://www.rtings.com/headphones/reviews/sony/wh-1000xm5"

        raw_content = "Navigation menu item " * 500  # 1000 words raw
        cleaned_content = "This is a real review. " * 30  # 150 words cleaned (15% retention)

        bd_result = _make_clean_result(raw_content)

        with patch.object(handler.brightdata_extractor, 'extract', new_callable=AsyncMock, return_value=bd_result), \
             patch.object(handler.content_cleaner, 'clean_content', new_callable=AsyncMock, return_value=cleaned_content):

            metadata = {
                'url': url,
                'methods_tried': [],
                'brightdata_used': False,
                'social_media_preview': None,
            }
            result, meta = await handler._use_brightdata_fallback(url, None, 'review_site', settings, metadata)

            assert result is not None
            assert meta['extraction_successful'] is True

    @pytest.mark.asyncio
    async def test_accepts_high_retention_ratio_even_if_short(self, make_settings):
        """If cleaned content >=10% of raw, accept even if <50 words."""
        handler = SmartExtractionHandler()
        settings = make_settings()
        url = "https://example.com/short-page"

        raw_content = "Short page content here. " * 10  # 40 words raw
        cleaned_content = "Short page content here. " * 5  # 20 words cleaned (50% retention)

        bd_result = _make_clean_result(raw_content)

        with patch.object(handler.brightdata_extractor, 'extract', new_callable=AsyncMock, return_value=bd_result), \
             patch.object(handler.content_cleaner, 'clean_content', new_callable=AsyncMock, return_value=cleaned_content):

            metadata = {
                'url': url,
                'methods_tried': [],
                'brightdata_used': False,
                'social_media_preview': None,
            }
            result, meta = await handler._use_brightdata_fallback(url, None, 'general_web', settings, metadata)

            assert result is not None
            assert meta['extraction_successful'] is True
