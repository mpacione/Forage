"""GitHub repository content extractor."""

import httpx
from datetime import datetime
from bs4 import BeautifulSoup

from src.extractors.base import BaseExtractor
from src.models import ExtractionResult, ExtractionStatus, ExtractionMethod, ContentMetadata
from src.config import Settings
from src.logging import get_logger
from src.utils.quality_thresholds import StandardizedQualityCalculator, ExtractorProfile

logger = get_logger(__name__)


class GitHubExtractor(BaseExtractor):
    """Specialized extractor for GitHub repositories and technical content."""
    
    def __init__(self):
        """Initialize GitHub extractor with centralized quality calculator."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.GITHUB_EXTRACTOR
    
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from GitHub repositories."""
        start_time = datetime.now()
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=30.0)
                html_content = response.text
            
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Extract README and repository content
            content_parts = []
            
            # Repository title and description
            repo_title = soup.find('h1') or soup.find('[data-testid="repository-name-header"]')
            if repo_title:
                content_parts.append(f"Repository: {repo_title.get_text(strip=True)}")
            
            # Repository description
            description = soup.find('.repository-content p.description') or soup.find('[data-testid="repository-description"]')
            if description:
                content_parts.append(f"Description: {description.get_text(strip=True)}")
            
            # README content
            readme_selectors = ['.readme', '[data-testid="readme"]', '.markdown-body']
            for selector in readme_selectors:
                readme = soup.select_one(selector)
                if readme:
                    readme_text = readme.get_text(strip=True)
                    if readme_text and len(readme_text) > 50:
                        content_parts.append(f"README: {readme_text}")
                    break
            
            content = "\n\n".join(content_parts)
            word_count = len(content.split())
            base_confidence = self.quality_calc.calculate_base_confidence(
                word_count, ExtractorProfile.SPECIALIZED
            )
            # GitHub documentation bonus for good content
            github_bonus = 0.15 if word_count > 300 else 0.05
            confidence = min(0.95, base_confidence + github_bonus) if word_count > 0 else 0.0
            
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
            error_msg = f"GitHub extraction failed: {str(e)}"
            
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