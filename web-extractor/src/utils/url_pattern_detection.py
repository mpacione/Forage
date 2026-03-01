"""Specialized URL pattern detection for improved content routing."""

import re
from typing import Dict, List, Tuple, Optional
from urllib.parse import urlparse, unquote

from src.models import ContentType
from src.logging import get_logger

logger = get_logger(__name__)


class URLPatternDetector:
    """Detects content type based on URL patterns with priority system."""
    
    def __init__(self):
        """Initialize URL pattern detector with pattern definitions."""
        self._compile_patterns()
    
    def _compile_patterns(self) -> None:
        """Compile regex patterns for efficient matching."""
        # Pattern definitions with priorities (lower number = higher priority)
        self.pattern_definitions = [
            # Highest priority: Specific file types
            (1, ContentType.PDF_DOCUMENT, [
                r'\.pdf$',
                r'\.pdf\?',
                r'/pdf/',
                r'arxiv\.org/pdf/'
            ]),
            
            # High priority: Media platforms
            (2, ContentType.YOUTUBE_VIDEO, [
                r'(?:www\.)?youtube\.com/watch',
                r'(?:www\.)?youtube\.com/embed',
                r'youtu\.be/',
                r'(?:m\.)?youtube\.com/watch',
                r'youtube\.com/playlist'
            ]),
            
            # High priority: Social media platforms
            (3, ContentType.SOCIAL_MEDIA, [
                r'(?:www\.|old\.)?reddit\.com',
                r'(?:www\.|mobile\.)?(?:twitter|x)\.com',
                r'(?:www\.)?linkedin\.com',
                r'(?:www\.)?facebook\.com',
                r'(?:www\.)?instagram\.com',
                r'youtube\.com/(?!watch|embed)'  # YouTube non-video pages
            ]),
            
            # High priority: Specific patterns that override generic subdomains
            (4, ContentType.NEWS_ARTICLE, [
                r'[^/]+\.news\.com',  # *.news.com domains
                r'news\.[^/]+/article/',
                r'[^/]+\.com/news/',
                r'[^/]+\.com/article/'
            ]),
            
            (5, ContentType.TECHNICAL_DOCS, [
                r'docs\.[^/]+\.com',  # docs.*.com domains 
                r'[^/]+\.docs\.com',  # *.docs.com domains
                r'docs\.[^/]+/api/',
                r'[^/]+/docs/api/',
                r'help\.[^/]+/articles/',  # help.*.com/articles/
                r'support\.[^/]+/documentation/',  # support.*.com/documentation/
                r'manual\.[^/]+',  # manual.*.com
                r'guide\.[^/]+',   # guide.*.com
            ]),
            
            # High priority: Specific e-commerce patterns that might conflict with app subdomains
            (6, ContentType.ECOMMERCE, [
                r'shopify\.[^/]+/products/',
                r'app\.[^/]+.*?/products/',
                r'app\.[^/]+.*?/product/',
                r'app\.[^/]+.*?/shop/',
                r'app\.[^/]+.*?/buy/'
            ]),
            
            # High priority: JavaScript applications (app subdomains)  
            (7, ContentType.JAVASCRIPT_APP, [
                r'app\.[^/]+',
                r'dashboard\.[^/]+',
                r'console\.[^/]+',
                r'admin\.[^/]+',
                r'panel\.[^/]+',
                r'web\.whatsapp\.com',
                r'discord\.com',
                r'notion\.so',
                r'figma\.com'
            ]),
            
            # Medium priority: Technical documentation
            (8, ContentType.TECHNICAL_DOCS, [
                r'docs\.[^/]+',
                r'developer\.[^/]+',
                r'api\.[^/]+',
                r'/docs/',
                r'/documentation/',
                r'/api/',
                r'/manual/',
                r'/guide/',
                r'/help/',
                r'/support/',
                r'/wiki/',
                r'confluence\.[^/]+',
                r'github\.com/[^/]+/[^/]+/wiki',
                r'github\.com/[^/]+/[^/]+/blob/[^/]+/README\.',
                r'github\.com/[^/]+/[^/]+/blob/[^/]+/docs/',
                r'github\.com/[^/]+/[^/]+/blob/[^/]+/.*\.md$',
                r'stackoverflow\.com/questions/'
            ]),
            
            # Medium priority: E-commerce sites (general patterns)
            (9, ContentType.ECOMMERCE, [
                r'shop\.[^/]+',
                r'store\.[^/]+',
                r'market\.[^/]+',
                r'buy\.[^/]+',
                r'cart\.[^/]+',
                r'/product/',
                r'/item/',
                r'/products/',
                r'/shop/',
                r'/buy/',
                r'/cart/',
                r'/checkout/',
                r'/listing/',
                r'amazon\.',
                r'ebay\.',
                r'shopify\.'
            ]),
            
            # Medium priority: Specialized content types
            (8, ContentType.REVIEW_SITE, [
                r'rtings\.com',
                r'tomshardware\.com', 
                r'anandtech\.com',
                r'techradar\.com',
                r'pcmag\.com',
                r'techspot\.com',
                r'/review/',
                r'/reviews/',
                r'\.com/.*review'
            ]),
            
            (9, ContentType.GITHUB_REPOSITORY, [
                r'github\.com/[^/]+/[^/]+/?$',  # Main repo pages
                r'github\.com/[^/]+/[^/]+/blob/',  # File views
                r'github\.com/[^/]+/[^/]+/tree/',  # Directory views
                r'github\.com/[^/]+/[^/]+/wiki/',  # Wiki pages
                r'github\.com/[^/]+/[^/]+/releases/',  # Releases
            ]),
            
            (9, ContentType.SCIENTIFIC_PAPER, [
                r'arxiv\.org',
                r'biorxiv\.org', 
                r'medrxiv\.org',
                r'researchgate\.net',
                r'ieee\.org/.*paper',
                r'acm\.org/.*paper',
                r'nature\.com/articles/',
                r'science\.org/.*article',
                r'pmc\.ncbi\.nlm\.nih\.gov',  # NIH PMC articles
                r'ncbi\.nlm\.nih\.gov/pmc/',  # Alternative PMC format
                r'journals\.plos\.org',       # PLoS journals
                r'pubmed\.ncbi\.nlm\.nih\.gov', # PubMed articles
            ]),
            
            # Health/Medical content - higher priority than general web
            (8, ContentType.HEALTH_MEDICAL, [
                r'health\.harvard\.edu',
                r'mayoclinic\.org',
                r'webmd\.com',
                r'healthline\.com',
                r'medlineplus\.gov',
                r'nih\.gov',
                r'cdc\.gov',
                r'who\.int',
                r'health\.[^/]+',
                r'/health/',
                r'/medical/',
                r'/medicine/',
                r'/wellness/',
                r'patient\.info',
                r'nhs\.uk',
                r'healthdirect\.gov\.au',
            ]),
            
            # Academic papers from educational institutions
            (8, ContentType.ACADEMIC_PAPER, [
                r'\.edu/.*/(research|papers?|publications?)',
                r'\.edu/.*/(journal|proceedings)',
                r'\.edu/.*\.pdf',
                r'university\..*/(research|papers?)',
                r'\.ac\.uk/.*/(research|papers?)',
                r'/publications?/',
                r'/research/',
                r'/proceedings/',
                r'/thesis/',
                r'/dissertation/',
                r'scholar\.google\.com',
                r'semanticscholar\.org',
                r'jstor\.org',
            ]),
            
            (9, ContentType.FORUM_DISCUSSION, [
                r'stackoverflow\.com/questions/',
                r'stackexchange\.com',
                r'discourse\.',
                r'community\.',
                r'forum\.',
                r'discuss\.',
                r'/forums?/',
                r'/community/',
                r'/discussions?/',
                r'glassdoor\.[^/]+/community/',  # Glassdoor forums
                r'forum\..*\.com',               # Forum subdomains
                r'forums\..*\.com',              # Forums subdomains
                r'/threads?/',                   # Thread-based forums
                r'ibiza-spotlight\.com/threads/', # Specific forum sites
            ]),
            
            # Higher priority: Specific news sites (should override generic patterns)
            (7, ContentType.NEWS_ARTICLE, [
                r'(?:www\.)?(?:bbc|cnn|reuters|techcrunch|theverge|arstechnica|wired|nytimes)\.com',
                r'news\.[^/]+',
                r'/news/',
                r'/article/',
                r'/story/',
                r'edition\.cnn\.com',
                r'news\.ycombinator\.com'
            ]),
            
            # Lower priority: Blog posts
            (13, ContentType.BLOG_POST, [
                r'medium\.com',
                r'dev\.to',
                r'blog\.[^/]+',
                r'/blog/',
                r'/posts/',
                r'/articles/',
                r'engineering\.[^/]+',
                r'tech\.[^/]+',
                r'\.dev/'
            ]),
            
            # Lowest priority: General web (fallback)
            (14, ContentType.GENERAL_WEB, [
                r'.*'  # Matches everything
            ])
        ]
        
        # Compile patterns for efficiency
        self.compiled_patterns: List[Tuple[int, ContentType, List[re.Pattern]]] = []
        for priority, content_type, patterns in self.pattern_definitions:
            compiled = [re.compile(pattern, re.IGNORECASE) for pattern in patterns]
            self.compiled_patterns.append((priority, content_type, compiled))
        
        # Sort by priority (lowest number first)
        self.compiled_patterns.sort(key=lambda x: x[0])
    
    def detect_content_type(self, url: str) -> ContentType:
        """Detect content type from URL using pattern matching.
        
        Args:
            url: URL to analyze
            
        Returns:
            Detected ContentType
        """
        if not url:
            return ContentType.GENERAL_WEB
        
        url_lower = url.lower()
        
        # Check patterns in priority order
        for priority, content_type, patterns in self.compiled_patterns:
            for pattern in patterns:
                if pattern.search(url_lower):
                    logger.debug(f"Matched pattern for {content_type.value}", 
                               url=url, 
                               pattern=pattern.pattern,
                               priority=priority)
                    return content_type
        
        # Should never reach here due to GENERAL_WEB catch-all
        return ContentType.GENERAL_WEB
    
    def get_pattern_priorities(self) -> Dict[ContentType, int]:
        """Get priority mapping for all content types.
        
        Returns:
            Dictionary mapping ContentType to priority value
        """
        priorities = {}
        for priority, content_type, _ in self.pattern_definitions:
            priorities[content_type] = priority
        return priorities
    
    def get_patterns_for_type(self, content_type: ContentType) -> List[str]:
        """Get all patterns for a specific content type.
        
        Args:
            content_type: ContentType to get patterns for
            
        Returns:
            List of regex pattern strings
        """
        for priority, ct, patterns in self.pattern_definitions:
            if ct == content_type:
                return [p.pattern for p in self.compiled_patterns[priority-1][2]]
        return []
    
    def test_url_against_patterns(self, url: str) -> List[Tuple[ContentType, str, bool]]:
        """Test URL against all patterns for debugging.
        
        Args:
            url: URL to test
            
        Returns:
            List of (ContentType, pattern, matches) tuples
        """
        results = []
        url_lower = url.lower()
        
        for priority, content_type, patterns in self.compiled_patterns:
            for pattern in patterns:
                matches = bool(pattern.search(url_lower))
                results.append((content_type, pattern.pattern, matches))
        
        return results

    def _extract_original_url_from_archive(self, archive_url: str) -> Optional[str]:
        """Extract original URL from archive URLs.
        
        Supports:
        - Wayback Machine: https://web.archive.org/web/TIMESTAMP/ORIGINAL_URL
        - Archive.today: https://archive.today/TIMESTAMP/ORIGINAL_URL
        - Does not support Perma.cc (original URL not embedded)
        
        Args:
            archive_url: Archive URL to extract from
            
        Returns:
            Original URL if extractable, None otherwise
        """
        if not archive_url:
            return None
            
        try:
            # Wayback Machine patterns
            wayback_patterns = [
                # Standard format: https://web.archive.org/web/20210724054917/https://example.com
                r'https?://web\.archive\.org/web/\d{14}[a-z_]*/(.*)',
                # With flags: https://web.archive.org/web/20210724054917js_/https://example.com  
                r'https?://web\.archive\.org/web/\d{14}[a-z_]+/(.*)',
            ]
            
            for pattern in wayback_patterns:
                match = re.match(pattern, archive_url, re.IGNORECASE)
                if match:
                    original_url = match.group(1)
                    # URL decode the original URL
                    original_url = unquote(original_url)
                    # Ensure it has a protocol
                    if not original_url.startswith(('http://', 'https://')):
                        original_url = 'https://' + original_url
                    return original_url
            
            # Archive.today patterns  
            archive_today_patterns = [
                # Format: https://archive.today/2023.05.15-123456/https://example.com
                # Format: https://archive.today/2023.05.15-12:34:56/https://example.com (with colons)
                r'https?://archive\.today/[\d\.\-:]+/(.*)',
                # Alternative format: https://archive.md/2023.05.15-123456/https://example.com
                r'https?://archive\.md/[\d\.\-:]+/(.*)',
                # Alternative format: https://archive.ph/2023.05.15-123456/https://example.com
                r'https?://archive\.ph/[\d\.\-:]+/(.*)',
            ]
            
            for pattern in archive_today_patterns:
                match = re.match(pattern, archive_url, re.IGNORECASE)
                if match:
                    original_url = match.group(1)
                    # URL decode the original URL
                    original_url = unquote(original_url)
                    # Ensure it has a protocol
                    if not original_url.startswith(('http://', 'https://')):
                        original_url = 'https://' + original_url
                    return original_url
            
            # Perma.cc and other services don't embed the original URL
            # Return None for unsupported archive services
            return None
            
        except Exception as e:
            logger.debug("Error extracting original URL from archive", 
                        archive_url=archive_url, error=str(e))
            return None

    def detect_content_type_with_archive_awareness(self, url: str) -> ContentType:
        """Detect content type with archive URL awareness.
        
        First attempts to extract the original URL from archive URLs,
        then performs content type detection on the original URL.
        Falls back to archive URL detection if extraction fails.
        
        Args:
            url: URL to analyze (may be archive URL)
            
        Returns:
            ContentType based on original URL when possible
        """
        if not url:
            return ContentType.GENERAL_WEB
            
        # Try to extract original URL from archive
        original_url = self._extract_original_url_from_archive(url)
        
        if original_url:
            # Use original URL for content type detection
            logger.debug("Extracted original URL from archive", 
                        archive_url=url, 
                        original_url=original_url)
            return self.detect_content_type(original_url)
        else:
            # Fall back to regular detection on the archive URL
            logger.debug("Could not extract original URL, using archive URL for detection", 
                        archive_url=url)
            return self.detect_content_type(url)