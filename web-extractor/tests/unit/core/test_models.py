"""Tests for data models."""

import pytest
from datetime import datetime
from pydantic import ValidationError
from web_extractor.models import (
    ExtractionMethod,
    ExtractionStatus,
    ContentMetadata,
    ExtractionResult,
)


class TestExtractionMethod:
    """Test ExtractionMethod enum."""

    def test_has_all_required_methods(self):
        """Should have all extraction methods defined."""
        assert ExtractionMethod.BRIGHTDATA_MARKDOWN == "brightdata_markdown"
        assert ExtractionMethod.BRIGHTDATA_HTML == "brightdata_html"
        assert ExtractionMethod.TRAFILATURA == "trafilatura"
        assert ExtractionMethod.YOUTUBE_TRANSCRIPT == "youtube_transcript"
        assert ExtractionMethod.PDF_EXTRACTION == "pdf_extraction"

    def test_jina_reader_extraction_method_exists(self):
        assert ExtractionMethod.JINA_READER == "jina_reader"

    def test_ytdlp_subtitles_extraction_method_exists(self):
        assert ExtractionMethod.YTDLP_SUBTITLES == "ytdlp_subtitles"

    def test_ytdlp_metadata_extraction_method_exists(self):
        assert ExtractionMethod.YTDLP_METADATA == "ytdlp_metadata"

    def test_oembed_extraction_method_exists(self):
        assert ExtractionMethod.OEMBED == "oembed"


class TestExtractionStatus:
    """Test ExtractionStatus enum."""

    def test_has_all_required_statuses(self):
        """Should have all extraction statuses defined."""
        assert ExtractionStatus.SUCCESS == "success"
        assert ExtractionStatus.PARTIAL == "partial"
        assert ExtractionStatus.FAILED == "failed"


class TestContentMetadata:
    """Test ContentMetadata model."""

    def test_creates_valid_metadata(self):
        """Should create valid metadata with all required fields."""
        metadata = ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=100,
            character_count=500,
            extraction_confidence=0.95,
        )

        assert str(metadata.url) == "https://example.com/"
        assert metadata.extraction_method == ExtractionMethod.BRIGHTDATA_MARKDOWN
        assert metadata.word_count == 100
        assert metadata.character_count == 500
        assert metadata.extraction_confidence == 0.95
        from web_extractor.version import __version__
        assert metadata.scraper_version == __version__

    def test_validates_confidence_range(self):
        """Should validate extraction confidence is between 0 and 1."""
        # Test valid confidence
        ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=100,
            character_count=500,
            extraction_confidence=0.0,
        )

        ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=100,
            character_count=500,
            extraction_confidence=1.0,
        )

        # Test invalid confidence > 1
        with pytest.raises(ValidationError):
            ContentMetadata(
                url="https://example.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
                word_count=100,
                character_count=500,
                extraction_confidence=1.5,
            )

        # Test invalid confidence < 0
        with pytest.raises(ValidationError):
            ContentMetadata(
                url="https://example.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
                word_count=100,
                character_count=500,
                extraction_confidence=-0.1,
            )

    def test_validates_url_format(self):
        """Should validate URL format."""
        # Valid HTTP URL
        ContentMetadata(
            url="http://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=100,
            character_count=500,
            extraction_confidence=0.9,
        )

        # Valid HTTPS URL
        ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=100,
            character_count=500,
            extraction_confidence=0.9,
        )

        # Invalid URL format
        with pytest.raises(ValidationError):
            ContentMetadata(
                url="not-a-url",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
                word_count=100,
                character_count=500,
            )


class TestExtractionResult:
    """Test ExtractionResult model."""

    def test_creates_valid_result(self):
        """Should create valid extraction result."""
        metadata = ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=100,
            character_count=500,
            extraction_confidence=0.95,
        )

        result = ExtractionResult(
            metadata=metadata,
            content="# Test Content\n\nThis is test content.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=1250,
        )

        assert result.metadata == metadata
        assert result.content == "# Test Content\n\nThis is test content."
        assert result.status == ExtractionStatus.SUCCESS
        assert result.response_time_ms == 1250
        assert result.errors == []
        assert result.warnings == []

    def test_allows_errors_and_warnings(self):
        """Should allow errors and warnings lists."""
        metadata = ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[
                ExtractionMethod.BRIGHTDATA_MARKDOWN,
                ExtractionMethod.TRAFILATURA,
            ],
            word_count=50,
            character_count=250,
            extraction_confidence=0.7,
        )

        result = ExtractionResult(
            metadata=metadata,
            content="Partial content",
            status=ExtractionStatus.PARTIAL,
            errors=["Primary extraction failed"],
            warnings=["Low confidence score"],
            response_time_ms=3000,
        )

        assert result.errors == ["Primary extraction failed"]
        assert result.warnings == ["Low confidence score"]
        assert result.status == ExtractionStatus.PARTIAL