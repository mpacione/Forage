"""Trafilatura-based content extractor."""

from datetime import datetime
from typing import Dict, Any, Optional

import httpx
import trafilatura
from trafilatura.settings import use_config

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


class TrafilaturaExtractor(BaseExtractor):
    """Extractor using Trafilatura library."""
    
    def __init__(self):
        """Initialize with optimized configuration."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
        # Configure Trafilatura for better extraction
        self.config = use_config()
        self.config.set("DEFAULT", "EXTRACTION_TIMEOUT", "0")
        self.config.set("DEFAULT", "MIN_EXTRACTED_SIZE", "50")
        self.config.set("DEFAULT", "MIN_OUTPUT_SIZE", "25")
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.TRAFILATURA
    
    @retry_with_backoff(RetryStrategy(max_retries=2, base_delay=1.0))
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from URL using Trafilatura.
        
        Args:
            url: URL to extract content from
            settings: Application settings
            
        Returns:
            ExtractionResult with extracted content
            
        Raises:
            Exception: If extraction fails
        """
        start_time = datetime.now()
        
        logger.info("Starting Trafilatura extraction", url=url)
        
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
            
            # Extract with Trafilatura
            extracted = trafilatura.extract(
                html_content,
                config=self.config,
                include_comments=False,
                include_tables=True,
                include_formatting=True,
                deduplicate=True,
                favor_precision=True,
                favor_recall=False,
            )
            
            if not extracted or not extracted.strip():
                raise Exception("No content extracted by Trafilatura")
            
            # Try to extract metadata
            metadata_dict = trafilatura.extract_metadata(html_content)
            title = metadata_dict.title if metadata_dict else None
            
            # Format as markdown
            content = self._format_as_markdown(extracted, title)
            
            # Calculate metrics
            word_count = self._count_words(content)
            character_count = len(content)
            confidence = self._calculate_confidence(word_count, content, extracted)
            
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
            
            logger.info("Trafilatura extraction successful",
                       url=url,
                       word_count=word_count,
                       character_count=character_count,
                       confidence=confidence,
                       raw_length=len(extracted),
                       response_time_ms=response_time_ms)
            
            return ExtractionResult(
                metadata=metadata,
                content=content,
                status=ExtractionStatus.SUCCESS,
                response_time_ms=response_time_ms,
            )
            
        except httpx.HTTPStatusError as e:
            logger.error("Trafilatura HTTP error",
                        url=url,
                        status_code=e.response.status_code,
                        error=str(e))
            raise
            
        except Exception as e:
            logger.error("Trafilatura extraction failed",
                        url=url,
                        error=str(e))
            raise
    
    def _format_as_markdown(self, extracted_text: str, title: Optional[str] = None) -> str:
        """Format extracted text as markdown.
        
        Args:
            extracted_text: Raw extracted text
            title: Optional page title
            
        Returns:
            Markdown-formatted content
        """
        content_parts = []
        
        # Add title if available
        if title and title.strip():
            content_parts.append(f"# {title.strip()}")
            content_parts.append("")
        
        # Split into paragraphs and clean up
        paragraphs = extracted_text.split('\n\n')
        
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            
            # Clean up multiple spaces and line breaks
            lines = [line.strip() for line in paragraph.split('\n')]
            lines = [line for line in lines if line]
            clean_paragraph = ' '.join(lines)
            
            if clean_paragraph:
                content_parts.append(clean_paragraph)
                content_parts.append("")
        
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
    
    def _calculate_confidence(self, word_count: int, content: str, raw_extracted: str) -> float:
        """Calculate confidence using standardized system + content quality indicators.
        
        Args:
            word_count: Number of words extracted
            content: Formatted content
            raw_extracted: Raw extracted text from Trafilatura
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        if word_count == 0 or not content.strip():
            return 0.1
        
        # Use high-recall profile for Trafilatura (gets more content, may be noisier)
        base_confidence = self.quality_calc.calculate_base_confidence(
            word_count, ExtractorProfile.HIGH_RECALL
        )
        
        # Content quality bonuses (preserve existing logic)
        quality_bonus = 0.0
        
        # Check for sentence structure
        sentence_count = content.count('.') + content.count('!') + content.count('?')
        if sentence_count > 0:
            avg_words_per_sentence = word_count / sentence_count
            if 10 <= avg_words_per_sentence <= 30:  # Good sentence length
                quality_bonus += 0.05
        
        # Check for paragraph structure
        paragraph_count = len([p for p in content.split('\n\n') if p.strip()])
        if paragraph_count > 1:
            quality_bonus += 0.03
        
        # Check content extraction ratio (avoid overly compressed content)
        if len(raw_extracted) > 0:
            compression_ratio = len(content) / len(raw_extracted)
            if 0.3 <= compression_ratio <= 0.8:  # Good compression ratio
                quality_bonus += 0.02
        
        confidence = min(1.0, max(0.1, base_confidence + quality_bonus))
        return round(confidence, 2)