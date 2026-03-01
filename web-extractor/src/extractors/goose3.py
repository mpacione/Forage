"""Goose3-based content extractor for high-precision extraction."""

from datetime import datetime
from typing import Optional

from goose3 import Goose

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


class Goose3Extractor(BaseExtractor):
    """Extractor using goose3 library for high-precision content extraction."""
    
    def __init__(self):
        """Initialize with optimized configuration for precision extraction."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
        config = {
            'enable_image_fetching': False,
            'strict': False,
            'browser_user_agent': 'Mozilla/5.0 (compatible; WebExtractor/1.0)',
            'http_timeout': 30,
        }
        self.goose = Goose(config)
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.GOOSE3
    
    @retry_with_backoff(RetryStrategy(max_retries=2, base_delay=1.0))
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from URL using goose3.
        
        Args:
            url: URL to extract content from
            settings: Application settings
            
        Returns:
            ExtractionResult with extracted content
            
        Raises:
            Exception: If extraction fails
        """
        start_time = datetime.now()
        
        logger.info("Starting goose3 extraction", url=url)
        
        try:
            # Extract article using goose3
            article = self.goose.extract(url=url)
            
            # Get extracted content
            title = article.title or ""
            cleaned_text = article.cleaned_text or ""
            
            if not cleaned_text.strip():
                raise Exception("No readable content extracted")
            
            # Format as markdown
            content = self._format_as_markdown(
                title=title,
                text=cleaned_text,
                meta_description=getattr(article, 'meta_description', ''),
                authors=getattr(article, 'authors', []),
                publish_date=getattr(article, 'publish_date', None),
                tags=getattr(article, 'tags', [])
            )
            
            # Calculate metrics
            word_count = self._count_words(content)
            character_count = len(content)
            confidence = self._calculate_confidence(
                word_count=word_count,
                content=content,
                has_title=bool(title),
                content_length=len(cleaned_text)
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
            
            logger.info("Goose3 extraction successful",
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
            logger.error("Goose3 extraction failed",
                        url=url,
                        error=str(e))
            raise
        finally:
            # Clean up goose instance
            self.goose.close()
    
    def _format_as_markdown(
        self,
        title: str,
        text: str,
        meta_description: str = "",
        authors: list = None,
        publish_date: str = None,
        tags: list = None
    ) -> str:
        """Format extracted content as markdown.
        
        Args:
            title: Article title
            text: Main article text  
            meta_description: Article description
            authors: List of authors
            publish_date: Publication date string
            tags: Article tags
            
        Returns:
            Markdown-formatted content
        """
        content_parts = []
        
        # Add title
        if title and title.strip():
            content_parts.append(f"# {title.strip()}")
            content_parts.append("")
        
        # Add metadata if available
        metadata_parts = []
        if authors and isinstance(authors, (list, tuple)) and len(authors) > 0:
            metadata_parts.append(f"**Authors:** {', '.join(str(a) for a in authors)}")
        if publish_date and str(publish_date).strip():
            metadata_parts.append(f"**Published:** {publish_date}")
        if tags and isinstance(tags, (list, tuple)) and len(tags) > 0:
            metadata_parts.append(f"**Tags:** {', '.join(str(t) for t in tags)}")
        
        if metadata_parts:
            content_parts.extend(metadata_parts)
            content_parts.append("")
        
        # Add description if available
        if meta_description and meta_description.strip():
            content_parts.append(f"**Description:** {meta_description.strip()}")
            content_parts.append("")
        
        # Add main content
        if text and text.strip():
            # Clean and format text
            paragraphs = text.split('\n')
            current_paragraph = []
            
            for line in paragraphs:
                line = line.strip()
                if not line:
                    if current_paragraph:
                        content_parts.append(' '.join(current_paragraph))
                        content_parts.append("")
                        current_paragraph = []
                else:
                    current_paragraph.append(line)
            
            # Add final paragraph if exists
            if current_paragraph:
                content_parts.append(' '.join(current_paragraph))
        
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
        content_length: int = 0
    ) -> float:
        """Calculate confidence using standardized system + precision bonuses.
        
        Args:
            word_count: Number of words extracted
            content: Formatted content
            has_title: Whether article has a title
            content_length: Length of original cleaned text
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        if word_count == 0 or not content.strip():
            return 0.1
        
        # Use balanced profile for Goose3 (balanced precision/recall)
        base_confidence = self.quality_calc.calculate_base_confidence(
            word_count, ExtractorProfile.BALANCED
        )
        
        # Precision bonuses (preserve existing logic)
        precision_bonus = 0.0
        if has_title:
            precision_bonus += 0.05
        
        # Content quality indicators
        if content_length > 0:
            # Good compression ratio indicates clean extraction
            compression_ratio = len(content) / content_length
            if 0.5 <= compression_ratio <= 0.9:  # Good compression
                precision_bonus += 0.03
        
        # High precision bonus for substantial content with good structure
        if word_count > 150 and has_title and content_length > 500:
            precision_bonus += 0.02  # Push high-precision content over 0.85 threshold
        
        confidence = min(1.0, max(0.1, base_confidence + precision_bonus))
        return round(confidence, 2)