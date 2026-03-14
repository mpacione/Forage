"""Tests for ExtractionService public API."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime

from web_extractor.models import (
    ExtractionResult,
    ExtractionStatus,
    ExtractionMethod,
    ContentMetadata,
)
from web_extractor.config import Settings


class TestExtractionService:
    """ExtractionService should wrap the V2 pipeline with a clean interface."""

    def test_can_instantiate(self):
        from web_extractor.extraction_service import ExtractionService
        service = ExtractionService()
        assert service is not None

    @pytest.mark.asyncio
    async def test_extract_returns_extraction_result_on_success(self, make_extraction_result):
        from web_extractor.extraction_service import ExtractionService

        expected_result = make_extraction_result(content="Extracted content from service")
        mock_metadata = {
            "extraction_successful": True,
            "final_method": "trafilatura",
            "methods_tried": ["trafilatura"],
            "content_type": "general_web",
        }

        service = ExtractionService()
        with patch.object(
            service._pipeline,
            "extract",
            new_callable=AsyncMock,
            return_value=(expected_result, mock_metadata),
        ):
            result = await service.extract("https://example.com", Settings())

        assert result is not None
        assert result.status == ExtractionStatus.SUCCESS
        assert result.content == "Extracted content from service"

    @pytest.mark.asyncio
    async def test_extract_returns_none_on_failure(self):
        from web_extractor.extraction_service import ExtractionService

        mock_metadata = {
            "extraction_successful": False,
            "error": "All extractors failed",
        }

        service = ExtractionService()
        with patch.object(
            service._pipeline,
            "extract",
            new_callable=AsyncMock,
            return_value=(None, mock_metadata),
        ):
            result = await service.extract("https://example.com", Settings())

        assert result is None

    @pytest.mark.asyncio
    async def test_extract_with_metadata_returns_tuple(self, make_extraction_result):
        from web_extractor.extraction_service import ExtractionService

        expected_result = make_extraction_result(content="Article content")
        mock_metadata = {
            "final_method": "jina_reader",
            "methods_tried": ["trafilatura", "jina_reader"],
        }

        service = ExtractionService()
        with patch.object(
            service._pipeline,
            "extract",
            new_callable=AsyncMock,
            return_value=(expected_result, mock_metadata),
        ):
            result, metadata = await service.extract_with_metadata(
                "https://example.com", Settings()
            )

        assert result is not None
        assert metadata["final_method"] == "jina_reader"

    def test_get_summary_returns_success_message(self):
        from web_extractor.extraction_service import ExtractionService

        service = ExtractionService()
        metadata = {
            "url": "https://example.com",
            "final_method": "trafilatura",
            "methods_tried": ["trafilatura"],
        }

        summary = service.get_summary(metadata)
        assert isinstance(summary, str)
        assert "Success" in summary or "✅" in summary

    def test_get_summary_returns_failure_message(self):
        from web_extractor.extraction_service import ExtractionService

        service = ExtractionService()
        metadata = {
            "url": "https://example.com",
            "final_method": None,
            "methods_tried": ["trafilatura", "jina_reader"],
        }

        summary = service.get_summary(metadata)
        assert "failed" in summary.lower() or "❌" in summary

    def test_get_stats_returns_dict(self):
        from web_extractor.extraction_service import ExtractionService

        service = ExtractionService()
        stats = service.get_stats()
        assert isinstance(stats, dict)
