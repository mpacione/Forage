"""Tests for goose3 extractor."""

import pytest
from datetime import datetime
from unittest.mock import patch, Mock

from src.models import ExtractionMethod, ExtractionStatus
from src.config import Settings


class TestGoose3Extractor:
    """Test goose3 extractor behavior."""

    def test_extraction_method(self):
        """Should return goose3 extraction method."""
        from src.extractors.goose3 import Goose3Extractor
        
        extractor = Goose3Extractor()
        assert extractor.extraction_method == ExtractionMethod.GOOSE3

    @pytest.mark.asyncio
    async def test_extracts_article_with_high_precision(self):
        """Should extract article content with high precision and clean formatting."""
        from src.extractors.goose3 import Goose3Extractor
        
        # Mock goose3 extraction behavior
        mock_article = Mock()
        mock_article.cleaned_text = "This is clean, precisely extracted article content. " * 40  # ~200 words
        mock_article.title = "Precisely Extracted Article Title"
        mock_article.meta_description = "Article meta description"
        mock_article.authors = ["Precision Author"]
        mock_article.publish_date = "2024-01-15"
        mock_article.tags = ["precision", "extraction"]
        mock_article.movies = []  # No video content
        mock_article.final_url = "https://example.com/article"
        
        with patch('src.extractors.goose3.Goose') as mock_goose_class:
            mock_goose = Mock()
            mock_goose.extract.return_value = mock_article
            mock_goose_class.return_value = mock_goose
            
            extractor = Goose3Extractor()
            settings = Settings()
            
            result = await extractor.extract("https://example.com/article", settings)
            
            # Verify high-precision extraction
            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.extraction_method == ExtractionMethod.GOOSE3
            assert "Precisely Extracted Article Title" in result.content
            assert "precisely extracted article content" in result.content
            assert result.metadata.word_count > 150  # Substantial content
            assert result.metadata.extraction_confidence > 0.85  # High precision expectation
            assert result.response_time_ms >= 0

    @pytest.mark.asyncio
    async def test_handles_articles_without_metadata(self):
        """Should handle articles with minimal metadata gracefully."""
        from src.extractors.goose3 import Goose3Extractor
        
        mock_article = Mock()
        mock_article.cleaned_text = "Article content without much metadata. " * 20
        mock_article.title = ""  # No title
        mock_article.meta_description = ""
        mock_article.authors = []
        mock_article.publish_date = None
        mock_article.tags = []
        
        with patch('src.extractors.goose3.Goose') as mock_goose_class:
            mock_goose = Mock()
            mock_goose.extract.return_value = mock_article
            mock_goose_class.return_value = mock_goose
            
            extractor = Goose3Extractor()
            settings = Settings()
            
            result = await extractor.extract("https://example.com/minimal", settings)
            
            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count > 0
            assert result.content.strip() != ""

    @pytest.mark.asyncio
    async def test_handles_goose_extraction_failure(self):
        """Should handle goose3 extraction failures."""
        from src.extractors.goose3 import Goose3Extractor
        
        with patch('src.extractors.goose3.Goose') as mock_goose_class:
            mock_goose = Mock()
            mock_goose.extract.side_effect = Exception("Goose extraction failed")
            mock_goose_class.return_value = mock_goose
            
            extractor = Goose3Extractor()
            settings = Settings()
            
            with pytest.raises(Exception, match="Goose extraction failed"):
                await extractor.extract("https://example.com", settings)

    @pytest.mark.asyncio
    async def test_handles_empty_cleaned_text(self):
        """Should handle articles with no cleaned text."""
        from src.extractors.goose3 import Goose3Extractor
        
        mock_article = Mock()
        mock_article.cleaned_text = ""  # No content
        mock_article.title = "Title Only"
        
        with patch('src.extractors.goose3.Goose') as mock_goose_class:
            mock_goose = Mock()
            mock_goose.extract.return_value = mock_article
            mock_goose_class.return_value = mock_goose
            
            extractor = Goose3Extractor()
            settings = Settings()
            
            with pytest.raises(Exception, match="No readable content extracted"):
                await extractor.extract("https://example.com/empty", settings)

    @pytest.mark.asyncio
    async def test_extracts_embedded_content_information(self):
        """Should handle embedded content like videos and images."""
        from src.extractors.goose3 import Goose3Extractor
        
        mock_article = Mock()
        mock_article.cleaned_text = "Article with embedded content. " * 30
        mock_article.title = "Article with Media"
        mock_article.movies = ["https://example.com/video.mp4"]  # Has video
        mock_article.top_image = Mock()
        mock_article.top_image.src = "https://example.com/image.jpg"
        
        with patch('src.extractors.goose3.Goose') as mock_goose_class:
            mock_goose = Mock()
            mock_goose.extract.return_value = mock_article
            mock_goose_class.return_value = mock_goose
            
            extractor = Goose3Extractor()
            settings = Settings()
            
            result = await extractor.extract("https://example.com/media", settings)
            
            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count > 50
            # Should handle embedded content gracefully
            assert result.metadata.extraction_confidence > 0.7

    def test_calculates_precision_based_confidence(self):
        """Should calculate confidence emphasizing precision over recall."""
        from src.extractors.goose3 import Goose3Extractor
        
        extractor = Goose3Extractor()
        
        # High-precision content should get very high confidence
        high_precision_confidence = extractor._calculate_confidence(
            word_count=300,
            content="# Clean Title\n\nPrecisely extracted content with clear structure.",
            has_title=True,
            content_length=1000
        )
        assert high_precision_confidence > 0.85
        
        # Lower word count but clean should still get good confidence (precision focus)
        precision_confidence = extractor._calculate_confidence(
            word_count=100,
            content="Clean, well-extracted content",
            has_title=True,
            content_length=500
        )
        assert precision_confidence > 0.70
        
        # Very short content should get lower confidence
        short_confidence = extractor._calculate_confidence(
            word_count=10,
            content="Short text",
            has_title=False,
            content_length=50
        )
        assert short_confidence < 0.60