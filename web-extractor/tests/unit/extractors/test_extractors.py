"""Tests for extractor interfaces and implementations."""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, Mock, patch
from httpx import Response, Request

from src.models import ExtractionMethod, ExtractionStatus, ExtractionResult
from src.extractors.base import BaseExtractor
from src.config import Settings


class MockExtractor(BaseExtractor):
    """Mock extractor for testing."""
    
    def __init__(self, method: ExtractionMethod, success: bool = True):
        self.method = method
        self.success = success
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        return self.method
    
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Mock extraction implementation."""
        if not self.success:
            raise Exception("Mock extraction failed")
        
        from src.models import ContentMetadata
        
        metadata = ContentMetadata(
            url=url,
            scraped_at=datetime.now(),
            extraction_method=self.method,
            methods_tried=[self.method],
            word_count=100,
            character_count=500,
            extraction_confidence=0.95,
        )
        
        return ExtractionResult(
            metadata=metadata,
            content="# Mock Content\n\nThis is mock extracted content.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=500,
        )


class TestBaseExtractor:
    """Test base extractor functionality."""
    
    def test_base_extractor_is_abstract(self):
        """Should not be able to instantiate BaseExtractor directly."""
        with pytest.raises(TypeError):
            BaseExtractor()
    
    def test_concrete_extractor_implements_interface(self):
        """Should be able to create concrete extractor."""
        extractor = MockExtractor(ExtractionMethod.BRIGHTDATA_MARKDOWN)
        
        assert extractor.extraction_method == ExtractionMethod.BRIGHTDATA_MARKDOWN
        assert hasattr(extractor, 'extract')
    
    @pytest.mark.asyncio
    async def test_successful_extraction(self):
        """Should successfully extract content."""
        extractor = MockExtractor(ExtractionMethod.BRIGHTDATA_MARKDOWN)
        settings = Settings()
        
        result = await extractor.extract("https://example.com", settings)
        
        assert result.status == ExtractionStatus.SUCCESS
        assert result.content == "# Mock Content\n\nThis is mock extracted content."
        assert result.metadata.extraction_method == ExtractionMethod.BRIGHTDATA_MARKDOWN
        assert result.metadata.word_count == 100
        assert result.response_time_ms == 500
    
    @pytest.mark.asyncio
    async def test_failed_extraction(self):
        """Should handle extraction failures."""
        extractor = MockExtractor(ExtractionMethod.BRIGHTDATA_MARKDOWN, success=False)
        settings = Settings()
        
        with pytest.raises(Exception, match="Mock extraction failed"):
            await extractor.extract("https://example.com", settings)
    
    def test_extraction_method_property(self):
        """Should return correct extraction method."""
        extractor = MockExtractor(ExtractionMethod.TRAFILATURA)
        
        assert extractor.extraction_method == ExtractionMethod.TRAFILATURA


class TestExtractionChain:
    """Test extraction chain functionality."""
    
    @pytest.mark.asyncio
    async def test_first_extractor_success(self):
        """Should use first extractor when successful."""
        from src.extractors.base import ExtractionChain
        
        extractor1 = MockExtractor(ExtractionMethod.BRIGHTDATA_MARKDOWN, success=True)
        extractor2 = MockExtractor(ExtractionMethod.READABILITY, success=True)
        
        chain = ExtractionChain([extractor1, extractor2])
        settings = Settings()
        
        result = await chain.extract("https://example.com", settings)
        
        assert result.status == ExtractionStatus.SUCCESS
        assert result.metadata.extraction_method == ExtractionMethod.BRIGHTDATA_MARKDOWN
        assert result.metadata.methods_tried == [ExtractionMethod.BRIGHTDATA_MARKDOWN]
    
    @pytest.mark.asyncio
    async def test_fallback_to_second_extractor(self):
        """Should fallback to second extractor when first fails."""
        from src.extractors.base import ExtractionChain
        
        extractor1 = MockExtractor(ExtractionMethod.BRIGHTDATA_MARKDOWN, success=False)
        extractor2 = MockExtractor(ExtractionMethod.READABILITY, success=True)
        
        chain = ExtractionChain([extractor1, extractor2])
        settings = Settings()
        
        result = await chain.extract("https://example.com", settings)
        
        assert result.status == ExtractionStatus.SUCCESS
        assert result.metadata.extraction_method == ExtractionMethod.READABILITY
        # Should track that we tried both methods
        assert ExtractionMethod.BRIGHTDATA_MARKDOWN in result.metadata.methods_tried
        assert ExtractionMethod.READABILITY in result.metadata.methods_tried
    
    @pytest.mark.asyncio
    async def test_all_extractors_fail(self):
        """Should return failed status when all extractors fail."""
        from src.extractors.base import ExtractionChain
        
        extractor1 = MockExtractor(ExtractionMethod.BRIGHTDATA_MARKDOWN, success=False)
        extractor2 = MockExtractor(ExtractionMethod.READABILITY, success=False)
        extractor3 = MockExtractor(ExtractionMethod.TRAFILATURA, success=False)
        
        chain = ExtractionChain([extractor1, extractor2, extractor3])
        settings = Settings()
        
        result = await chain.extract("https://example.com", settings)
        
        assert result.status == ExtractionStatus.FAILED
        assert len(result.errors) > 0
        assert len(result.metadata.methods_tried) == 3
        assert result.content == ""
    
    @pytest.mark.asyncio
    async def test_empty_extractor_chain(self):
        """Should handle empty extractor chain."""
        from src.extractors.base import ExtractionChain
        
        chain = ExtractionChain([])
        settings = Settings()
        
        result = await chain.extract("https://example.com", settings)
        
        assert result.status == ExtractionStatus.FAILED
        assert "No extractors configured" in result.errors