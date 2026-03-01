"""Tests for quality-based escalation to premium extractors."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.models import ExtractionResult, ExtractionMethod, ExtractionStatus, ContentMetadata, ContentType
from src.config import Settings
from datetime import datetime


class TestQualityEscalation:
    """Test quality-based escalation logic."""

    @pytest.mark.asyncio
    async def test_escalates_low_confidence_results_to_brightdata(self):
        """Should escalate to BrightData when free extractors have <70% confidence."""
        from src.extractors.base import ExtractionChain
        
        # Create mock extractors with low confidence results
        mock_extractor1 = AsyncMock()
        mock_extractor1.extraction_method = ExtractionMethod.TRAFILATURA
        mock_extractor1.extract.return_value = ExtractionResult(
            metadata=ContentMetadata(
                url="https://difficult-site.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.TRAFILATURA,
                methods_tried=[ExtractionMethod.TRAFILATURA],
                word_count=25,
                character_count=150,
                extraction_confidence=0.60,  # Below 70% threshold
            ),
            content="Small amount of text extracted.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=500,
        )
        
        # Mock BrightData extractor with better result
        mock_brightdata = AsyncMock()
        mock_brightdata.extraction_method = ExtractionMethod.BRIGHTDATA_MARKDOWN
        mock_brightdata.extract.return_value = ExtractionResult(
            metadata=ContentMetadata(
                url="https://difficult-site.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                methods_tried=[ExtractionMethod.TRAFILATURA, ExtractionMethod.BRIGHTDATA_MARKDOWN],
                word_count=500,
                character_count=3000,
                extraction_confidence=0.90,  # High quality
            ),
            content="Comprehensive content extracted with premium method.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=2000,
        )
        
        # Create chain with quality escalation enabled
        extractors = [mock_extractor1, mock_brightdata]
        chain = ExtractionChain(extractors)
        settings = Settings(brightdata_api_key="test_key", quality_threshold=0.70)
        
        # Test extraction with escalation
        result = await chain.extract_with_quality_escalation("https://difficult-site.com", settings)
        
        # Should have tried both extractors due to low confidence
        mock_extractor1.extract.assert_called_once()
        mock_brightdata.extract.assert_called_once()
        
        # Should return the better result (BrightData)
        assert result.metadata.extraction_method == ExtractionMethod.BRIGHTDATA_MARKDOWN
        assert result.metadata.extraction_confidence == 0.90
        assert result.metadata.word_count == 500

    @pytest.mark.asyncio
    async def test_does_not_escalate_high_confidence_results(self):
        """Should not escalate to BrightData when free extractors have ≥70% confidence."""
        from src.extractors.base import ExtractionChain
        
        # Create mock extractor with high confidence result
        mock_extractor1 = AsyncMock()
        mock_extractor1.extraction_method = ExtractionMethod.NEWSPAPER3K
        mock_extractor1.extract.return_value = ExtractionResult(
            metadata=ContentMetadata(
                url="https://news-site.com/article",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.NEWSPAPER3K,
                methods_tried=[ExtractionMethod.NEWSPAPER3K],
                word_count=250,
                character_count=1500,
                extraction_confidence=0.95,  # High confidence
            ),
            content="High quality news article extracted successfully.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=300,
        )
        
        # Mock BrightData extractor (should NOT be called)
        mock_brightdata = AsyncMock()
        mock_brightdata.extraction_method = ExtractionMethod.BRIGHTDATA_MARKDOWN
        
        # Create chain
        extractors = [mock_extractor1, mock_brightdata]
        chain = ExtractionChain(extractors)
        settings = Settings(brightdata_api_key="test_key", quality_threshold=0.70)
        
        # Test extraction
        result = await chain.extract_with_quality_escalation("https://news-site.com/article", settings)
        
        # Should have tried only the first extractor
        mock_extractor1.extract.assert_called_once()
        mock_brightdata.extract.assert_not_called()  # Should not escalate
        
        # Should return the good result
        assert result.metadata.extraction_method == ExtractionMethod.NEWSPAPER3K
        assert result.metadata.extraction_confidence == 0.95

    @pytest.mark.asyncio
    async def test_escalates_low_word_count_results(self):
        """Should escalate when word count is too low even if confidence is decent."""
        from src.extractors.base import ExtractionChain
        
        # Create mock extractor with decent confidence but very low word count
        mock_extractor1 = AsyncMock()
        mock_extractor1.extraction_method = ExtractionMethod.GOOSE3
        mock_extractor1.extract.return_value = ExtractionResult(
            metadata=ContentMetadata(
                url="https://complex-site.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.GOOSE3,
                methods_tried=[ExtractionMethod.GOOSE3],
                word_count=8,  # Very low word count
                character_count=50,
                extraction_confidence=0.75,  # Decent confidence
            ),
            content="Very short text.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=200,
        )
        
        # Mock BrightData with better content
        mock_brightdata = AsyncMock()
        mock_brightdata.extraction_method = ExtractionMethod.BRIGHTDATA_MARKDOWN
        mock_brightdata.extract.return_value = ExtractionResult(
            metadata=ContentMetadata(
                url="https://complex-site.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                methods_tried=[ExtractionMethod.GOOSE3, ExtractionMethod.BRIGHTDATA_MARKDOWN],
                word_count=300,
                character_count=2000,
                extraction_confidence=0.85,
            ),
            content="Much more comprehensive content extracted.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=1500,
        )
        
        extractors = [mock_extractor1, mock_brightdata]
        chain = ExtractionChain(extractors)
        settings = Settings(brightdata_api_key="test_key", quality_threshold=0.70, min_word_count=50)
        
        # Test extraction - should escalate due to low word count
        result = await chain.extract_with_quality_escalation("https://complex-site.com", settings)
        
        # Both extractors should be called
        mock_extractor1.extract.assert_called_once()
        mock_brightdata.extract.assert_called_once()
        
        # Should choose BrightData result due to better content quality
        assert result.metadata.word_count == 300

    @pytest.mark.asyncio  
    async def test_quality_escalation_respects_budget_limits(self):
        """Should respect budget limits when deciding whether to escalate."""
        from src.extractors.base import ExtractionChain
        
        # Mock low-quality free result
        mock_extractor1 = AsyncMock()
        mock_extractor1.extraction_method = ExtractionMethod.READABILITY
        mock_extractor1.extract.return_value = ExtractionResult(
            metadata=ContentMetadata(
                url="https://expensive-site.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.READABILITY,
                methods_tried=[ExtractionMethod.READABILITY],
                word_count=30,
                character_count=200,
                extraction_confidence=0.65,  # Below threshold
            ),
            content="Low quality result.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=400,
        )
        
        # Mock BrightData (should not be called due to budget)
        mock_brightdata = AsyncMock()
        mock_brightdata.extraction_method = ExtractionMethod.BRIGHTDATA_MARKDOWN
        
        extractors = [mock_extractor1, mock_brightdata]
        chain = ExtractionChain(extractors)
        settings = Settings(
            brightdata_api_key="test_key", 
            quality_threshold=0.70,
            daily_budget=0.005,  # Very low budget
            current_spending=0.004  # Almost at limit
        )
        
        # Test extraction - should NOT escalate due to budget
        result = await chain.extract_with_quality_escalation("https://expensive-site.com", settings)
        
        # Only free extractor should be called
        mock_extractor1.extract.assert_called_once()
        mock_brightdata.extract.assert_not_called()  # Budget protection
        
        # Should return the free result despite low quality
        assert result.metadata.extraction_method == ExtractionMethod.READABILITY

    @pytest.mark.asyncio
    async def test_escalates_to_playwright_for_bot_blocking(self):
        """Should escalate to Playwright when traditional extractors get 403 errors."""
        from src.extractors.base import ExtractionChain
        from src.extractors.playwright import PlaywrightExtractor
        
        # Mock traditional extractor getting 403 forbidden
        mock_traditional = AsyncMock()
        mock_traditional.extraction_method = ExtractionMethod.TRAFILATURA
        mock_traditional.extract.return_value = ExtractionResult(
            metadata=ContentMetadata(
                url="https://bot-protected-site.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.TRAFILATURA,
                methods_tried=[ExtractionMethod.TRAFILATURA],
                word_count=0,
                character_count=0,
                extraction_confidence=0.0,
            ),
            content="",
            status=ExtractionStatus.FAILED,
            errors=["Client error '403 Forbidden' for url"],
            response_time_ms=200,
        )
        
        # Mock Playwright succeeding with browser automation
        mock_playwright = AsyncMock()
        mock_playwright.extraction_method = ExtractionMethod.PLAYWRIGHT
        mock_playwright.extract.return_value = ExtractionResult(
            metadata=ContentMetadata(
                url="https://bot-protected-site.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.PLAYWRIGHT,
                methods_tried=[ExtractionMethod.TRAFILATURA, ExtractionMethod.PLAYWRIGHT],
                word_count=150,
                character_count=900,
                extraction_confidence=0.85,
            ),
            content="Content successfully extracted with browser automation.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=2000,
        )
        
        extractors = [mock_traditional]  # Only include traditional extractor
        chain = ExtractionChain(extractors)
        settings = Settings()
        
        # Mock the Playwright import and creation in _find_playwright_extractor  
        with patch('src.extractors.playwright.PlaywrightExtractor', return_value=mock_playwright):
            # Test extraction - should fallback to Playwright after 403
            result = await chain.extract_with_bot_detection_bypass("https://bot-protected-site.com", settings)
        
        # Should try both extractors
        mock_traditional.extract.assert_called_once()
        mock_playwright.extract.assert_called_once()
        
        # Should return Playwright result after 403 bypass
        assert result.metadata.extraction_method == ExtractionMethod.PLAYWRIGHT
        assert result.status == ExtractionStatus.SUCCESS


class TestQualityMetrics:
    """Test quality evaluation metrics."""

    def test_calculates_composite_quality_score(self):
        """Should calculate quality score from multiple factors."""
        from src.extractors.base import QualityEvaluator
        
        evaluator = QualityEvaluator()
        
        # High quality result
        high_quality = ExtractionResult(
            metadata=ContentMetadata(
                url="https://example.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.NEWSPAPER3K,
                methods_tried=[ExtractionMethod.NEWSPAPER3K],
                word_count=1000,
                character_count=6000,
                extraction_confidence=0.95,
            ),
            content="# Article Title\n\nLong, well-structured article content with multiple paragraphs.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=500,
        )
        
        # Low quality result
        low_quality = ExtractionResult(
            metadata=ContentMetadata(
                url="https://example.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.TRAFILATURA,
                methods_tried=[ExtractionMethod.TRAFILATURA],
                word_count=15,
                character_count=80,
                extraction_confidence=0.40,
            ),
            content="Short text",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=200,
        )
        
        high_score = evaluator.calculate_quality_score(high_quality)
        low_score = evaluator.calculate_quality_score(low_quality)
        
        assert high_score > low_score
        assert high_score > 0.80  # Should be high quality
        assert low_score < 0.60   # Should be low quality

    def test_prefers_higher_word_count_with_same_confidence(self):
        """Should prefer results with higher word count when confidence is similar."""
        from src.extractors.base import QualityEvaluator
        
        evaluator = QualityEvaluator()
        
        # Same confidence, different word counts
        result_long = self._create_test_result(word_count=500, confidence=0.80)
        result_short = self._create_test_result(word_count=50, confidence=0.80)
        
        score_long = evaluator.calculate_quality_score(result_long)
        score_short = evaluator.calculate_quality_score(result_short)
        
        assert score_long > score_short

    def _create_test_result(self, word_count: int, confidence: float) -> ExtractionResult:
        """Helper to create test extraction results."""
        return ExtractionResult(
            metadata=ContentMetadata(
                url="https://test.com",
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.TRAFILATURA,
                methods_tried=[ExtractionMethod.TRAFILATURA],
                word_count=word_count,
                character_count=word_count * 6,  # Approximate character count
                extraction_confidence=confidence,
            ),
            content="Test content" * word_count,
            status=ExtractionStatus.SUCCESS,
            response_time_ms=300,
        )