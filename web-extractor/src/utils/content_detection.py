"""Content type detection and extractor routing system."""

import re
from typing import List, Dict, Set
from urllib.parse import urlparse

from src.models import ContentType, ExtractionMethod
from src.extractors.base import BaseExtractor
from src.extractors.brightdata import BrightDataExtractor
from src.extractors.readability import ReadabilityExtractor
from src.extractors.trafilatura import TrafilaturaExtractor
from src.extractors.newspaper3k import Newspaper3kExtractor
from src.extractors.goose3 import Goose3Extractor
from src.extractors.youtube_transcript import YouTubeTranscriptExtractor
from src.extractors.pdf_extractor import PDFExtractor
from src.extractors.social_media import SocialMediaExtractor
from src.extractors.ecommerce_extractor import EcommerceExtractor
from src.extractors.review_site_extractor import ReviewSiteExtractor
from src.extractors.github_extractor import GitHubExtractor
from src.extractors.forum_extractor import ForumExtractor
from src.extractors.scientific_paper_extractor import ScientificPaperExtractor
from src.utils.url_pattern_detection import URLPatternDetector
from src.utils.performance_optimization import PerformanceOptimizer
from src.utils.intelligent_content_detection import IntelligentContentDetector
from src.config import Settings
from src.logging import get_logger

# Optional imports
try:
    from src.extractors.playwright import PlaywrightExtractor
    _PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PlaywrightExtractor = None
    _PLAYWRIGHT_AVAILABLE = False

logger = get_logger(__name__)




class ExtractorRouter:
    """Route content types to optimal extractors."""
    
    def __init__(self):
        """Initialize with extractor routing configuration."""
        self.routes = {
            ContentType.YOUTUBE_VIDEO: [
                YouTubeTranscriptExtractor,
                # Fallback to general extractors for video page content
                Newspaper3kExtractor, 
                TrafilaturaExtractor,
            ],
            ContentType.PDF_DOCUMENT: [
                PDFExtractor,
                # Fallback to web extractors in case PDF is actually a webpage
                TrafilaturaExtractor,
            ],
            ContentType.SOCIAL_MEDIA: [
                SocialMediaExtractor,
                # Enhanced fallback strategy: Reddit often works better with news extractors
                Newspaper3kExtractor,
                TrafilaturaExtractor,
                ReadabilityExtractor,
            ],
            ContentType.NEWS_ARTICLE: [
                Newspaper3kExtractor,
                Goose3Extractor,
                ReadabilityExtractor,
                TrafilaturaExtractor,
            ],
            ContentType.BLOG_POST: [
                ReadabilityExtractor,
                Newspaper3kExtractor,
                Goose3Extractor,
                TrafilaturaExtractor,
            ],
            ContentType.TECHNICAL_DOCS: [
                Goose3Extractor,  # Good for structured content
                TrafilaturaExtractor,
                ReadabilityExtractor,
            ],
            ContentType.ECOMMERCE: [
                EcommerceExtractor,
                # Fallback to general extractors
                TrafilaturaExtractor,
                ReadabilityExtractor,
                Newspaper3kExtractor,
            ],
            ContentType.REVIEW_SITE: [
                ReviewSiteExtractor,
                # Fallback to news/article extractors
                Newspaper3kExtractor,
                Goose3Extractor,
                TrafilaturaExtractor,
            ],
            ContentType.GITHUB_REPOSITORY: [
                GitHubExtractor,
                # Fallback to technical content extractors
                Goose3Extractor,
                TrafilaturaExtractor,
                ReadabilityExtractor,
            ],
            ContentType.FORUM_DISCUSSION: [
                ForumExtractor,
                # Fallback to social/discussion extractors
                SocialMediaExtractor,
                TrafilaturaExtractor,
                ReadabilityExtractor,
            ],
            ContentType.SCIENTIFIC_PAPER: [
                ScientificPaperExtractor,
                # Fallback to academic content extractors
                Goose3Extractor,
                ReadabilityExtractor,
                TrafilaturaExtractor,
            ],
            ContentType.JAVASCRIPT_APP: [
                # Playwright for modern JavaScript sites
                PlaywrightExtractor if _PLAYWRIGHT_AVAILABLE else None,
                TrafilaturaExtractor,
                ReadabilityExtractor,
            ],
            ContentType.HEALTH_MEDICAL: [
                # Medical content often well-structured for news extractors
                Newspaper3kExtractor,
                Goose3Extractor,
                ReadabilityExtractor,
                TrafilaturaExtractor,
            ],
            ContentType.ACADEMIC_PAPER: [
                # Academic papers need sophisticated text extraction
                ReadabilityExtractor,
                TrafilaturaExtractor,
                Goose3Extractor,
                Newspaper3kExtractor,
            ],
            ContentType.GENERAL_WEB: [
                TrafilaturaExtractor,
                ReadabilityExtractor,
                Newspaper3kExtractor,
                Goose3Extractor,
            ],
        }
    
    def get_extractors_for_type(self, content_type: ContentType) -> List[BaseExtractor]:
        """Get list of extractors for content type.
        
        Args:
            content_type: Type of content to extract
            
        Returns:
            List of extractor instances, ordered by effectiveness
        """
        extractor_classes = self.routes.get(content_type, self.routes[ContentType.GENERAL_WEB])
        # Filter out None values (unavailable extractors)
        available_classes = [cls for cls in extractor_classes if cls is not None]
        return [extractor_class() for extractor_class in available_classes]
    
    async def extract_with_fallback_parallel(
        self, 
        content_type: ContentType, 
        url: str, 
        settings: 'Settings'
    ) -> 'ExtractionResult':
        """Execute extractors in parallel, return first success.
        
        Args:
            content_type: Type of content being extracted
            url: URL to extract from
            settings: Application settings
            
        Returns:
            First successful ExtractionResult
        """
        from src.models import ExtractionResult, ExtractionStatus
        from datetime import datetime
        import asyncio
        
        extractors = self.get_extractors_for_type(content_type)
        
        # Create tasks for first 3 extractors (limit concurrency)
        tasks = []
        for extractor in extractors[:3]:  # Limit parallel extractors to prevent overload
            task = asyncio.create_task(
                asyncio.wait_for(
                    extractor.extract(url, settings),
                    timeout=settings.extractor_individual_timeout
                )
            )
            tasks.append((task, extractor.__class__.__name__))
        
        # Wait for first success
        if not tasks:
            # Fallback: create error result
            from src.models import ContentMetadata, ExtractionMethod
            metadata = ContentMetadata(
                url=url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.TRAFILATURA,
                methods_tried=[],
                word_count=0,
                character_count=0,
                extraction_confidence=0.0
            )
            return ExtractionResult(
                metadata=metadata,
                content="",
                status=ExtractionStatus.FAILED,
                errors=["No extractors available"],
                response_time_ms=0
            )
        
        done, pending = await asyncio.wait(
            [task for task, _ in tasks],
            return_when=asyncio.FIRST_COMPLETED
        )
        
        # Cancel remaining tasks
        for task in pending:
            task.cancel()
        
        # Check for successful result
        for completed_task in done:
            try:
                result = await completed_task
                if result and result.status == ExtractionStatus.SUCCESS and result.content.strip():
                    return result
            except (asyncio.TimeoutError, Exception):
                continue
        
        # All parallel attempts failed, try remaining extractors sequentially
        return await self._fallback_sequential(extractors[3:], url, settings)
    
    async def _fallback_sequential(
        self, 
        extractors: List['BaseExtractor'], 
        url: str, 
        settings: 'Settings'
    ) -> 'ExtractionResult':
        """Try remaining extractors sequentially as fallback.
        
        Args:
            extractors: Remaining extractors to try
            url: URL to extract from  
            settings: Application settings
            
        Returns:
            ExtractionResult from first successful extractor or failure result
        """
        from src.models import ExtractionResult, ExtractionStatus, ContentMetadata, ExtractionMethod
        from datetime import datetime
        import asyncio
        
        for extractor in extractors:
            try:
                result = await asyncio.wait_for(
                    extractor.extract(url, settings),
                    timeout=settings.extractor_individual_timeout
                )
                if result and result.status == ExtractionStatus.SUCCESS and result.content.strip():
                    return result
            except (asyncio.TimeoutError, Exception):
                continue
        
        # All extractors failed
        metadata = ContentMetadata(
            url=url,
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[extractor.__class__.__name__ for extractor in extractors],
            word_count=0,
            character_count=0,
            extraction_confidence=0.0
        )
        
        return ExtractionResult(
            metadata=metadata,
            content="",
            status=ExtractionStatus.FAILED,
            errors=["All extractors failed"],
            response_time_ms=0
        )


class SmartExtractionChain:
    """Smart extraction chain with intelligent pre-extraction detection, content-type routing, quality validation, and performance optimization."""
    
    def __init__(self):
        """Initialize smart extraction chain."""
        self.detector = URLPatternDetector()  # Fallback URL-based detector
        self.intelligent_detector = IntelligentContentDetector()  # Primary intelligent detector
        self.router = ExtractorRouter()
        self.performance_optimizer = PerformanceOptimizer
        self.logger = get_logger(__name__)
    
    def detect_content_type(self, url: str) -> ContentType:
        """Detect content type for URL (fallback method)."""
        return self.detector.detect_content_type(url)
    
    async def intelligent_detect_content_type(self, url: str, settings: Settings) -> tuple[ContentType, ExtractionMethod, float]:
        """Intelligently detect content type using pre-extraction analysis.
        
        Args:
            url: URL to analyze
            settings: Application settings
            
        Returns:
            Tuple of (content_type, recommended_extractor, confidence)
        """
        try:
            analysis = await self.intelligent_detector.analyze_url_before_extraction(url, settings)
            
            self.logger.info("Intelligent content analysis completed", 
                           url=url,
                           detected_type=analysis.detected_content_type.value,
                           confidence=analysis.confidence,
                           requires_js=analysis.requires_javascript,
                           signals=analysis.detection_signals[:3])  # Log first 3 signals
            
            return (analysis.detected_content_type, 
                   analysis.recommended_extractor, 
                   analysis.confidence)
                   
        except Exception as e:
            self.logger.warning("Intelligent detection failed, falling back to URL patterns", 
                              url=url, error=str(e))
            # Fallback to URL-based detection
            content_type = self.detect_content_type(url)
            return (content_type, ExtractionMethod.TRAFILATURA, 0.50)
    
    def get_extractors_for_url(self, url: str, settings: Settings) -> List[BaseExtractor]:
        """Get optimal extractors for URL based on content type and settings.
        
        Args:
            url: URL to extract from
            settings: Application settings
            
        Returns:
            List of extractors in optimal order
        """
        # Detect content type
        content_type = self.detect_content_type(url)
        
        self.logger.info("Content type detected", 
                        url=url, 
                        content_type=content_type.value)
        
        # Get content-specific extractors
        extractors = self.router.get_extractors_for_type(content_type)
        
        # Add Bright Data at the END if API key is available (Free-First approach)
        if settings.brightdata_api_key:
            # Insert Bright Data at the end as premium fallback
            extractors.append(BrightDataExtractor())
        
        self.logger.info("Extractors selected", 
                        url=url,
                        content_type=content_type.value,
                        extractor_count=len(extractors),
                        methods=[e.extraction_method.value for e in extractors])
        
        return extractors