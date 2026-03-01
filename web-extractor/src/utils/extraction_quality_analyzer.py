"""
Extraction Quality Analyzer - Determines if extraction results need BrightData fallback.
"""

import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

# For integration - use actual models
try:
    from src.models import ExtractionResult as ImportedExtractionResult
    ExtractionResult = ImportedExtractionResult
except ImportError:
    # Fallback for testing
    class MockExtractionResult:
        def __init__(self, content: str, confidence: float = 0.5):
            self.content = content
            self.confidence = confidence
    ExtractionResult = MockExtractionResult


class QualityLevel(Enum):
    EXCELLENT = "excellent"
    GOOD = "good"
    POOR = "poor"
    FAILED = "failed"


@dataclass
class QualityScore:
    """Detailed quality assessment of extraction result."""
    overall_score: float  # 0.0 to 1.0
    level: QualityLevel
    word_count: int
    issues: List[str]
    needs_brightdata: bool
    confidence_adjustment: float  # How much to adjust original confidence
    reasons: List[str]  # Why this score was assigned


class ExtractionQualityAnalyzer:
    """Analyzes extraction results to determine if BrightData fallback is needed."""
    
    # Content patterns that indicate poor extraction
    POOR_CONTENT_PATTERNS = {
        'error_pages': [
            r'page\s+not\s+found',
            r'404\s+error',
            r'access\s+denied',
            r'permission\s+denied',
            r'server\s+error',
            r'503\s+service\s+unavailable',
            r'temporarily\s+unavailable',
        ],
        'disclaimers_only': [
            r'as\s+a\s+service\s+to\s+our\s+readers',
            r'no\s+content\s+on\s+this\s+site.*should\s+ever\s+be\s+used',
            r'please\s+note\s+the\s+date\s+of\s+last\s+review',
            r'this\s+information\s+is\s+not\s+intended\s+to\s+replace',
            r'cookie\s+policy',
            r'privacy\s+policy',
            r'terms\s+of\s+service',
        ],
        'navigation_only': [
            r'^(home|about|contact|login|register|sign\s+up)$',
            r'click\s+the\s+button.*to\s+continue',
            r'skip\s+to\s+content',
            r'main\s+navigation',
            r'breadcrumb',
            r'you\s+are\s+here',
        ],
        'subscription_walls': [
            r'subscribe\s+to\s+continue\s+reading',
            r'this\s+content\s+is\s+for\s+subscribers',
            r'unlock\s+this\s+article',
            r'premium\s+content',
            r'sign\s+in\s+to\s+read',
            r'free\s+trial',
        ],
        'loading_states': [
            r'loading.*please\s+wait',
            r'javascript\s+is\s+required',
            r'enable\s+javascript',
            r'this\s+site\s+requires\s+javascript',
        ]
    }
    
    # Note: MIN_WORD_COUNTS now come from centralized configuration
    @property
    def MIN_WORD_COUNTS(self):
        """Get min word counts from centralized configuration."""
        return {
            content_type: thresholds["min_words"] 
            for content_type, thresholds in self.quality_calc.thresholds.content_type_thresholds.items()
        }
    
    # Content structure indicators
    STRUCTURE_INDICATORS = {
        'has_paragraphs': r'\n\s*\n',  # Blank lines between paragraphs
        'has_headers': r'^#+\s+.+$',  # Markdown headers
        'has_sentences': r'[.!?]\s+[A-Z]',  # Sentence boundaries
        'has_lists': r'^\s*[-*+]\s+',  # Bullet points
        'has_long_lines': r'.{100,}',  # Substantial content lines
    }

    def __init__(self):
        self._compile_patterns()
        from src.utils.quality_thresholds import StandardizedQualityCalculator
        self.quality_calc = StandardizedQualityCalculator()
    
    def _compile_patterns(self):
        """Compile regex patterns for performance."""
        self.compiled_patterns = {}
        for category, patterns in self.POOR_CONTENT_PATTERNS.items():
            self.compiled_patterns[category] = [
                re.compile(pattern, re.IGNORECASE | re.MULTILINE) 
                for pattern in patterns
            ]
        
        self.structure_patterns = {
            name: re.compile(pattern, re.MULTILINE | re.IGNORECASE)
            for name, pattern in self.STRUCTURE_INDICATORS.items()
        }
    
    def analyze_extraction_quality(
        self, 
        result, # ExtractionResult or MockExtractionResult
        url: str,
        content_type: str = 'default'
    ) -> QualityScore:
        """
        Analyze extraction quality and determine if BrightData fallback is needed.
        
        Args:
            result: The extraction result to analyze
            url: Original URL (for context)
            content_type: Type of content being extracted
            
        Returns:
            QualityScore with detailed analysis
        """
        # Fix: Auto-detect API endpoints and adjust content type
        if self._is_api_endpoint(url, result.content if result else ""):
            content_type = 'api_endpoint'
        if not result or not result.content:
            return QualityScore(
                overall_score=0.0,
                level=QualityLevel.FAILED,
                word_count=0,
                issues=['No content extracted'],
                needs_brightdata=True,
                confidence_adjustment=-1.0,
                reasons=['Complete extraction failure']
            )
        
        content = result.content.strip()
        if not content:
            return QualityScore(
                overall_score=0.0,
                level=QualityLevel.FAILED,
                word_count=0,
                issues=['Empty content'],
                needs_brightdata=True,
                confidence_adjustment=-1.0,
                reasons=['Content is empty']
            )
        
        # Initialize scoring
        issues = []
        reasons = []
        score_adjustments = []
        
        # 1. Basic metrics - use consistent word count from metadata if available
        # Fix: Use metadata word count if available to maintain consistency
        if hasattr(result, 'metadata') and hasattr(result.metadata, 'word_count'):
            word_count = result.metadata.word_count
        else:
            word_count = len(content.split())
        char_count = len(content)
        line_count = len(content.split('\n'))
        
        # Fix: Use different scoring for API endpoints
        if content_type == 'api_endpoint':
            # For API endpoints, use simplified scoring
            api_score = self._score_api_endpoint_quality(content, word_count, issues, reasons)
            score_adjustments.append(api_score)
        else:
            # Standard scoring for web content
            # 2. Check for poor content patterns
            poor_content_score = self._check_poor_content_patterns(content, issues, reasons)
            score_adjustments.append(poor_content_score)
            
            # 3. Check content structure
            structure_score = self._check_content_structure(content, issues, reasons)
            score_adjustments.append(structure_score)
            
            # 4. Check word count relative to content type
            word_count_score = self._check_word_count(word_count, content_type, issues, reasons)
            score_adjustments.append(word_count_score)
            
            # 5. Check content density
            density_score = self._check_content_density(content, word_count, line_count, issues, reasons)
            score_adjustments.append(density_score)
            
            # 6. Domain-specific checks
            domain_score = self._check_domain_specific_issues(url, content, issues, reasons)
            score_adjustments.append(domain_score)
        
        # Calculate overall score
        base_score = getattr(result, 'confidence', 0.5)  # Use extraction confidence as base
        overall_score = base_score + sum(score_adjustments)
        overall_score = max(0.0, min(1.0, overall_score))  # Clamp to [0, 1]
        
        # Determine quality level and BrightData need
        # Fix: Special handling for API endpoints
        if content_type == 'api_endpoint':
            # API endpoints have different quality expectations
            if overall_score >= 0.5:
                level = QualityLevel.GOOD
                needs_brightdata = False
            elif overall_score >= 0.2:
                level = QualityLevel.POOR
                needs_brightdata = word_count < 10  # Only escalate for very minimal content
            else:
                level = QualityLevel.FAILED
                needs_brightdata = True
        else:
            # Use centralized quality thresholds for regular web content
            quality_thresholds = self.quality_calc.get_quality_level_thresholds(content_type)
            if overall_score >= quality_thresholds["excellent"]:
                level = QualityLevel.EXCELLENT
                needs_brightdata = False
            elif overall_score >= quality_thresholds["good"]:
                level = QualityLevel.GOOD
                needs_brightdata = False
            elif overall_score >= quality_thresholds["poor"]:
                level = QualityLevel.POOR
                needs_brightdata = True
            else:
                level = QualityLevel.FAILED
                needs_brightdata = True
        
        # Override: always use BrightData for very short content with issues (except API endpoints)
        short_threshold = self.quality_calc.thresholds.analyzer_thresholds["short_content_brightdata_threshold"]
        if content_type != 'api_endpoint' and word_count < short_threshold and issues:
            needs_brightdata = True
            reasons.append(f"Very short content ({word_count} words) with quality issues")
        
        confidence_adjustment = overall_score - base_score
        
        return QualityScore(
            overall_score=overall_score,
            level=level,
            word_count=word_count,
            issues=issues,
            needs_brightdata=needs_brightdata,
            confidence_adjustment=confidence_adjustment,
            reasons=reasons
        )
    
    def _check_poor_content_patterns(self, content: str, issues: List[str], reasons: List[str]) -> float:
        """Check for patterns indicating poor extraction."""
        score_adjustment = 0.0
        found_issues = []
        
        for category, patterns in self.compiled_patterns.items():
            for pattern in patterns:
                if pattern.search(content):
                    found_issues.append(category)
                    break  # Only count each category once
        
        if found_issues:
            # Severe penalty for error pages and subscription walls
            if 'error_pages' in found_issues:
                score_adjustment -= 0.6
                issues.append("Detected error page content")
                reasons.append("Content appears to be an error page")
            
            if 'subscription_walls' in found_issues:
                score_adjustment -= 0.5
                issues.append("Detected subscription/paywall content")
                reasons.append("Content blocked by paywall")
            
            if 'disclaimers_only' in found_issues:
                score_adjustment -= 0.4
                issues.append("Contains only legal disclaimers")
                reasons.append("Content is mostly legal disclaimers")
            
            if 'navigation_only' in found_issues:
                score_adjustment -= 0.3
                issues.append("Contains primarily navigation elements")
                reasons.append("Content is mostly navigation")
            
            if 'loading_states' in found_issues:
                score_adjustment -= 0.5
                issues.append("Contains loading/JavaScript required messages")
                reasons.append("Site requires JavaScript rendering")
        
        return score_adjustment
    
    def _check_content_structure(self, content: str, issues: List[str], reasons: List[str]) -> float:
        """Check content structure quality."""
        structure_scores = {}
        
        for indicator, pattern in self.structure_patterns.items():
            matches = pattern.findall(content)
            structure_scores[indicator] = len(matches)
        
        score_adjustment = 0.0
        
        # Bonus for good structure
        if structure_scores['has_paragraphs'] >= 2:
            score_adjustment += 0.1
            reasons.append("Good paragraph structure")
        
        if structure_scores['has_headers'] >= 1:
            score_adjustment += 0.1
            reasons.append("Contains headers")
        
        if structure_scores['has_sentences'] >= 5:
            score_adjustment += 0.1
            reasons.append("Multiple well-formed sentences")
        
        if structure_scores['has_long_lines'] >= 3:
            score_adjustment += 0.1
            reasons.append("Contains substantial content lines")
        
        # Penalties for poor structure
        if structure_scores['has_sentences'] < 2:
            score_adjustment -= 0.2
            issues.append("Very few complete sentences")
            reasons.append("Content lacks sentence structure")
        
        if structure_scores['has_long_lines'] == 0:
            score_adjustment -= 0.15
            issues.append("No substantial content lines")
            reasons.append("All lines are very short")
        
        return score_adjustment
    
    def _check_word_count(self, word_count: int, content_type: str, issues: List[str], reasons: List[str]) -> float:
        """Check if word count is appropriate for content type."""
        min_words = self.MIN_WORD_COUNTS.get(content_type, self.MIN_WORD_COUNTS['default'])
        
        if word_count < min_words * 0.3:  # Less than 30% of expected
            issues.append(f"Very low word count for {content_type}")
            reasons.append(f"Only {word_count} words (expected >{min_words})")
            return -0.4
        elif word_count < min_words * 0.6:  # Less than 60% of expected
            issues.append(f"Low word count for {content_type}")
            reasons.append(f"Only {word_count} words (expected >{min_words})")
            return -0.2
        elif word_count >= min_words * 2:  # More than expected (good!)
            reasons.append(f"Good content length ({word_count} words)")
            return 0.1
        else:
            return 0.0  # Acceptable word count
    
    def _check_content_density(self, content: str, word_count: int, line_count: int, issues: List[str], reasons: List[str]) -> float:
        """Check content density (words per line, etc.)."""
        if line_count == 0:
            return -0.3
        
        words_per_line = word_count / line_count
        
        if words_per_line < 2:  # Very sparse content
            issues.append("Very sparse content (low words per line)")
            reasons.append(f"Only {words_per_line:.1f} words per line")
            return -0.2
        elif words_per_line < 4:  # Somewhat sparse
            issues.append("Sparse content")
            reasons.append(f"Only {words_per_line:.1f} words per line")
            return -0.1
        elif words_per_line > 15:  # Dense, good content
            reasons.append("Dense, substantial content")
            return 0.1
        else:
            return 0.0
    
    def _check_domain_specific_issues(self, url: str, content: str, issues: List[str], reasons: List[str]) -> float:
        """Check for domain-specific extraction issues."""
        score_adjustment = 0.0
        
        # GitHub specific checks
        if 'github.com' in url:
            if 'README' in content or '# ' in content:
                reasons.append("Successfully extracted GitHub README content")
                score_adjustment += 0.1
            elif len(content.split()) < 50:
                issues.append("GitHub page may require JavaScript rendering")
                reasons.append("GitHub content appears incomplete")
                score_adjustment -= 0.3
        
        # Amazon specific checks
        elif 'amazon.com' in url:
            if 'Page Not Found' in content or len(content.split()) < 20:
                issues.append("Amazon product page not accessible")
                reasons.append("Amazon returned 404 or minimal content")
                score_adjustment -= 0.4
        
        # News site checks
        elif any(domain in url for domain in ['news', 'techcrunch', 'reuters', 'bbc', 'cnn']):
            if len(content.split()) < 100:
                issues.append("News article appears truncated")
                reasons.append("News content shorter than expected")
                score_adjustment -= 0.2
        
        # Academic/medical site checks
        elif any(domain in url for domain in ['harvard.edu', 'nature.com', 'pubmed', 'arxiv']):
            if 'abstract' in content.lower() or 'introduction' in content.lower():
                reasons.append("Contains expected academic content structure")
                score_adjustment += 0.1
            elif len(content.split()) < 200:
                issues.append("Academic content appears incomplete")
                reasons.append("Academic content shorter than expected")
                score_adjustment -= 0.2
        
        return score_adjustment
    
    def get_brightdata_recommendation(self, quality_score: QualityScore, url: str) -> Dict[str, any]:
        """
        Get recommendation on whether to use BrightData and why.
        
        Returns:
            Dict with recommendation details
        """
        recommendation = {
            'use_brightdata': quality_score.needs_brightdata,
            'reason': 'N/A',
            'cost_justification': 'N/A',
            'expected_improvement': 'N/A'
        }
        
        if quality_score.needs_brightdata:
            if quality_score.level == QualityLevel.FAILED:
                # Fix: Don't say "completely failed" if there is actual content
                if quality_score.word_count == 0:
                    recommendation['reason'] = "Extraction completely failed"
                    recommendation['cost_justification'] = "High - no usable content without BrightData"
                    recommendation['expected_improvement'] = "Likely to extract full content"
                else:
                    recommendation['reason'] = f"Low quality extraction ({quality_score.word_count} words)"
                    recommendation['cost_justification'] = "Medium - content quality below standards"
                    recommendation['expected_improvement'] = "Higher quality content expected"
            
            elif quality_score.level == QualityLevel.POOR:
                if quality_score.word_count < 50:
                    recommendation['reason'] = f"Very short content ({quality_score.word_count} words)"
                    recommendation['cost_justification'] = "Medium - current content unusable"
                    recommendation['expected_improvement'] = "10-50x more content expected"
                else:
                    recommendation['reason'] = "Quality issues: " + ", ".join(quality_score.issues[:2])
                    recommendation['cost_justification'] = "Medium - content has significant issues"
                    recommendation['expected_improvement'] = "Much higher quality content"
            
            # Special cases based on domain
            if 'harvard.edu' in url or 'nature.com' in url:
                recommendation['expected_improvement'] = "Full article vs disclaimer only"
            elif 'github.com' in url:
                recommendation['expected_improvement'] = "Complete repository info vs minimal content"
        
        else:
            recommendation['reason'] = f"Quality acceptable ({quality_score.level.value})"
            recommendation['cost_justification'] = "Not needed - current extraction sufficient"
        
        return recommendation

    def _is_api_endpoint(self, url: str, content: str) -> bool:
        """Detect if URL/content represents an API endpoint rather than web content."""
        # URL patterns that indicate API endpoints
        api_url_patterns = [
            r'/api/',
            r'/v\d+/',  # versioned APIs
            r'\.json',
            r'/delay/\d+',  # HTTPBin delay endpoints
            r'/status/\d+',  # HTTPBin status endpoints
            r'/headers',
            r'/ip',
            r'/user-agent',
            r'httpbin\.org',
        ]
        
        # Check URL patterns
        for pattern in api_url_patterns:
            if re.search(pattern, url, re.IGNORECASE):
                return True
        
        # Check content patterns for API responses
        if content:
            content_lower = content.lower()
            # JSON-like responses
            if (content_lower.strip().startswith('{') and content_lower.strip().endswith('}')) or \
               ('content-type' in content_lower and 'json' in content_lower) or \
               ('http/1.1' in content_lower and ('200 ok' in content_lower or '404' in content_lower)) or \
               ('"args":' in content_lower or '"headers":' in content_lower):
                return True
        
        return False

    def _score_api_endpoint_quality(self, content: str, word_count: int, issues: List[str], reasons: List[str]) -> float:
        """Score quality specifically for API endpoints with appropriate criteria."""
        score_adjustment = 0.0
        
        # API endpoints have different quality expectations
        if word_count >= 10:  # Reasonable API response size
            reasons.append(f"Adequate API response content ({word_count} words)")
            score_adjustment += 0.2
        elif word_count >= 5:
            reasons.append(f"Minimal but acceptable API response ({word_count} words)")
            score_adjustment += 0.1
        else:
            issues.append(f"Very short API response ({word_count} words)")
            score_adjustment -= 0.1
        
        # Check for successful API response indicators
        content_lower = content.lower()
        if any(indicator in content_lower for indicator in ['200 ok', 'http/1.1 200', '"origin":', '"headers":']):
            reasons.append("Contains successful API response indicators")
            score_adjustment += 0.3
        elif any(indicator in content_lower for indicator in ['"args":', '"url":', 'content-type']):
            reasons.append("Contains API response structure")
            score_adjustment += 0.2
        
        # Check for error response indicators
        if any(error in content_lower for error in ['error', '404', '500', '403']):
            issues.append("API response indicates error")
            score_adjustment -= 0.2
        
        # JSON structure bonus
        if content.strip().startswith('{') and content.strip().endswith('}'):
            reasons.append("Valid JSON structure")
            score_adjustment += 0.1
        
        return score_adjustment


# Example usage and testing
def test_quality_analyzer():
    """Test the quality analyzer with sample extractions."""
    analyzer = ExtractionQualityAnalyzer()
    
    # Mock extraction results for testing
    test_cases = [
        # Poor extraction - disclaimer only
        {
            'content': "As a service to our readers, Harvard Health Publishing provides access to our library of archived content. Please note the date of last review or update on all articles. No content on this site, regardless of date, should ever be used as a substitute for direct medical advice from your doctor or other qualified clinician.",
            'url': 'https://www.health.harvard.edu/staying-healthy/7-ways-to-cure-your-hangover',
            'content_type': 'health_medical',
            'confidence': 0.75
        },
        # Good extraction - Wikipedia
        {
            'content': '''# Genetic engineering - Wikipedia

Genetic engineering, also called genetic modification or genetic manipulation, is the modification and manipulation of an organism's genes using technology. It is a set of technologies used to change the genetic makeup of cells, including the transfer of genes within and across species boundaries to produce improved or novel organisms.

## History
The first recombinant DNA molecule was made by Paul Berg in 1972 by combining DNA from the monkey virus SV40 with the lambda virus...

## Applications
Genetic engineering has been applied in numerous fields including research, medicine, industrial biotechnology and agriculture...''',
            'url': 'https://en.wikipedia.org/wiki/Genetic_engineering',
            'content_type': 'technical_docs',
            'confidence': 0.95
        },
        # Failed extraction
        {
            'content': '',
            'url': 'https://example.com/some-article',
            'content_type': 'news_article',
            'confidence': 0.0
        }
    ]
    
    for i, test_case in enumerate(test_cases):
        # Create mock result
        result = MockExtractionResult(test_case['content'], test_case['confidence'])
        
        # Analyze quality
        quality_score = analyzer.analyze_extraction_quality(
            result, 
            test_case['url'], 
            test_case['content_type']
        )
        
        # Get recommendation
        recommendation = analyzer.get_brightdata_recommendation(quality_score, test_case['url'])
        
        print(f"\n--- Test Case {i+1} ---")
        print(f"URL: {test_case['url']}")
        print(f"Content length: {len(test_case['content'])} chars")
        print(f"Quality Score: {quality_score.overall_score:.2f} ({quality_score.level.value})")
        print(f"Word Count: {quality_score.word_count}")
        print(f"Needs BrightData: {quality_score.needs_brightdata}")
        print(f"Issues: {quality_score.issues}")
        print(f"Reasons: {quality_score.reasons[:2]}")  # Show first 2 reasons
        print(f"Recommendation: {recommendation['reason']}")


if __name__ == '__main__':
    test_quality_analyzer()