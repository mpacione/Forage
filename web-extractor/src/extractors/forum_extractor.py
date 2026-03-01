"""Forum and community discussion extractor."""

import httpx
from datetime import datetime
from bs4 import BeautifulSoup

from src.extractors.base import BaseExtractor
from src.models import ExtractionResult, ExtractionStatus, ExtractionMethod, ContentMetadata
from src.config import Settings
from src.logging import get_logger
from src.utils.quality_thresholds import StandardizedQualityCalculator, ExtractorProfile

logger = get_logger(__name__)


class ForumExtractor(BaseExtractor):
    """Specialized extractor for forum discussions and community content."""
    
    def __init__(self):
        """Initialize forum extractor with centralized quality calculator."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.FORUM_EXTRACTOR
    
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from forum discussions."""
        start_time = datetime.now()
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=30.0)
                html_content = response.text
            
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Extract forum content with fallback strategies
            content_parts = []
            
            # Get page title
            title_elem = soup.find('title')
            if title_elem:
                title = title_elem.get_text(strip=True)
                content_parts.append(f"Topic: {title}")
            
            # Try multiple selector strategies for forum content
            content_found = False
            
            # Strategy 1: Common forum selectors
            forum_selectors = [
                '.post-content', '.original-post', '.topic-content',
                '.post', '.reply', '.comment', '.message',
                '.discussion-content', '.thread-content'
            ]
            
            for selector in forum_selectors:
                elements = soup.find_all(selector)
                if elements:
                    for elem in elements[:8]:  # Limit posts
                        text = elem.get_text(strip=True)
                        if text and len(text) > 20:
                            content_parts.append(f"Post: {text[:400]}")
                            content_found = True
                    if content_found:
                        break
            
            # Strategy 2: If no structured content, extract meaningful text
            if not content_found:
                all_text = soup.get_text(separator=' ', strip=True)
                if len(all_text) < 100:
                    # Likely JavaScript-dependent forum
                    content_parts.append("JavaScript-dependent forum detected")
                    content_parts.append("Note: This forum requires JavaScript for full content")
                    if all_text:
                        content_parts.append(f"Available content: {all_text}")
                else:
                    # Extract paragraphs and meaningful content
                    paragraphs = soup.find_all('p')
                    for p in paragraphs[:10]:
                        p_text = p.get_text(strip=True)
                        if p_text and len(p_text) > 25:
                            content_parts.append(f"Content: {p_text}")
                            content_found = True
                    
                    # If still no content, use general text extraction
                    if not content_found and len(all_text) > 100:
                        sentences = [s.strip() for s in all_text.split('.') if len(s.strip()) > 15]
                        meaningful_content = '. '.join(sentences[:15])
                        if meaningful_content:
                            content_parts.append(f"Forum content: {meaningful_content}")
            
            content = "\n\n".join(content_parts)
            word_count = len(content.split())
            base_confidence = self.quality_calc.calculate_base_confidence(
                word_count, ExtractorProfile.SPECIALIZED
            )
            # Forum discussions bonus for substantial content
            forum_bonus = 0.1 if word_count > 200 else 0.0
            confidence = min(0.95, base_confidence + forum_bonus) if word_count > 0 else 0.0
            
            response_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            
            metadata = ContentMetadata(
                url=url,
                scraped_at=start_time,
                extraction_method=self.extraction_method,
                methods_tried=[self.extraction_method],
                word_count=word_count,
                character_count=len(content),
                extraction_confidence=confidence
            )
            
            return ExtractionResult(
                metadata=metadata,
                content=content,
                status=ExtractionStatus.SUCCESS if word_count > 0 else ExtractionStatus.FAILED,
                errors=[],
                warnings=[],
                response_time_ms=response_time_ms
            )
            
        except Exception as e:
            response_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            error_msg = f"Forum extraction failed: {str(e)}"
            
            metadata = ContentMetadata(
                url=url,
                scraped_at=start_time,
                extraction_method=self.extraction_method,
                methods_tried=[self.extraction_method],
                word_count=0,
                character_count=0,
                extraction_confidence=0.0
            )
            
            return ExtractionResult(
                metadata=metadata,
                content="",
                status=ExtractionStatus.FAILED,
                errors=[error_msg],
                warnings=[],
                response_time_ms=response_time_ms
            )