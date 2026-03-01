"""Bright Data API extractor implementation."""

import math
from datetime import datetime
from typing import Dict, Any

import httpx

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


class BrightDataExtractor(BaseExtractor):
    """Extractor using Bright Data's scrape_as_markdown endpoint."""
    
    def __init__(self):
        """Initialize BrightData extractor with centralized quality calculator."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.BRIGHTDATA_MARKDOWN
    
    @retry_with_backoff(RetryStrategy(max_retries=3, base_delay=2.0))
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from URL using Bright Data API.
        
        Args:
            url: URL to extract content from
            settings: Application settings
            
        Returns:
            ExtractionResult with extracted content
            
        Raises:
            ValueError: If API key is missing
            Exception: If extraction fails
        """
        if not settings.brightdata_api_key:
            raise ValueError("Bright Data API key is required")
        
        start_time = datetime.now()
        
        logger.info("Starting Bright Data extraction", url=url)
        
        # Prepare request
        headers = {
            "Authorization": f"Bearer {settings.brightdata_api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "zone": "web_unlocker1",
            "url": url,
            "format": "raw",
        }
        
        try:
            async with httpx.AsyncClient(timeout=settings.brightdata_timeout) as client:
                response = await client.post(
                    f"{settings.brightdata_api_url}/request",
                    headers=headers,
                    json=payload,
                )
                
                # Handle HTTP errors
                if response.status_code == 401:
                    raise Exception("Authentication failed: Invalid API key")
                elif response.status_code == 403:
                    raise Exception("Authentication failed: Access forbidden")
                
                # Let other HTTP errors bubble up for retry logic
                response.raise_for_status()
                
                # Get raw HTML content
                html_content = response.text
                
                if not html_content or html_content.strip() == "":
                    raise Exception("No content returned from Bright Data")
                
                # Convert HTML to markdown using BeautifulSoup
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(html_content, 'html.parser')
                
                # Extract title
                title_tag = soup.find('title')
                title = title_tag.get_text().strip() if title_tag else None
                
                # Convert to markdown-like format
                content = self._html_to_markdown(soup, title)
                
                if not content.strip():
                    raise Exception("No readable content extracted from HTML")
                
                # No metadata from API, we'll calculate our own
                metadata_dict = {}
                
                # Calculate metrics
                word_count = metadata_dict.get("word_count", self._count_words(content))
                character_count = metadata_dict.get("character_count", len(content))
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
                
                logger.info("Bright Data extraction successful",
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
            logger.error("Bright Data HTTP error",
                        url=url,
                        status_code=e.response.status_code,
                        error=str(e))
            raise  # Let retry logic handle this
            
        except httpx.TimeoutException as e:
            logger.error("Bright Data timeout",
                        url=url,
                        timeout=settings.brightdata_timeout,
                        error=str(e))
            raise  # Let retry logic handle this
            
        except Exception as e:
            logger.error("Bright Data extraction failed",
                        url=url,
                        error=str(e))
            raise
    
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
    
    def _html_to_markdown(self, soup, title: str = None) -> str:
        """Convert HTML to markdown-like format.
        
        Args:
            soup: BeautifulSoup parsed HTML
            title: Page title
            
        Returns:
            Markdown-formatted text
        """
        content_parts = []
        
        # Add title if available
        if title and title.strip():
            content_parts.append(f"# {title.strip()}")
            content_parts.append("")
        
        # Remove unwanted elements
        for element in soup.find_all(['script', 'style', 'nav', 'header', 'footer', 'aside']):
            element.decompose()
        
        # Process main content elements
        for element in soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'ul', 'ol', 'blockquote', 'pre', 'div']):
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
            elif element.name == 'div' and len(text) > 50:  # Only substantial div content
                content_parts.append(text)
                content_parts.append("")
        
        # If no structured content found, extract all text
        # But don't override if we have a title
        has_title = title and title.strip()
        if len(content_parts) <= 2 and not has_title:  # Only empty content
            text = soup.get_text()
            # Clean up whitespace
            lines = [line.strip() for line in text.split('\n')]
            lines = [line for line in lines if line and len(line) > 10]  # Filter out short lines
            content_parts = lines
        
        return '\n'.join(content_parts).strip()

    def _calculate_confidence(self, word_count: int, content: str) -> float:
        """Calculate extraction confidence using standardized system + BrightData bonuses.
        
        Args:
            word_count: Number of words extracted
            content: Raw extracted content
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        if word_count == 0 or not content.strip():
            return 0.1  # Very low confidence for empty content
        
        # Use standardized high-precision profile for BrightData
        base_confidence = self.quality_calc.calculate_base_confidence(
            word_count, ExtractorProfile.HIGH_PRECISION
        )
        
        # BrightData-specific structure bonuses (preserve existing logic)
        structure_bonus = 0.0
        if "#" in content:  # Markdown headings
            structure_bonus += 0.05
        if any(marker in content for marker in ["- ", "* ", "1. "]):  # Lists
            structure_bonus += 0.03
        if len(content.split("\n\n")) > 1:  # Multiple paragraphs
            structure_bonus += 0.02
        
        confidence = min(1.0, base_confidence + structure_bonus)
        return round(confidence, 2)