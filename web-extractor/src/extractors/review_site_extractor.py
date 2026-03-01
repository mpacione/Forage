"""Review site content extractor for RTINGS, Tom's Hardware, etc."""

import re
import httpx
from datetime import datetime
from typing import Optional, List
from bs4 import BeautifulSoup

from src.extractors.base import BaseExtractor
from src.models import (
    ExtractionResult,
    ExtractionStatus, 
    ExtractionMethod,
    ContentMetadata
)
from src.config import Settings
from src.logging import get_logger
from src.utils.quality_thresholds import StandardizedQualityCalculator, ExtractorProfile

logger = get_logger(__name__)


class ReviewSiteExtractor(BaseExtractor):
    """Specialized extractor for product review sites like RTINGS, Tom's Hardware."""
    
    def __init__(self):
        """Initialize review site extractor with centralized quality calculator."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.REVIEW_SITE_EXTRACTOR
    
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from product review sites.
        
        Args:
            url: URL to extract content from
            settings: Application settings
            
        Returns:
            ExtractionResult with extracted review content
        """
        start_time = datetime.now()
        methods_tried = [self.extraction_method]
        errors = []
        
        try:
            # Fetch HTML content with proper headers
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=30.0, headers=headers)
                html_content = response.text
            
            # Parse with BeautifulSoup
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Extract content based on review site type
            if self._is_rtings(url):
                content = self._extract_rtings_content(soup)
            elif self._is_tomshardware(url):
                content = self._extract_tomshardware_content(soup)
            elif self._is_anandtech(url):
                content = self._extract_anandtech_content(soup)
            else:
                content = self._extract_generic_review_content(soup)
            
            # Calculate metrics
            word_count = len(content.split())
            char_count = len(content)
            
            # Calculate confidence based on review content quality
            confidence = self._calculate_review_confidence(content, word_count, url)
            
            response_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            
            # Create metadata
            metadata = ContentMetadata(
                url=url,
                scraped_at=start_time,
                extraction_method=self.extraction_method,
                methods_tried=methods_tried,
                word_count=word_count,
                character_count=char_count,
                extraction_confidence=confidence
            )
            
            status = ExtractionStatus.SUCCESS if word_count > 0 else ExtractionStatus.FAILED
            
            return ExtractionResult(
                metadata=metadata,
                content=content,
                status=status,
                errors=errors,
                warnings=[],
                response_time_ms=response_time_ms
            )
            
        except Exception as e:
            response_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            error_msg = f"Review site extraction failed: {str(e)}"
            logger.error(error_msg)
            
            metadata = ContentMetadata(
                url=url,
                scraped_at=start_time,
                extraction_method=self.extraction_method,
                methods_tried=methods_tried,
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
    
    def _is_review_site(self, url: str) -> bool:
        """Check if URL is from a supported review site."""
        return (self._is_rtings(url) or self._is_tomshardware(url) or 
                self._is_anandtech(url) or self._is_techradar(url) or
                self._is_pcmag(url) or self._is_techspot(url))
    
    def _is_rtings(self, url: str) -> bool:
        """Check if URL is from RTINGS."""
        return 'rtings.com' in url.lower()
    
    def _is_tomshardware(self, url: str) -> bool:
        """Check if URL is from Tom's Hardware."""
        return 'tomshardware.com' in url.lower()
    
    def _is_anandtech(self, url: str) -> bool:
        """Check if URL is from AnandTech."""
        return 'anandtech.com' in url.lower()
    
    def _is_techradar(self, url: str) -> bool:
        """Check if URL is from TechRadar."""
        return 'techradar.com' in url.lower()
    
    def _is_pcmag(self, url: str) -> bool:
        """Check if URL is from PCMag."""
        return 'pcmag.com' in url.lower()
    
    def _is_techspot(self, url: str) -> bool:
        """Check if URL is from TechSpot.""" 
        return 'techspot.com' in url.lower()
    
    def _extract_rtings_content(self, soup: BeautifulSoup) -> str:
        """Extract content from RTINGS review pages."""
        content_parts = []
        
        # Get page title from title tag
        title_elem = soup.find('title')
        if title_elem:
            title = title_elem.get_text(strip=True)
            content_parts.append(f"Review: {title}")
        
        # For JavaScript-heavy sites like RTINGS, extract all available text
        # and structure it intelligently
        all_text = soup.get_text(separator=' ', strip=True)
        
        if len(all_text) < 200:
            # Site likely needs JavaScript rendering
            content_parts.append("JavaScript-dependent review site detected")
            content_parts.append("Note: This site requires JavaScript for full content")
            if all_text:
                content_parts.append(f"Available content: {all_text}")
        else:
            # Extract meaningful content from the available text
            # Split into reasonable chunks
            sentences = [s.strip() for s in all_text.split('.') if len(s.strip()) > 10]
            meaningful_content = '. '.join(sentences[:20])  # First 20 meaningful sentences
            if meaningful_content:
                content_parts.append(f"Review content: {meaningful_content}")
        
        # Try alternative selectors for any available content
        alternative_selectors = ['p', 'div', 'span', 'li']
        found_content = []
        for selector in alternative_selectors:
            elements = soup.find_all(selector)
            for elem in elements:
                text = elem.get_text(strip=True)
                if text and len(text) > 30 and text not in found_content:
                    found_content.append(text)
                if len(found_content) >= 5:  # Limit to avoid too much noise
                    break
            if found_content:
                break
        
        if found_content:
            content_parts.extend(found_content)
        
        return "\n\n".join(content_parts)
    
    def _extract_tomshardware_content(self, soup: BeautifulSoup) -> str:
        """Extract content from Tom's Hardware review pages."""
        content_parts = []
        
        # Article header
        title = self._extract_by_selectors(soup, ['h1', '.article-header h1', 'header h1'])
        if title:
            content_parts.append(f"Review: {title}")
        
        # Review meta (rating, author, date)
        meta_section = soup.find(['div', 'section'], class_=re.compile(r'review-meta|article-meta'))
        if meta_section:
            meta_text = meta_section.get_text(strip=True)
            if meta_text and len(meta_text) > 20:
                content_parts.append(f"Review Info: {meta_text}")
        
        # Bottom line/verdict
        verdict = self._extract_by_selectors(soup, ['.verdict', '.bottom-line', '.review-summary'])
        if verdict:
            content_parts.append(f"Verdict: {verdict}")
        
        # Review content sections
        content_sections = soup.find_all(['div', 'section'], class_=re.compile(r'review-content|article-content'))
        for section in content_sections:
            section_text = section.get_text(strip=True)
            if section_text and len(section_text) > 50:
                content_parts.append(section_text)
        
        # Performance data
        performance_sections = soup.find_all(['div', 'p'], string=re.compile(r'\d+\s*(Mbps|GB/s|ms|fps)'))
        for perf in performance_sections[:5]:  # Limit to avoid spam
            perf_text = perf.get_text(strip=True)
            if perf_text and len(perf_text) > 15:
                content_parts.append(f"Performance: {perf_text}")
        
        return "\n\n".join(content_parts)
    
    def _extract_anandtech_content(self, soup: BeautifulSoup) -> str:
        """Extract content from AnandTech review pages."""
        # Similar structure to Tom's Hardware
        return self._extract_tomshardware_content(soup)
    
    def _extract_generic_review_content(self, soup: BeautifulSoup) -> str:
        """Extract generic review content."""
        content_parts = []
        
        # Try common review page selectors
        title = self._extract_by_selectors(soup, ['h1', '.title', '.review-title'])
        if title:
            content_parts.append(f"Review: {title}")
        
        # Look for pros/cons sections
        pros_cons = soup.find_all(['div', 'section'], string=re.compile(r'pros|advantages|benefits', re.I))
        for section in pros_cons[:2]:
            parent = section.find_parent(['div', 'section', 'article'])
            if parent:
                section_text = parent.get_text(strip=True)
                if section_text and len(section_text) > 30:
                    content_parts.append(section_text)
        
        # General article content
        article = soup.find(['article', 'main', '.content'])
        if article:
            article_text = article.get_text(strip=True)
            if article_text and len(article_text) > 100:
                # Take first 2000 characters to avoid too much noise
                content_parts.append(article_text[:2000])
        
        return "\n\n".join(content_parts)
    
    def _extract_by_selectors(self, soup: BeautifulSoup, selectors: List[str]) -> Optional[str]:
        """Extract text using a list of selectors, returning the first match."""
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text(strip=True)
                if text and len(text) >= 5:
                    return text
        return None
    
    def _calculate_review_confidence(self, content: str, word_count: int, url: str) -> float:
        """Calculate extraction confidence based on review content quality."""
        if word_count == 0:
            return 0.0
        
        # Use specialized profile for review sites
        base_confidence = self.quality_calc.calculate_base_confidence(
            word_count, ExtractorProfile.SPECIALIZED
        )
        
        # Review-specific bonuses
        review_bonus = 0.0
        content_lower = content.lower()
        
        # Boost confidence for review-specific indicators
        review_keywords = ['review', 'rating', 'score', 'pros', 'cons', 'verdict', 'testing', 'benchmark']
        keyword_matches = sum(1 for keyword in review_keywords if keyword in content_lower)
        review_bonus += keyword_matches * 0.03
        
        # Additional review site bonuses
        if word_count >= 500:  # Comprehensive reviews
            review_bonus += 0.10
        
        # Boost for numerical data (scores, measurements)
        number_patterns = [r'\d+/\d+', r'\d+\.\d+/\d+', r'\d+\s*mbps', r'\d+\s*ghz']
        for pattern in number_patterns:
            if re.search(pattern, content_lower):
                review_bonus += 0.05
                break
        
        # Boost for structured content
        if 'specifications:' in content_lower or 'methodology:' in content_lower:
            review_bonus += 0.05
        
        return min(1.0, base_confidence + review_bonus)