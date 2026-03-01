"""Scientific paper content extractor for arXiv, research papers."""

import httpx
from datetime import datetime
from bs4 import BeautifulSoup

from src.extractors.base import BaseExtractor
from src.models import ExtractionResult, ExtractionStatus, ExtractionMethod, ContentMetadata
from src.config import Settings
from src.logging import get_logger
from src.utils.quality_thresholds import StandardizedQualityCalculator, ExtractorProfile

logger = get_logger(__name__)


class ScientificPaperExtractor(BaseExtractor):
    """Specialized extractor for scientific papers and research content."""
    
    def __init__(self):
        """Initialize scientific paper extractor with centralized quality calculator."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.SCIENTIFIC_PAPER_EXTRACTOR
    
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from scientific papers."""
        start_time = datetime.now()
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=30.0)
                html_content = response.text
            
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Extract scientific paper content
            content_parts = []
            
            # Paper title
            title_selectors = ['h1.title', '.paper-title', 'h1', '.article-title']
            for selector in title_selectors:
                title_elem = soup.select_one(selector)
                if title_elem:
                    title = title_elem.get_text(strip=True)
                    if title and len(title) > 10:
                        content_parts.append(f"Title: {title}")
                        break
            
            # Authors
            authors = soup.find_all(['.author', '.authors', '.paper-authors'])
            if authors:
                author_text = ", ".join([a.get_text(strip=True) for a in authors[:5]])
                content_parts.append(f"Authors: {author_text}")
            
            # Abstract
            abstract_selectors = ['.abstract', '#abstract', '.paper-abstract', '.summary']
            for selector in abstract_selectors:
                abstract_elem = soup.select_one(selector)
                if abstract_elem:
                    abstract = abstract_elem.get_text(strip=True)
                    if abstract and len(abstract) > 50:
                        content_parts.append(f"Abstract: {abstract}")
                        break
            
            # Introduction/Content sections
            sections = soup.find_all(['section', 'div'], class_=['introduction', 'content', 'paper-content'])
            for section in sections[:3]:
                section_text = section.get_text(strip=True)
                if section_text and len(section_text) > 100:
                    content_parts.append(f"Content: {section_text}")
            
            content = "\n\n".join(content_parts)
            word_count = len(content.split())
            
            # Higher confidence for academic content
            base_confidence = self.quality_calc.calculate_base_confidence(
                word_count, ExtractorProfile.SPECIALIZED
            )
            # Academic content bonus for substantial papers
            academic_bonus = 0.20 if word_count > 500 else 0.10
            confidence = min(0.98, base_confidence + academic_bonus) if word_count > 0 else 0.0
            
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
            error_msg = f"Scientific paper extraction failed: {str(e)}"
            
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