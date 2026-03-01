"""Newspaper3k-based content extractor for news articles."""

from datetime import datetime
from typing import Optional

import newspaper
from newspaper import Article

from src.config import Settings
from src.extractors.base import BaseExtractor
from src.models import (
    ExtractionMethod,
    ExtractionResult,
    ExtractionStatus,
    ContentMetadata,
)
from src.logging import get_logger
from src.utils.retry import retry_with_backoff, RetryStrategy
from src.utils.quality_thresholds import StandardizedQualityCalculator, ExtractorProfile

logger = get_logger(__name__)


class Newspaper3kExtractor(BaseExtractor):
    """Extractor using newspaper3k library for news articles."""
    
    def __init__(self):
        """Initialize with optimized configuration for news extraction."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
        self.config = newspaper.Config()
        self.config.browser_user_agent = 'Mozilla/5.0 (compatible; WebExtractor/1.0)'
        self.config.request_timeout = 30
        self.config.number_threads = 1
        self.config.memoize_articles = False  # Disable caching for testing
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.NEWSPAPER3K
    
    @retry_with_backoff(RetryStrategy(max_retries=2, base_delay=1.0))
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from URL using newspaper3k.
        
        Args:
            url: URL to extract content from
            settings: Application settings
            
        Returns:
            ExtractionResult with extracted content
            
        Raises:
            Exception: If extraction fails
        """
        start_time = datetime.now()
        
        logger.info("Starting newspaper3k extraction", url=url)
        
        try:
            # Create and process article
            article = Article(url, config=self.config)
            article.download()
            article.parse()
            
            # Extract basic content
            title = article.title or ""
            text = article.text or ""
            
            if not text.strip():
                raise Exception("No readable content extracted")
            
            # Format as markdown
            content = self._format_as_markdown(
                title=title,
                text=text,
                authors=getattr(article, 'authors', []),
                publish_date=getattr(article, 'publish_date', None),
                summary=getattr(article, 'summary', "")
            )
            
            # Calculate metrics
            word_count = self._count_words(content)
            character_count = len(content)
            confidence = self._calculate_confidence(
                word_count=word_count,
                content=content,
                has_title=bool(title),
                has_authors=bool(getattr(article, 'authors', [])),
                has_date=bool(getattr(article, 'publish_date', None))
            )
            
            end_time = datetime.now()
            response_time_ms = int((end_time - start_time).total_seconds() * 1000)
            
            # Create metadata
            metadata = ContentMetadata(
                url=url,
                scraped_at=end_time,
                extraction_method=self.extraction_method,
                methods_tried=[self.extraction_method],
                word_count=word_count,
                character_count=character_count,
                extraction_confidence=confidence,
            )
            
            logger.info("Newspaper3k extraction successful",
                       url=url,
                       word_count=word_count,
                       character_count=character_count,
                       confidence=confidence,
                       response_time_ms=response_time_ms)
            
            return ExtractionResult(
                metadata=metadata,
                content=content,
                status=ExtractionStatus.SUCCESS,
                response_time_ms=response_time_ms,
            )
            
        except Exception as e:
            logger.error("Newspaper3k extraction failed",
                        url=url,
                        error=str(e))
            raise
    
    def _format_as_markdown(
        self,
        title: str,
        text: str,
        authors: list = None,
        publish_date: datetime = None,
        summary: str = ""
    ) -> str:
        """Format extracted content as markdown.
        
        Args:
            title: Article title
            text: Main article text
            authors: List of authors
            publish_date: Publication date
            summary: Article summary
            
        Returns:
            Markdown-formatted content
        """
        content_parts = []
        
        # Add title
        if title and title.strip():
            content_parts.append(f"# {title.strip()}")
            content_parts.append("")
        
        # Add metadata if available
        if authors or publish_date:
            metadata_parts = []
            if authors:
                metadata_parts.append(f"**Authors:** {', '.join(authors)}")
            if publish_date:
                metadata_parts.append(f"**Published:** {publish_date.strftime('%Y-%m-%d')}")
            
            if metadata_parts:
                content_parts.extend(metadata_parts)
                content_parts.append("")
        
        # Add summary if available
        if summary and summary.strip():
            content_parts.append(f"**Summary:** {summary.strip()}")
            content_parts.append("")
        
        # Add main content
        if text and text.strip():
            # Split into paragraphs and format
            paragraphs = text.split('\n\n')
            for paragraph in paragraphs:
                paragraph = paragraph.strip()
                if paragraph:
                    content_parts.append(paragraph)
                    content_parts.append("")
        
        return '\n'.join(content_parts).strip()
    
    def _count_words(self, text: str) -> int:
        """Count words in text."""
        if not text:
            return 0
        return len(text.split())
    
    def _calculate_confidence(
        self,
        word_count: int,
        content: str,
        has_title: bool = False,
        has_authors: bool = False,
        has_date: bool = False
    ) -> float:
        """Calculate confidence using standardized system + news-specific bonuses.
        
        Args:
            word_count: Number of words extracted
            content: Raw extracted content
            has_title: Whether article has a title
            has_authors: Whether article has author information
            has_date: Whether article has publication date
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        if word_count == 0 or not content.strip():
            return 0.1
        
        # Use high-precision profile for news articles
        base_confidence = self.quality_calc.calculate_base_confidence(
            word_count, ExtractorProfile.HIGH_PRECISION
        )
        
        # News article specific bonuses (preserve existing logic)
        metadata_bonus = 0.0
        if has_title:
            metadata_bonus += 0.05
        if has_authors:
            metadata_bonus += 0.05
        if has_date:
            metadata_bonus += 0.05
        
        # Boost for structured content
        structure_bonus = 0.0
        if "#" in content:  # Markdown headings
            structure_bonus += 0.03
        if "**" in content:  # Bold text (metadata)
            structure_bonus += 0.02
        
        confidence = min(1.0, max(0.1, base_confidence + metadata_bonus + structure_bonus))
        return round(confidence, 2)