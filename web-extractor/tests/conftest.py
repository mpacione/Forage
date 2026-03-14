"""Shared test fixtures and factory functions."""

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


@pytest.fixture
def make_content_metadata():
    def _factory(**overrides):
        method = overrides.pop("extraction_method", ExtractionMethod.TRAFILATURA)
        defaults = {
            "url": "https://example.com/test-article",
            "scraped_at": datetime(2024, 6, 15, 12, 0, 0),
            "extraction_method": method,
            "methods_tried": [method],
            "word_count": 250,
            "character_count": 1500,
            "extraction_confidence": 0.85,
        }
        defaults.update(overrides)
        return ContentMetadata(**defaults)
    return _factory


@pytest.fixture
def make_extraction_result(make_content_metadata):
    def _factory(**overrides):
        defaults = {
            "metadata": make_content_metadata(),
            "content": "This is sample extracted content for testing purposes.",
            "status": ExtractionStatus.SUCCESS,
            "errors": [],
            "warnings": [],
            "response_time_ms": 150,
        }
        defaults.update(overrides)
        return ExtractionResult(**defaults)
    return _factory


@pytest.fixture
def make_settings():
    def _factory(**overrides):
        return Settings(**overrides)
    return _factory


@pytest.fixture
def make_archive_recovery_result():
    def _factory(**overrides):
        defaults = {
            "success": True,
            "archive_source": "wayback_machine",
            "archive_url": "https://web.archive.org/web/20240101/https://example.com",
            "archived_date": datetime(2024, 1, 1),
            "content": "<html><body>Recovered content from archive.</body></html>",
            "confidence": 0.90,
            "error_message": "",
            "methods_attempted": ["wayback_machine"],
        }
        defaults.update(overrides)
        return ArchiveRecoveryResult(**defaults)
    return _factory


@pytest.fixture
def make_archive_quality_metrics():
    def _factory(**overrides):
        defaults = {
            "content_length": 2500,
            "word_count": 400,
            "freshness_score": 0.80,
            "completeness_score": 0.75,
            "source_reliability": 0.90,
            "overall_score": 0.82,
        }
        defaults.update(overrides)
        return ArchiveQualityMetrics(**defaults)
    return _factory
