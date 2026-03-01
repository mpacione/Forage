"""Readability-based content extractor."""

from datetime import datetime
from typing import Dict, Any

import httpx
from bs4 import BeautifulSoup
from readability import Document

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


class ReadabilityExtractor(BaseExtractor):
    """Extractor using Mozilla's Readability algorithm."""
    
    def __init__(self):
        """Initialize readability extractor with centralized quality calculator."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.READABILITY
    
    @retry_with_backoff(RetryStrategy(max_retries=2, base_delay=1.0))
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from URL using Readability algorithm.
        
        Args:
            url: URL to extract content from
            settings: Application settings
            
        Returns:
            ExtractionResult with extracted content
            
        Raises:
            Exception: If extraction fails
        """
        start_time = datetime.now()
        
        logger.info("Starting Readability extraction", url=url)
        
        try:
            # Fetch raw HTML
            async with httpx.AsyncClient(
                timeout=settings.brightdata_timeout,
                follow_redirects=True,
                headers={
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
                }
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
                
                html_content = response.text
            
            # Apply Readability algorithm
            doc = Document(html_content)
            
            # Extract title and content
            title = doc.title()
            article_html = doc.summary()
            
            if not article_html.strip():
                raise Exception("No readable content found")
            
            # Convert HTML to markdown-like text
            soup = BeautifulSoup(article_html, 'html.parser')
            content = self._html_to_markdown(soup, title)
            
            # Calculate metrics
            word_count = self._count_words(content)
            character_count = len(content)
            confidence = self._calculate_confidence(word_count, content)
            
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
            
            logger.info("Readability extraction successful",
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
            
        except httpx.HTTPStatusError as e:
            logger.error("Readability HTTP error",
                        url=url,
                        status_code=e.response.status_code,
                        error=str(e))
            raise
            
        except Exception as e:
            logger.error("Readability extraction failed",
                        url=url,
                        error=str(e))
            raise
    
    def _html_to_markdown(self, soup: BeautifulSoup, title: str = None) -> str:
        """Convert HTML to markdown-like format.
        
        Args:
            soup: BeautifulSoup parsed HTML
            title: Article title
            
        Returns:
            Markdown-formatted text
        """
        content_parts = []
        
        # Add title if available
        if title and title.strip():
            content_parts.append(f"# {title.strip()}")
            content_parts.append("")
        
        # Process elements
        for element in soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'ul', 'ol', 'blockquote', 'pre']):
            text = element.get_text().strip()
            if not text:
                continue
                
            if element.name.startswith('h'):
                # Headers
                level = int(element.name[1])
                content_parts.append(f"{'#' * level} {text}")
                content_parts.append("")
            elif element.name == 'p':
                # Paragraphs
                content_parts.append(text)
                content_parts.append("")
            elif element.name in ['ul', 'ol']:
                # Lists
                for i, li in enumerate(element.find_all('li')):
                    li_text = li.get_text().strip()
                    if li_text:
                        if element.name == 'ul':
                            content_parts.append(f"- {li_text}")
                        else:
                            content_parts.append(f"{i+1}. {li_text}")
                content_parts.append("")
            elif element.name == 'blockquote':
                # Block quotes
                content_parts.append(f"> {text}")
                content_parts.append("")
            elif element.name == 'pre':
                # Code blocks
                content_parts.append("```")
                content_parts.append(text)
                content_parts.append("```")
                content_parts.append("")
        
        # If no structured content found, extract all text
        if len(content_parts) <= 2:  # Only title or empty
            text = soup.get_text()
            # Clean up whitespace
            lines = [line.strip() for line in text.split('\n')]
            lines = [line for line in lines if line]
            content_parts = lines
        
        return '\n'.join(content_parts).strip()
    
    def _count_words(self, text: str) -> int:
        """Count words in text.
        
        Args:
            text: Text to count words in
            
        Returns:
            Number of words
        """
        if not text:
            return 0
        return len(text.split())
    
    def _calculate_confidence(self, word_count: int, content: str) -> float:
        """Calculate extraction confidence.
        
        Args:
            word_count: Number of words extracted
            content: Raw extracted content
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        if word_count == 0 or not content.strip():
            return 0.1
        
        # Use balanced profile for Readability
        base_confidence = self.quality_calc.calculate_base_confidence(
            word_count, ExtractorProfile.BALANCED
        )
        
        # Boost for structured content
        structure_bonus = 0.0
        if "#" in content:
            structure_bonus += 0.03
        if any(marker in content for marker in ["- ", "1. "]):
            structure_bonus += 0.02
        
        confidence = min(1.0, max(0.1, base_confidence + structure_bonus))
        return round(confidence, 2)