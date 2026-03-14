"""Tests for conftest factory functions."""

import pytest
from datetime import datetime

from web_extractor.models import (
    ContentMetadata,
    ExtractionResult,
    ExtractionStatus,
    ExtractionMethod,
    ArchiveRecoveryResult,
    ArchiveQualityMetrics,
)
from web_extractor.config import Settings


class TestMakeContentMetadata:
    """Factory should produce valid ContentMetadata with sensible defaults."""

    def test_returns_valid_content_metadata_with_defaults(self, make_content_metadata):
        metadata = make_content_metadata()
        assert isinstance(metadata, ContentMetadata)
        assert metadata.word_count > 0
        assert metadata.character_count > 0
        assert 0.0 <= metadata.extraction_confidence <= 1.0
        assert isinstance(metadata.scraped_at, datetime)

    def test_overrides_are_applied(self, make_content_metadata):
        metadata = make_content_metadata(
            url="https://custom.example.com/page",
            word_count=999,
            extraction_method=ExtractionMethod.JINA_READER,
        )
        assert str(metadata.url) == "https://custom.example.com/page"
        assert metadata.word_count == 999
        assert metadata.extraction_method == ExtractionMethod.JINA_READER

    def test_methods_tried_defaults_to_list_with_extraction_method(self, make_content_metadata):
        metadata = make_content_metadata(extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN)
        assert ExtractionMethod.BRIGHTDATA_MARKDOWN in metadata.methods_tried


class TestMakeExtractionResult:
    """Factory should produce valid ExtractionResult with sensible defaults."""

    def test_returns_valid_extraction_result_with_defaults(self, make_extraction_result):
        result = make_extraction_result()
        assert isinstance(result, ExtractionResult)
        assert isinstance(result.metadata, ContentMetadata)
        assert result.status == ExtractionStatus.SUCCESS
        assert len(result.content) > 0
        assert result.response_time_ms >= 0

    def test_overrides_are_applied(self, make_extraction_result):
        result = make_extraction_result(
            content="Custom content here",
            status=ExtractionStatus.FAILED,
            errors=["Something went wrong"],
        )
        assert result.content == "Custom content here"
        assert result.status == ExtractionStatus.FAILED
        assert "Something went wrong" in result.errors

    def test_metadata_overrides_are_applied(self, make_extraction_result, make_content_metadata):
        custom_metadata = make_content_metadata(word_count=42)
        result = make_extraction_result(metadata=custom_metadata)
        assert result.metadata.word_count == 42


class TestMakeSettings:
    """Factory should produce valid Settings with sensible defaults."""

    def test_returns_valid_settings_with_defaults(self, make_settings):
        settings = make_settings()
        assert isinstance(settings, Settings)
        assert settings.max_retries > 0
        assert settings.extraction_global_timeout > 0

    def test_overrides_are_applied(self, make_settings):
        settings = make_settings(
            brightdata_api_key="test_key_123",
            max_retries=5,
        )
        assert settings.brightdata_api_key == "test_key_123"
        assert settings.max_retries == 5


class TestMakeArchiveRecoveryResult:
    """Factory should produce valid ArchiveRecoveryResult with sensible defaults."""

    def test_returns_successful_recovery_by_default(self, make_archive_recovery_result):
        result = make_archive_recovery_result()
        assert isinstance(result, ArchiveRecoveryResult)
        assert result.success is True
        assert len(result.content) > 0
        assert result.confidence > 0.0

    def test_overrides_are_applied(self, make_archive_recovery_result):
        result = make_archive_recovery_result(
            success=False,
            archive_source="permacc",
            content="",
            confidence=0.0,
            error_message="Not found",
        )
        assert result.success is False
        assert result.archive_source == "permacc"
        assert result.error_message == "Not found"


class TestMakeArchiveQualityMetrics:
    """Factory should produce valid ArchiveQualityMetrics with sensible defaults."""

    def test_returns_valid_metrics_with_defaults(self, make_archive_quality_metrics):
        metrics = make_archive_quality_metrics()
        assert isinstance(metrics, ArchiveQualityMetrics)
        assert metrics.content_length > 0
        assert metrics.word_count > 0
        assert 0.0 <= metrics.overall_score <= 1.0

    def test_overrides_are_applied(self, make_archive_quality_metrics):
        metrics = make_archive_quality_metrics(
            content_length=5000,
            overall_score=0.99,
        )
        assert metrics.content_length == 5000
        assert metrics.overall_score == 0.99
