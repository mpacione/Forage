"""Intelligent pre-extraction content detection using HTML head sampling."""

import re
import json
import httpx
from datetime import datetime
from typing import List, Dict, Set, Optional, Tuple
from bs4 import BeautifulSoup

from src.models import ContentType, ExtractionMethod, ContentAnalysisResult, SocialMediaPreview
from src.config import Settings
from src.logging import get_logger

logger = get_logger(__name__)


class IntelligentContentDetector:
    """Analyzes HTML head section to determine optimal extraction strategy."""
    
    def __init__(self):
        """Initialize intelligent content detector."""
        self.settings = None
        
    async def analyze_url_before_extraction(self, url: str, settings: Optional[Settings] = None) -> ContentAnalysisResult:
        """Analyze URL by sampling HTML head before full extraction.
        
        Args:
            url: URL to analyze
            settings: Application settings
            
        Returns:
            ContentAnalysisResult with intelligent detection
        """
        start_time = datetime.now()
        
        try:
            # Fetch first 8KB of HTML (covers most head sections)
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Range': 'bytes=0-8191'  # Request first 8KB only
            }
            
            async with httpx.AsyncClient() as client:
                try:
                    response = await client.get(url, headers=headers, timeout=5.0)
                    html_sample = response.text
                except httpx.HTTPStatusError as e:
                    if e.response.status_code == 416:  # Range not satisfiable
                        # Fallback to regular request
                        response = await client.get(url, timeout=5.0)
                        html_sample = response.text[:8192]  # Truncate to 8KB
                    else:
                        raise
                
                analysis_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
                
                return self.analyze_html_head(html_sample, url, analysis_time_ms)
                
        except Exception as e:
            logger.error("Intelligent content detection failed", url=url, error=str(e))
            # Fallback to URL-only detection
            analysis_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            return ContentAnalysisResult(
                detected_content_type=ContentType.GENERAL_WEB,
                confidence=0.3,
                detection_signals=["fallback_url_only"],
                conflicting_signals=[],
                requires_javascript=False,
                recommended_extractor=ExtractionMethod.TRAFILATURA,
                analysis_time_ms=analysis_time_ms,
                social_media_preview=SocialMediaPreview()  # Empty preview for fallback
            )
    
    def analyze_html_head(self, html_content: str, url: str, analysis_time_ms: int = 0) -> ContentAnalysisResult:
        """Analyze HTML head section for content intelligence.
        
        Args:
            html_content: HTML content (usually head section)
            url: Original URL for context
            analysis_time_ms: Time taken for analysis
            
        Returns:
            ContentAnalysisResult with detection results
        """
        soup = BeautifulSoup(html_content, 'html.parser')
        
        detection_signals = []
        conflicting_signals = []
        confidence = 0.5  # Base confidence
        content_type = ContentType.GENERAL_WEB
        requires_javascript = False
        recommended_extractor = ExtractionMethod.TRAFILATURA
        platform_detected = None
        
        # 1. OpenGraph type detection (highest priority)
        og_type = self._get_meta_property(soup, 'og:type')
        if og_type:
            if og_type == 'product':
                content_type = ContentType.ECOMMERCE
                recommended_extractor = ExtractionMethod.ECOMMERCE_EXTRACTOR
                confidence = 0.90
                detection_signals.append("og:type=product")
            elif og_type == 'article':
                content_type = ContentType.NEWS_ARTICLE
                recommended_extractor = ExtractionMethod.NEWSPAPER3K
                confidence = 0.85
                detection_signals.append("og:type=article")
            elif og_type == 'website':
                content_type = ContentType.GENERAL_WEB
                confidence = 0.60
                detection_signals.append("og:type=website")
        
        # 2. E-commerce platform detection
        platform_signals = self._detect_ecommerce_platform(soup)
        if platform_signals:
            content_type = ContentType.ECOMMERCE
            recommended_extractor = ExtractionMethod.ECOMMERCE_EXTRACTOR
            confidence = max(confidence, 0.80)
            detection_signals.extend(platform_signals)
            platform_detected = platform_signals[0].split('_')[0]  # Extract platform name
        
        # 3. JavaScript framework detection
        js_signals = self._detect_javascript_frameworks(soup)
        if js_signals:
            if 'requires_javascript_rendering' in js_signals:
                requires_javascript = True
                content_type = ContentType.JAVASCRIPT_APP
                recommended_extractor = ExtractionMethod.PLAYWRIGHT
                confidence = max(confidence, 0.85)
            detection_signals.extend(js_signals)
        
        # 4. Article/News detection
        article_signals = self._detect_article_content(soup)
        if article_signals and og_type != 'product':  # Don't override product detection
            if content_type == ContentType.GENERAL_WEB:
                content_type = ContentType.NEWS_ARTICLE
                recommended_extractor = ExtractionMethod.NEWSPAPER3K
                confidence = max(confidence, 0.75)
            detection_signals.extend(article_signals)
        
        # 5. Technical documentation detection  
        docs_signals = self._detect_documentation_content(soup, url)
        if docs_signals:
            if content_type == ContentType.GENERAL_WEB:
                content_type = ContentType.TECHNICAL_DOCS
                recommended_extractor = ExtractionMethod.GOOSE3
                confidence = max(confidence, 0.70)
            detection_signals.extend(docs_signals)
        
        # 6. Check for conflicting signals
        if og_type and platform_signals and og_type != 'product':
            conflicting_signals.append(f"og_type_{og_type}_vs_ecommerce_platform")
        
        # 7. Extract comprehensive social media preview metadata
        social_media_preview = self._extract_social_media_preview(soup, url)
        
        return ContentAnalysisResult(
            detected_content_type=content_type,
            confidence=confidence,
            detection_signals=detection_signals,
            conflicting_signals=conflicting_signals,
            requires_javascript=requires_javascript,
            recommended_extractor=recommended_extractor,
            platform_detected=platform_detected,
            analysis_time_ms=analysis_time_ms,
            social_media_preview=social_media_preview
        )
    
    def _get_meta_property(self, soup: BeautifulSoup, property_name: str) -> Optional[str]:
        """Extract meta property value."""
        meta_elem = soup.find('meta', property=property_name) or soup.find('meta', attrs={'name': property_name})
        return meta_elem.get('content') if meta_elem else None
    
    def _detect_ecommerce_platform(self, soup: BeautifulSoup) -> List[str]:
        """Detect e-commerce platform signatures."""
        signals = []
        html_text = str(soup).lower()
        
        # Shopify detection
        if 'shopify' in html_text or 'window.shopify' in html_text:
            signals.append('shopify_platform')
        
        # Magento detection
        if 'mage.' in html_text or 'magento' in html_text:
            signals.append('magento_platform')
        
        # WooCommerce detection
        if 'woocommerce' in html_text or 'wp-content' in html_text:
            signals.append('woocommerce_platform')
        
        # BigCommerce detection
        if 'bigcommerce' in html_text:
            signals.append('bigcommerce_platform')
        
        return signals
    
    def _detect_javascript_frameworks(self, soup: BeautifulSoup) -> List[str]:
        """Detect JavaScript frameworks and SPA indicators with reduced sensitivity."""
        signals = []
        html_text = str(soup).lower()
        
        # Only detect as JS-dependent if multiple strong indicators present
        js_score = 0
        
        # React detection (more specific)
        if ('react.min.js' in html_text or 'react.production.min.js' in html_text or 
            'reactdom' in html_text or 'window.react' in html_text):
            signals.append('react_framework')
            js_score += 2
        
        # Vue detection (more specific)
        if ('vue.min.js' in html_text or 'new vue(' in html_text or 
            'window.vue' in html_text):
            signals.append('vue_framework')
            js_score += 2
        
        # Angular detection (more specific)
        if ('angular.min.js' in html_text or 'ng-app=' in html_text or
            'window.angular' in html_text):
            signals.append('angular_framework')
            js_score += 2
        
        # Strong SPA indicators (must have multiple)
        spa_indicators = 0
        if 'id="root"' in html_text:
            spa_indicators += 1
        if 'id="app"' in html_text:
            spa_indicators += 1
        if 'noscript>you need javascript' in html_text:
            spa_indicators += 2  # Strong indicator
        if 'manifest.json' in html_text:
            spa_indicators += 1
        if '"type":"module"' in html_text:
            spa_indicators += 1
            
        if spa_indicators >= 1:  # Any SPA indicator is valuable when combined with framework detection
            signals.append('spa_indicators')
            js_score += spa_indicators
        
        # Only mark as requiring JavaScript if strong evidence (score >= 3)
        if js_score >= 3:
            signals.append('requires_javascript_rendering')
        
        return signals
    
    def _detect_article_content(self, soup: BeautifulSoup) -> List[str]:
        """Detect article/news content indicators."""
        signals = []
        
        # Article-specific meta tags
        if soup.find('meta', property='article:author'):
            signals.append('article_metadata')
        
        if soup.find('meta', property='article:published_time'):
            signals.append('article_metadata')
        
        # News site indicators
        title = soup.find('title')
        if title and title.get_text():
            title_text = title.get_text().lower()
            if any(indicator in title_text for indicator in ['news', 'breaking', 'report', 'exclusive']):
                signals.append('news_title_indicators')
        
        return signals
    
    def _detect_documentation_content(self, soup: BeautifulSoup, url: str) -> List[str]:
        """Detect technical documentation indicators."""
        signals = []
        
        # URL pattern check
        if '/docs/' in url.lower() or 'docs.' in url.lower():
            signals.append('docs_url_pattern')
        
        # Schema.org technical article detection
        scripts = soup.find_all('script', type='application/ld+json')
        for script in scripts:
            try:
                schema_data = json.loads(script.get_text())
                if isinstance(schema_data, dict):
                    schema_type = schema_data.get('@type', '').lower()
                    if 'techarticle' in schema_type or 'documentation' in schema_type:
                        signals.append('documentation_schema')
            except (json.JSONDecodeError, TypeError):
                pass
        
        # Documentation-specific title patterns
        title = soup.find('title')
        if title and title.get_text():
            title_text = title.get_text().lower()
            if any(indicator in title_text for indicator in ['api', 'documentation', 'reference', 'guide', 'manual']):
                signals.append('documentation_title')
        
        return signals
    
    def _extract_social_media_preview(self, soup: BeautifulSoup, url: str) -> SocialMediaPreview:
        """Extract comprehensive social media preview metadata from HTML head.
        
        Args:
            soup: BeautifulSoup object of HTML content
            url: Original URL for context
            
        Returns:
            SocialMediaPreview with extracted metadata
        """
        start_time = datetime.now()
        tags_found = 0
        
        # Initialize preview object
        preview = SocialMediaPreview()
        
        # Extract OpenGraph properties
        og_properties = {
            'og_title': 'og:title',
            'og_description': 'og:description', 
            'og_image': 'og:image',
            'og_url': 'og:url',
            'og_type': 'og:type',
            'og_site_name': 'og:site_name',
            'og_locale': 'og:locale'
        }
        
        for field_name, property_name in og_properties.items():
            value = self._get_meta_property(soup, property_name)
            if value:
                # Clean whitespace including newlines and tabs
                cleaned_value = ' '.join(value.strip().split())
                setattr(preview, field_name, cleaned_value)
                tags_found += 1
        
        # Extract Twitter Card properties
        twitter_properties = {
            'twitter_card': 'twitter:card',
            'twitter_title': 'twitter:title',
            'twitter_description': 'twitter:description',
            'twitter_image': 'twitter:image',
            'twitter_site': 'twitter:site',
            'twitter_creator': 'twitter:creator'
        }
        
        for field_name, property_name in twitter_properties.items():
            value = self._get_meta_property(soup, property_name)
            if value:
                # Clean whitespace including newlines and tabs
                cleaned_value = ' '.join(value.strip().split())
                setattr(preview, field_name, cleaned_value)
                tags_found += 1
        
        # Extract article-specific metadata
        article_author = self._get_meta_property(soup, 'article:author')
        if article_author:
            preview.article_author = article_author.strip()
            tags_found += 1
        
        # Handle article timestamps
        article_published = self._get_meta_property(soup, 'article:published_time')
        if article_published:
            try:
                # Parse ISO datetime format and convert to naive datetime
                dt_with_tz = datetime.fromisoformat(article_published.replace('Z', '+00:00'))
                preview.article_published_time = dt_with_tz.replace(tzinfo=None)  # Remove timezone for consistency
                tags_found += 1
            except ValueError:
                logger.debug(f"Failed to parse article:published_time: {article_published}")
        
        article_modified = self._get_meta_property(soup, 'article:modified_time')
        if article_modified:
            try:
                # Parse ISO datetime format and convert to naive datetime
                dt_with_tz = datetime.fromisoformat(article_modified.replace('Z', '+00:00'))
                preview.article_modified_time = dt_with_tz.replace(tzinfo=None)  # Remove timezone for consistency
                tags_found += 1
            except ValueError:
                logger.debug(f"Failed to parse article:modified_time: {article_modified}")
        
        # Extract article section and tags
        article_section = self._get_meta_property(soup, 'article:section')
        if article_section:
            preview.article_section = article_section.strip()
            tags_found += 1
        
        # Extract article tags (can be multiple)
        article_tags = soup.find_all('meta', property='article:tag')
        for tag_elem in article_tags:
            tag_content = tag_elem.get('content', '').strip()
            if tag_content:
                preview.article_tag.append(tag_content)
                tags_found += 1
        
        # Extract standard HTML metadata as fallbacks
        canonical_link = soup.find('link', rel='canonical')
        if canonical_link and canonical_link.get('href'):
            preview.canonical_url = canonical_link['href'].strip()
            tags_found += 1
        
        title_elem = soup.find('title')
        if title_elem and title_elem.get_text():
            preview.page_title = title_elem.get_text().strip()
            tags_found += 1
        
        meta_description = soup.find('meta', attrs={'name': 'description'})
        if meta_description and meta_description.get('content'):
            preview.meta_description = meta_description['content'].strip()
            tags_found += 1
        
        meta_keywords = soup.find('meta', attrs={'name': 'keywords'})
        if meta_keywords and meta_keywords.get('content'):
            preview.meta_keywords = meta_keywords['content'].strip()
            tags_found += 1
        
        # Extract Schema.org structured data from JSON-LD
        schema_scripts = soup.find_all('script', type='application/ld+json')
        for script in schema_scripts:
            try:
                schema_data = json.loads(script.get_text())
                if isinstance(schema_data, dict):
                    schema_type = schema_data.get('@type', '')
                    if schema_type:
                        preview.schema_org_type = schema_type
                        preview.schema_org_data = schema_data
                        tags_found += 1
                        break  # Use first valid schema.org data
            except (json.JSONDecodeError, TypeError):
                continue
        
        # Calculate extraction metadata
        extraction_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
        preview.extraction_time_ms = extraction_time_ms
        preview.tags_found_count = tags_found
        preview.extraction_successful = tags_found > 0
        
        # Calculate completeness score based on common social media tags
        core_og_tags = [preview.og_title, preview.og_description, preview.og_image, preview.og_url, preview.og_type]
        twitter_tags = [preview.twitter_card, preview.twitter_title, preview.twitter_description, preview.twitter_image]
        fallback_tags = [preview.page_title, preview.meta_description, preview.canonical_url]
        
        # Score based on presence of core social media tags
        og_score = sum(1 for tag in core_og_tags if tag is not None) / len(core_og_tags)
        twitter_score = sum(1 for tag in twitter_tags if tag is not None) / len(twitter_tags)
        fallback_score = sum(1 for tag in fallback_tags if tag is not None) / len(fallback_tags)
        
        # Weighted completeness with adjustment for mixed scenarios
        # If we have both OG and Twitter, boost the score
        has_og = any(tag is not None for tag in core_og_tags)
        has_twitter = any(tag is not None for tag in twitter_tags)
        
        if has_og and has_twitter:
            # Boost score when both are present
            preview.completeness_score = min(1.0, (og_score * 0.5) + (twitter_score * 0.4) + (fallback_score * 0.1) + 0.1)
        elif has_og:
            # OpenGraph only
            preview.completeness_score = (og_score * 0.7) + (fallback_score * 0.3)
        elif has_twitter:
            # Twitter only
            preview.completeness_score = (twitter_score * 0.7) + (fallback_score * 0.3)
        else:
            # Fallback only
            preview.completeness_score = fallback_score * 0.3
        
        logger.debug(f"Social media extraction completed for {url}", 
                    tags_found=tags_found,
                    completeness=preview.completeness_score,
                    time_ms=extraction_time_ms)
        
        return preview
    
    async def _validate_social_media_images(
        self, 
        preview: SocialMediaPreview, 
        settings: Optional['Settings'] = None
    ) -> SocialMediaPreview:
        """Validate social media image URLs if validation is enabled.
        
        Args:
            preview: SocialMediaPreview with potential image URLs
            settings: Application settings to check validation configuration
            
        Returns:
            Enhanced SocialMediaPreview with image validation results
        """
        if not settings or not settings.validate_social_media_images:
            return preview
        
        # Import here to avoid circular imports
        from src.utils.image_url_validator import ImageURLValidator
        
        validator = ImageURLValidator()
        
        try:
            # Validate images in parallel
            validation_results = await validator.validate_social_media_images(preview)
            
            if validation_results:
                # Attach validation results to preview
                enhanced_preview = preview.model_copy(update={
                    "image_validation": validation_results
                })
                
                # Log validation summary
                valid_count = sum(1 for result in validation_results.values() if result.is_valid)
                total_count = len(validation_results)
                logger.info(f"Image validation completed: {valid_count}/{total_count} valid images")
                
                return enhanced_preview
                
        except Exception as e:
            logger.warning(f"Image validation failed: {str(e)}")
            
        return preview
    
    async def extract_social_media_preview_with_validation(
        self, 
        soup: BeautifulSoup, 
        url: str, 
        settings: Optional['Settings'] = None
    ) -> SocialMediaPreview:
        """Extract social media preview with optional image validation.
        
        Args:
            soup: BeautifulSoup object of HTML content
            url: Original URL for context
            settings: Application settings for validation configuration
            
        Returns:
            SocialMediaPreview with optional image validation results
        """
        # Extract basic social media preview
        preview = self._extract_social_media_preview(soup, url)
        
        # Add image validation if enabled
        if settings and settings.validate_social_media_images:
            preview = await self._validate_social_media_images(preview, settings)
            
        return preview