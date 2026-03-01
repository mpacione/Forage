"""
BrightData Content Cleaner - Removes navigation, ads, and duplicates from BrightData extractions.
"""

import re
from typing import List, Set, Dict, Optional
from collections import Counter
import asyncio


class BrightDataContentCleaner:
    """
    Cleans BrightData extraction results to remove noise and focus on main content.
    """
    
    # Navigation and boilerplate patterns to remove
    NAVIGATION_PATTERNS = [
        r'Skip to content',
        r'Skip to main content', 
        r'Main navigation',
        r'You are here:',
        r'Breadcrumb',
        r'Home\s*>\s*\w+',
        r'Back to \w+',
        r'Previous article',
        r'Next article',
        r'Share this article',
        r'Print this page',
        r'Email this page',
        r'Copy this page to clipboard',
        r'Recent Articles',
        r'Related Articles',
        r'Most Popular',
        r'Trending Now',
        r'Advertisement',
        r'ADVERTISEMENT',
        r'\[Ad\]',
        r'Sponsored Content',
        r'Subscribe to.*newsletter',
        r'Follow us on.*',
        r'Like us on Facebook',
        r'Connect with us',
        r'Sign up.*',
        r'Log in.*',
        r'Already a subscriber\?',
        r'Footer',
        r'Copyright.*',
        r'All rights reserved',
        r'Terms of Service',
        r'Privacy Policy',
        r'Cookie Policy',
    ]
    
    # Site-specific boilerplate
    SITE_SPECIFIC_PATTERNS = {
        'harvard.edu': [
            r'Harvard Health Publishing',
            r'Get the latest in health news',
            r'Staying Healthy',
            r'A service to our readers',
        ],
        'github.com': [
            r'You signed in with another tab or window',
            r'Reload to refresh your session',
            r'You signed out in another tab or window',
            r'GitHub Desktop',
            r'Codespaces',
            r'Clone with HTTPS',
            r'Download ZIP',
        ],
        'stackoverflow.com': [
            r'Stack Overflow for Teams',
            r'Collectives™ on Stack Overflow',
            r'Browse other questions tagged',
            r'Ask your own question',
        ],
        'news': [  # Generic news sites
            r'Breaking news',
            r'Subscribe to our newsletter',
            r'Download our app',
            r'Follow our live coverage',
            r'More stories like this',
        ]
    }
    
    # Content section markers (keep everything between these)
    CONTENT_MARKERS = {
        'article_start': [
            r'<article',
            r'class="article"',
            r'class="post"',
            r'class="content"',
            r'id="content"',
            r'role="main"',
        ],
        'article_end': [
            r'</article>',
            r'class="sidebar"',
            r'class="footer"',
            r'Related articles',
            r'Comments section',
        ]
    }
    
    def __init__(self):
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Compile regex patterns for performance."""
        self.nav_patterns = [
            re.compile(pattern, re.IGNORECASE | re.MULTILINE) 
            for pattern in self.NAVIGATION_PATTERNS
        ]
        
        self.site_patterns = {}
        for site, patterns in self.SITE_SPECIFIC_PATTERNS.items():
            self.site_patterns[site] = [
                re.compile(pattern, re.IGNORECASE | re.MULTILINE)
                for pattern in patterns
            ]
    
    async def clean_content(self, content: str, url: str, content_type: str) -> str:
        """
        Clean BrightData content by removing navigation, ads, and duplicates.
        
        Args:
            content: Raw content from BrightData
            url: Original URL (for site-specific cleaning)
            content_type: Type of content being cleaned
            
        Returns:
            Cleaned content with noise removed
        """
        if not content or not content.strip():
            return content
        
        # Step 1: Basic cleanup
        cleaned = self._basic_cleanup(content)
        
        # Step 2: Remove navigation and boilerplate
        cleaned = self._remove_navigation(cleaned, url)
        
        # Step 3: Remove duplicated paragraphs (common in BrightData results)
        cleaned = self._remove_duplicates(cleaned)
        
        # Step 4: Extract main content sections
        cleaned = self._extract_main_content(cleaned, content_type)
        
        # Step 5: Final formatting cleanup
        cleaned = self._final_formatting(cleaned)
        
        return cleaned
    
    def _basic_cleanup(self, content: str) -> str:
        """Basic text cleanup."""
        # Remove excessive whitespace
        content = re.sub(r'\n\s*\n\s*\n+', '\n\n', content)  # Max 2 newlines
        content = re.sub(r'[ \t]+', ' ', content)  # Multiple spaces to single
        content = re.sub(r'^\s+', '', content, flags=re.MULTILINE)  # Leading spaces on lines
        
        # Remove common HTML artifacts that might slip through
        content = re.sub(r'&nbsp;', ' ', content)
        content = re.sub(r'&[a-z]+;', '', content)  # HTML entities
        
        return content.strip()
    
    def _remove_navigation(self, content: str, url: str) -> str:
        """Remove navigation and boilerplate content."""
        lines = content.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line = line.strip()
            if not line:
                cleaned_lines.append('')
                continue
            
            # Check against general navigation patterns
            is_nav = False
            for pattern in self.nav_patterns:
                if pattern.search(line):
                    is_nav = True
                    break
            
            if is_nav:
                continue
            
            # Check against site-specific patterns
            for site, patterns in self.site_patterns.items():
                if site in url or (site == 'news' and any(news_indicator in url for news_indicator in ['news', 'article', 'story'])):
                    for pattern in patterns:
                        if pattern.search(line):
                            is_nav = True
                            break
                    if is_nav:
                        break
            
            if not is_nav:
                cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)
    
    def _remove_duplicates(self, content: str) -> str:
        """Remove duplicated paragraphs and sections."""
        paragraphs = []
        current_paragraph = []
        
        for line in content.split('\n'):
            line = line.strip()
            if not line:  # Empty line - end of paragraph
                if current_paragraph:
                    para_text = '\n'.join(current_paragraph)
                    paragraphs.append(para_text)
                    current_paragraph = []
                paragraphs.append('')  # Preserve paragraph breaks
            else:
                current_paragraph.append(line)
        
        # Add final paragraph if exists
        if current_paragraph:
            para_text = '\n'.join(current_paragraph)
            paragraphs.append(para_text)
        
        # Remove duplicate paragraphs (keep first occurrence)
        seen_paragraphs = set()
        unique_paragraphs = []
        
        for para in paragraphs:
            if not para:  # Keep empty lines
                unique_paragraphs.append(para)
                continue
            
            # Normalize for comparison (remove minor variations)
            normalized = re.sub(r'[^a-zA-Z0-9\s]', '', para.lower()).strip()
            
            # Skip very short paragraphs in duplicate check (likely navigation)
            if len(normalized.split()) < 5:
                unique_paragraphs.append(para)
                continue
            
            if normalized not in seen_paragraphs:
                seen_paragraphs.add(normalized)
                unique_paragraphs.append(para)
            # else: skip duplicate
        
        return '\n'.join(unique_paragraphs)
    
    def _extract_main_content(self, content: str, content_type: str) -> str:
        """Extract main content based on content type."""
        lines = content.split('\n')
        
        # For articles, prioritize content after the first header
        if content_type in ['news_article', 'blog_post', 'health_medical']:
            main_content_started = False
            main_lines = []
            
            for line in lines:
                line_stripped = line.strip()
                
                # Start collecting after first substantial header
                if not main_content_started and line_stripped.startswith('#'):
                    main_content_started = True
                    main_lines.append(line)
                    continue
                
                if main_content_started:
                    # Stop at certain markers that indicate end of main content
                    if self._is_end_of_content(line_stripped):
                        break
                    main_lines.append(line)
            
            if main_lines:
                return '\n'.join(main_lines)
        
        # For technical docs, keep structured content
        elif content_type in ['technical_docs', 'api_docs']:
            # Keep headers, code blocks, and substantial paragraphs
            filtered_lines = []
            for line in lines:
                line_stripped = line.strip()
                if (line_stripped.startswith('#') or  # Headers
                    line_stripped.startswith('```') or  # Code blocks
                    len(line_stripped.split()) >= 8 or  # Substantial content
                    not line_stripped):  # Empty lines for structure
                    filtered_lines.append(line)
            return '\n'.join(filtered_lines)
        
        return content
    
    def _is_end_of_content(self, line: str) -> bool:
        """Check if line indicates end of main content."""
        end_indicators = [
            'related articles',
            'you might also like', 
            'recommended for you',
            'share this',
            'comments',
            'leave a comment',
            'subscribe',
            'newsletter',
            'follow us',
            'about the author',
            'author bio',
            'tags:',
            'categories:',
            'filed under:',
        ]
        
        line_lower = line.lower()
        return any(indicator in line_lower for indicator in end_indicators)
    
    def _final_formatting(self, content: str) -> str:
        """Final formatting cleanup."""
        # Remove excessive blank lines at start and end
        content = content.strip()
        
        # Ensure proper spacing around headers
        content = re.sub(r'\n(#+\s+[^\n]+)\n(?!\n)', r'\n\n\1\n\n', content)
        
        # Clean up multiple consecutive blank lines
        content = re.sub(r'\n\n\n+', '\n\n', content)
        
        # Remove very short lines that are likely navigation remnants
        lines = content.split('\n')
        filtered_lines = []
        
        for line in lines:
            stripped = line.strip()
            # Keep empty lines, headers, and substantial content
            if (not stripped or  # Empty line
                stripped.startswith('#') or  # Header
                len(stripped.split()) >= 4 or  # Substantial content
                any(marker in stripped.lower() for marker in ['published:', 'author:', 'date:', '**'])):  # Metadata
                filtered_lines.append(line)
        
        result = '\n'.join(filtered_lines)
        
        # Final whitespace cleanup
        result = re.sub(r'\n\s*\n\s*\n+', '\n\n', result)  # Max double newlines
        return result.strip()
    
    def get_cleaning_stats(self, original: str, cleaned: str) -> Dict[str, any]:
        """Get statistics about the cleaning process."""
        original_words = len(original.split()) if original else 0
        cleaned_words = len(cleaned.split()) if cleaned else 0
        original_lines = len(original.split('\n')) if original else 0
        cleaned_lines = len(cleaned.split('\n')) if cleaned else 0
        
        return {
            'original_words': original_words,
            'cleaned_words': cleaned_words,
            'words_removed': original_words - cleaned_words,
            'word_retention_rate': (cleaned_words / original_words) if original_words > 0 else 0,
            'original_lines': original_lines,
            'cleaned_lines': cleaned_lines,
            'lines_removed': original_lines - cleaned_lines,
            'estimated_noise_removed': max(0, (original_words - cleaned_words) / original_words) if original_words > 0 else 0
        }


# Test the cleaner
async def test_cleaner():
    """Test the content cleaner with sample BrightData output."""
    cleaner = BrightDataContentCleaner()
    
    # Sample noisy BrightData content (similar to what we saw from Harvard Health)
    sample_content = """Skip to content

Recent Articles

When pain signals an emergency: Symptoms you should never ignore

Does exercise give you energy?

# 7 ways to cure your hangover - Harvard Health

**Published:** 2006-12-20

Hangovers seem to be the body's way of reminding us about the hazards of overindulgence. Physiologically, it's a group effort: Diarrhea, fatigue, headache, nausea, and shaking are the classic symptoms.

## What causes hangovers?

The causes are as varied as the symptoms. Alcohol is metabolized into acetaldehyde, a substance that's toxic at high levels.

Hangovers seem to be the body's way of reminding us about the hazards of overindulgence. Physiologically, it's a group effort: Diarrhea, fatigue, headache, nausea, and shaking are the classic symptoms.

Drinking interferes with brain activity during sleep, so a hangover may be a form of sleep deprivation.

## 7 hangover remedies

Here are some proven methods to help cure your hangover:

1. **Hydration is key** - Drink plenty of water
2. **Get some rest** - Sleep helps your body recover
3. **Eat something bland** - Toast or crackers can help

Related Articles
Subscribe to our newsletter
Follow us on social media
Copyright Harvard Health Publishing"""
    
    print("🧹 Testing BrightData Content Cleaner")
    print(f"Original content: {len(sample_content)} characters")
    
    cleaned = await cleaner.clean_content(
        sample_content, 
        "https://www.health.harvard.edu/staying-healthy/7-ways-to-cure-your-hangover",
        "health_medical"
    )
    
    print(f"Cleaned content: {len(cleaned)} characters")
    print("\n--- CLEANED CONTENT ---")
    print(cleaned)
    
    # Get stats
    stats = cleaner.get_cleaning_stats(sample_content, cleaned)
    print(f"\n📊 Cleaning Stats:")
    print(f"  Words: {stats['original_words']} → {stats['cleaned_words']} ({stats['word_retention_rate']:.1%} retained)")
    print(f"  Lines: {stats['original_lines']} → {stats['cleaned_lines']}")
    print(f"  Noise removed: {stats['estimated_noise_removed']:.1%}")


if __name__ == '__main__':
    asyncio.run(test_cleaner())