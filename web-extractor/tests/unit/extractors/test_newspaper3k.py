"""Tests for newspaper3k extractor."""

import pytest
from datetime import datetime
from unittest.mock import patch, Mock
import httpx

from src.models import ExtractionMethod, ExtractionStatus
from src.config import Settings


class TestNewspaper3kExtractor:
    """Test newspaper3k extractor behavior."""

    def test_extraction_method(self):
        """Should return newspaper3k extraction method."""
        from src.extractors.newspaper3k import Newspaper3kExtractor
        
        extractor = Newspaper3kExtractor()
        assert extractor.extraction_method == ExtractionMethod.NEWSPAPER3K

    @pytest.mark.asyncio
    async def test_extracts_news_article_successfully(self):
        """Should extract content from news article with high confidence."""
        from src.extractors.newspaper3k import Newspaper3kExtractor
        
        # Mock newspaper3k Article behavior
        mock_article = Mock()
        mock_article.title = "Breaking News: Major Development"
        mock_article.text = "This is a comprehensive news article about a major development in the industry. " * 50  # ~50 words repeated
        mock_article.authors = ["John Reporter", "Jane Journalist"]
        mock_article.publish_date = datetime(2024, 1, 15)
        mock_article.summary = "Major development announced today."
        mock_article.keywords = ["news", "development", "industry"]
        mock_article.meta_keywords = "breaking news, development"
        mock_article.canonical_link = "https://news.example.com/article"
        mock_article.top_image = "https://news.example.com/image.jpg"
        
        with patch('src.extractors.newspaper3k.Article') as mock_article_class:
            mock_article_class.return_value = mock_article
            
            extractor = Newspaper3kExtractor()
            settings = Settings()
            
            result = await extractor.extract("https://news.example.com/article", settings)
            
            # Verify successful extraction
            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.extraction_method == ExtractionMethod.NEWSPAPER3K
            assert "Breaking News: Major Development" in result.content
            assert result.metadata.word_count > 100  # Should extract substantial content
            assert result.metadata.extraction_confidence > 0.8  # High confidence for news articles
            assert result.response_time_ms >= 0

    @pytest.mark.asyncio
    async def test_extracts_metadata_from_news_article(self):
        """Should extract rich metadata from news articles."""
        from src.extractors.newspaper3k import Newspaper3kExtractor
        
        mock_article = Mock()
        mock_article.title = "Tech Innovation Article"
        mock_article.text = "Technology content here. " * 100  # Substantial content
        mock_article.authors = ["Tech Writer"]
        mock_article.publish_date = datetime(2024, 1, 15)
        mock_article.summary = "Article about tech innovation."
        mock_article.keywords = ["tech", "innovation"]
        
        with patch('src.extractors.newspaper3k.Article') as mock_article_class:
            mock_article_class.return_value = mock_article
            
            extractor = Newspaper3kExtractor()
            settings = Settings()
            
            result = await extractor.extract("https://tech.example.com/innovation", settings)
            
            # Should include metadata in content
            assert "Tech Innovation Article" in result.content
            assert result.metadata.word_count > 50
            assert result.metadata.extraction_confidence > 0.7

    @pytest.mark.asyncio
    async def test_handles_article_without_title(self):
        """Should handle articles that have no title gracefully."""
        from src.extractors.newspaper3k import Newspaper3kExtractor
        
        mock_article = Mock()
        mock_article.title = ""  # No title
        mock_article.text = "Article content without a title. " * 30
        mock_article.authors = []
        mock_article.publish_date = None
        
        with patch('src.extractors.newspaper3k.Article') as mock_article_class:
            mock_article_class.return_value = mock_article
            
            extractor = Newspaper3kExtractor()
            settings = Settings()
            
            result = await extractor.extract("https://example.com/no-title", settings)
            
            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count > 0
            assert result.content.strip() != ""

    @pytest.mark.asyncio
    async def test_handles_newspaper_download_failure(self):
        """Should handle newspaper3k download failures."""
        from src.extractors.newspaper3k import Newspaper3kExtractor
        
        with patch('src.extractors.newspaper3k.Article') as mock_article_class:
            mock_article = Mock()
            mock_article.download.side_effect = Exception("Download failed")
            mock_article_class.return_value = mock_article
            
            extractor = Newspaper3kExtractor()
            settings = Settings()
            
            with pytest.raises(Exception, match="Download failed"):
                await extractor.extract("https://example.com", settings)

    @pytest.mark.asyncio
    async def test_handles_empty_article_content(self):
        """Should handle articles with no extractable text."""
        from src.extractors.newspaper3k import Newspaper3kExtractor
        
        mock_article = Mock()
        mock_article.title = "Title Only"
        mock_article.text = ""  # No content
        mock_article.authors = []
        
        with patch('src.extractors.newspaper3k.Article') as mock_article_class:
            mock_article_class.return_value = mock_article
            
            extractor = Newspaper3kExtractor()
            settings = Settings()
            
            with pytest.raises(Exception, match="No readable content extracted"):
                await extractor.extract("https://example.com/empty", settings)

    def test_calculates_confidence_based_on_content_quality(self):
        """Should calculate confidence based on content characteristics."""
        from src.extractors.newspaper3k import Newspaper3kExtractor
        
        extractor = Newspaper3kExtractor()
        
        # High-quality news article should get high confidence
        high_quality_confidence = extractor._calculate_confidence(
            word_count=500,
            content="# Breaking News\n\nThis is a comprehensive article...",
            has_title=True,
            has_authors=True,
            has_date=True
        )
        assert high_quality_confidence > 0.85
        
        # Low-quality content should get lower confidence
        low_quality_confidence = extractor._calculate_confidence(
            word_count=20,
            content="Short text",
            has_title=False,
            has_authors=False,
            has_date=False
        )
        assert low_quality_confidence < 0.6