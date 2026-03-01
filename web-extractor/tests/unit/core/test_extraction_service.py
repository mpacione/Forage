"""Tests for ExtractionService CLI adapter."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime

from src.models import (
    ExtractionResult,
    ExtractionStatus,
    ExtractionMethod,
    ContentMetadata,
)
from src.config import Settings


class TestExtractionService:
    """ExtractionService should wrap SmartExtractionHandler with a clean interface."""

    def test_can_instantiate(self):
        from src.extraction_service import ExtractionService
        service = ExtractionService()
        assert service is not None

    @pytest.mark.asyncio
    async def test_extract_returns_extraction_result_on_success(self, make_extraction_result):
        from src.extraction_service import ExtractionService

        expected_result = make_extraction_result(content="Extracted content from service")
        mock_metadata = {
            "extraction_successful": True,
            "final_method": "trafilatura",
            "methods_tried": ["trafilatura"],
            "content_type": "general_web",
        }

        service = ExtractionService()
        with patch.object(
            service._handler,
            "extract_with_smart_fallback",
            new_callable=AsyncMock,
            return_value=(expected_result, mock_metadata),
        ):
            result = await service.extract("https://example.com", Settings())

        assert result is not None
        assert result.status == ExtractionStatus.SUCCESS
        assert result.content == "Extracted content from service"

    @pytest.mark.asyncio
    async def test_extract_returns_none_on_failure(self):
        from src.extraction_service import ExtractionService

        mock_metadata = {
            "extraction_successful": False,
            "error": "All extractors failed",
        }

        service = ExtractionService()
        with patch.object(
            service._handler,
            "extract_with_smart_fallback",
            new_callable=AsyncMock,
            return_value=(None, mock_metadata),
        ):
            result = await service.extract("https://example.com", Settings())

        assert result is None

    def test_get_summary_returns_formatted_string(self):
        from src.extraction_service import ExtractionService

        service = ExtractionService()
        metadata = {
            "url": "https://example.com",
            "extraction_successful": True,
            "final_method": "trafilatura",
            "brightdata_used": False,
            "quality_analysis": {"word_count": 500},
        }

        summary = service.get_summary(metadata)
        assert isinstance(summary, str)
        assert "Success" in summary or "✅" in summary

    def test_get_summary_returns_failure_message(self):
        from src.extraction_service import ExtractionService

        service = ExtractionService()
        metadata = {
            "url": "https://example.com",
            "extraction_successful": False,
        }

        summary = service.get_summary(metadata)
        assert "failed" in summary.lower() or "❌" in summary

    def test_get_stats_returns_dict(self):
        from src.extraction_service import ExtractionService

        service = ExtractionService()
        stats = service.get_stats()
        assert isinstance(stats, dict)

    def test_get_stats_contains_message_when_no_extractions(self):
        from src.extraction_service import ExtractionService

        service = ExtractionService()
        stats = service.get_stats()
        assert "message" in stats or "total_extractions" in stats

    def test_no_global_singleton_in_handler_module(self):
        """The smart_handler global singleton should not exist."""
        import src.utils.smart_extraction_handler as handler_module

        assert not hasattr(handler_module, "smart_handler"), (
            "Global smart_handler singleton still exists in smart_extraction_handler module"
        )
