"""E-commerce content extractor for Amazon, eBay, and Shopify sites."""

import re
import httpx
from datetime import datetime
from typing import Dict, Optional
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


class EcommerceExtractor(BaseExtractor):
    """Specialized extractor for e-commerce sites like Amazon, eBay, Shopify."""
    
    def __init__(self):
        """Initialize ecommerce extractor with centralized quality calculator."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.ECOMMERCE_EXTRACTOR
    
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from e-commerce sites.
        
        Args:
            url: URL to extract content from
            settings: Application settings
            
        Returns:
            ExtractionResult with extracted content
        """
        start_time = datetime.now()
        methods_tried = [self.extraction_method]
        errors = []
        
        try:
            # Fetch HTML content with enhanced headers to avoid blocking
            headers = self._get_headers()
            
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=settings.brightdata_timeout, headers=headers)
                
                # Check for bot detection response codes
                if response.status_code == 403:
                    raise httpx.HTTPStatusError("Access denied - site blocking automated requests", 
                                               request=None, response=response)
                elif response.status_code == 429:
                    raise httpx.HTTPStatusError("Rate limited - too many requests", 
                                               request=None, response=response)
                elif response.status_code in [301, 302, 307, 308]:
                    # Handle redirects that might lead to blocking pages
                    location = response.headers.get('location', '').lower()
                    if 'captcha' in location or 'security' in location:
                        raise Exception("Redirected to CAPTCHA page")
                
                html_content = response.text
                logger.info("HTML fetched", url=url, html_length=len(html_content), status_code=response.status_code)
                
                # Check for empty content which often indicates bot blocking
                if len(html_content.strip()) == 0:
                    raise Exception("Empty response - likely blocked by bot detection")
                
                # Check for CAPTCHA or blocking pages in content
                if self._is_blocking_content(html_content):
                    raise Exception("Bot detection - CAPTCHA or security check required")
            
            # Parse with BeautifulSoup
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Extract content based on site type
            if self._is_amazon(url):
                logger.info("Using Amazon extraction method", url=url)
                content = self._extract_amazon_content(soup)
                logger.info("Amazon extraction result", url=url, content_length=len(content))
            elif self._is_ebay(url):
                logger.info("Using eBay extraction method", url=url)
                content = self._extract_ebay_content(soup)
            elif self._is_shopify(url):
                logger.info("Using Shopify extraction method", url=url)
                content = self._extract_shopify_content(soup)
            else:
                logger.info("Using generic ecommerce extraction method", url=url)
                content = self._extract_generic_ecommerce(soup)
            
            # Debug logging
            logger.info("E-commerce content extracted", 
                       url=url, 
                       content_length=len(content),
                       content_preview=content[:200] if content else "No content")
            
            # Calculate metrics
            word_count = len(content.split())
            char_count = len(content)
            
            # Calculate confidence based on content quality
            confidence = self._calculate_confidence(content, word_count)
            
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
            
        except httpx.HTTPStatusError as e:
            response_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            if e.response and e.response.status_code == 403:
                error_msg = "Access denied - site blocking automated requests"
            elif e.response and e.response.status_code == 429:
                error_msg = "Rate limited - too many requests"
            else:
                error_msg = f"HTTP error {e.response.status_code if e.response else 'unknown'}"
            
            logger.error("E-commerce extraction failed", url=url, error=error_msg)
            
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
        except Exception as e:
            response_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            error_str = str(e).lower()
            
            # Provide specific error messages for common bot detection scenarios
            if "captcha" in error_str or "security check" in error_str:
                error_msg = "Bot detection - CAPTCHA or security check required"
            elif "blocked" in error_str or "access denied" in error_str:
                error_msg = "Access denied - site blocking automated requests"
            elif "rate limit" in error_str:
                error_msg = "Rate limited by platform"
            else:
                error_msg = f"E-commerce extraction failed: {str(e)}"
            
            logger.error("E-commerce extraction failed", url=url, error=error_msg)
            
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
    
    def _is_ecommerce_site(self, url: str) -> bool:
        """Check if URL is from a supported e-commerce site."""
        return self._is_amazon(url) or self._is_ebay(url) or self._is_shopify(url)
    
    def _is_amazon(self, url: str) -> bool:
        """Check if URL is from Amazon."""
        return bool(re.search(r'amazon\.(com|co\.uk|de|fr|it|es|ca|au|in|jp)', url.lower()))
    
    def _is_ebay(self, url: str) -> bool:
        """Check if URL is from eBay."""
        return 'ebay.com' in url.lower()
    
    def _is_shopify(self, url: str) -> bool:
        """Check if URL is from a Shopify store."""
        return 'myshopify.com' in url.lower() or '/products/' in url.lower()
    
    def _extract_amazon_content(self, soup: BeautifulSoup) -> str:
        """Extract content from Amazon product page."""
        content_parts = []
        
        # Product title
        title = self._extract_by_selectors(
            soup, ['#productTitle', 'h1[data-automation-id="product-title"]']
        )
        if title:
            content_parts.append(f"Product: {title}")
        
        # Price - get the main price only
        price_elem = soup.select_one('.a-price .a-offscreen')
        if price_elem:
            price_text = price_elem.get_text(strip=True)
            content_parts.append(f"Price: {price_text}")
        else:
            # Fallback to manual price construction
            whole = soup.select_one('.a-price-whole')
            fraction = soup.select_one('.a-price-fraction')
            if whole and fraction:
                whole_text = whole.get_text(strip=True)
                fraction_text = fraction.get_text(strip=True)
                content_parts.append(f"Price: ${whole_text}{fraction_text}")
        
        # Features/bullets - try multiple selectors
        feature_selectors = [
            '#feature-bullets li',
            '.a-unordered-list li', 
            '[data-feature-name] li',
            '.feature li',
            '.product-features li'
        ]
        
        features_found = False
        for selector in feature_selectors:
            features = soup.select(selector)
            if features:
                for feature in features[:6]:  # Include more features for better content
                    feature_text = feature.get_text(strip=True)
                    if feature_text and len(feature_text) > 10:
                        content_parts.append(feature_text)
                        features_found = True
                if features_found:
                    break
        
        # Reviews
        reviews = soup.select('[data-hook="review-body"] span, .review-text')
        for review in reviews[:5]:  # Include more reviews for richer content
            review_text = review.get_text(strip=True)
            if review_text and len(review_text) > 20:
                content_parts.append(f"Review: {review_text}")
        
        # Product description - try multiple selectors
        description_selectors = [
            '#productDescription',
            '#aplus', 
            '.product-description',
            '[data-feature-name="productDescription"]',
            '.a-section.a-spacing-medium'
        ]
        
        description = self._extract_by_selectors(soup, description_selectors, min_length=30)
        if description:
            content_parts.append(f"Description: {description}")
        
        # If still no substantial content, try to get any meaningful text
        if len(" ".join(content_parts).split()) < 50:
            # Fallback: get main content from body but filter out navigation
            main_text = soup.get_text(separator=' ', strip=True)
            if main_text and len(main_text) > 200:
                # Take first 1000 characters as fallback
                content_parts.append(f"Content: {main_text[:1000]}")
        
        return "\n\n".join(content_parts)
    
    def _extract_ebay_content(self, soup: BeautifulSoup) -> str:
        """Extract content from eBay item page."""
        content_parts = []
        
        # Item title
        title = self._extract_by_selectors(
            soup, ['#x-title-label-lbl', 'h1[data-testid="item-title"]', '.x-item-title-label']
        )
        if title:
            content_parts.append(f"Item: {title}")
        
        # Price
        price_selectors = ['.notranslate', '.u-flL', '.display-price']
        for selector in price_selectors:
            price_elem = soup.select_one(selector)
            if price_elem:
                price_text = price_elem.get_text(strip=True)
                if any(currency in price_text for currency in ['$', '£', '€', '¥']):
                    content_parts.append(f"Price: {price_text}")
                    break
        
        # Condition
        condition = self._extract_by_selectors(
            soup, ['.u-flL.condText', '.condition-text']
        )
        if condition:
            content_parts.append(f"Condition: {condition}")
        
        # Description
        description = self._extract_by_selectors(
            soup, ['#desc_div', '.item-description', '.description-content'], min_length=20
        )
        if description:
            content_parts.append(f"Description: {description}")
        
        return "\n\n".join(content_parts)
    
    def _extract_shopify_content(self, soup: BeautifulSoup) -> str:
        """Extract content from Shopify store."""
        content_parts = []
        
        # Product title
        title = self._extract_by_selectors(
            soup, ['.product-title', 'h1.product__title', '.product-single__title']
        )
        if title:
            content_parts.append(f"Product: {title}")
        
        # Price
        price = self._extract_by_selectors(
            soup, ['.price', '.product-price', '.product__price']
        )
        if price:
            content_parts.append(f"Price: {price}")
        
        # Description
        description = self._extract_by_selectors(
            soup, ['.product-description', '.product__description', '.rte'], min_length=20
        )
        if description:
            content_parts.append(f"Description: {description}")
        
        # Reviews
        review_selectors = ['.product-reviews .review', '.reviews .review-content', '.review']
        reviews = soup.select(review_selectors[0]) or soup.select(review_selectors[2])
        for review in reviews[:3]:  # Include more reviews for better content
            review_text = review.get_text(strip=True)
            if review_text and len(review_text) > 15:
                content_parts.append(f"Review: {review_text}")
        
        return "\n\n".join(content_parts)
    
    def _extract_generic_ecommerce(self, soup: BeautifulSoup) -> str:
        """Extract generic e-commerce content."""
        content_parts = []
        
        # Try common product title patterns
        title_selectors = ['h1', '.product-title', '.title', '[data-testid*="title"]']
        for selector in title_selectors:
            title_elem = soup.select_one(selector)
            if title_elem:
                title_text = title_elem.get_text(strip=True)
                if len(title_text) > 5:
                    content_parts.append(f"Product: {title_text}")
                    break
        
        # Try common price patterns
        price_selectors = ['.price', '.product-price', '[data-testid*="price"]']
        for selector in price_selectors:
            price_elem = soup.select_one(selector)
            if price_elem:
                price_text = price_elem.get_text(strip=True)
                if any(currency in price_text for currency in ['$', '£', '€', '¥']):
                    content_parts.append(f"Price: {price_text}")
                    break
        
        # Get main content
        main_content = soup.get_text(strip=True)
        if main_content:
            # Take first 500 characters as fallback
            content_parts.append(main_content[:500])
        
        return "\n\n".join(content_parts)
    
    def _calculate_confidence(self, content: str, word_count: int) -> float:
        """Calculate confidence using standardized system + ecommerce bonuses."""
        if word_count == 0:
            return 0.0
        
        # Use specialized profile for ecommerce sites
        base_confidence = self.quality_calc.calculate_base_confidence(
            word_count, ExtractorProfile.SPECIALIZED
        )
        
        # Ecommerce-specific bonuses (preserve existing logic)
        ecommerce_bonus = 0.0
        
        # Boost confidence for key e-commerce indicators
        ecommerce_keywords = ['price', 'product', 'review', 'description', 'feature']
        keyword_matches = sum(1 for keyword in ecommerce_keywords if keyword.lower() in content.lower())
        ecommerce_bonus += keyword_matches * 0.05
        
        # Check for price indicators
        if any(currency in content for currency in ['$', '£', '€', '¥']):
            ecommerce_bonus += 0.1
        
        # Boost for product-specific elements
        if any(element in content.lower() for element in ['add to cart', 'buy now', 'in stock', 'rating']):
            ecommerce_bonus += 0.08
        
        return min(1.0, base_confidence + ecommerce_bonus)
    
    def _extract_by_selectors(self, soup: BeautifulSoup, selectors: list[str], min_length: int = 5) -> Optional[str]:
        """Extract text using a list of selectors, returning the first match."""
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text(strip=True)
                if text and len(text) >= min_length:
                    return text
        return None
    
    def _get_headers(self) -> Dict[str, str]:
        """Get realistic browser headers to avoid bot detection."""
        return {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
            "Cache-Control": "max-age=0",
        }
    
    def _is_blocking_content(self, html_content: str) -> bool:
        """Check if HTML content indicates bot detection/blocking."""
        content_lower = html_content.lower()
        
        blocking_indicators = [
            "captcha", "security check", "verify you are human", 
            "access denied", "blocked", "bot detection",
            "please complete the verification", "suspicious activity"
        ]
        
        return any(indicator in content_lower for indicator in blocking_indicators)