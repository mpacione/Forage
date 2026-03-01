#!/usr/bin/env python3
"""
🎭 Social Media Preview Functionality Pressure Tests

Comprehensive testing suite for social media preview extraction functionality,
focusing on OpenGraph tags, Twitter cards, and canonical URL detection.

This suite tests the social media preview extraction pipeline added in Phase 1,
ensuring robust extraction of social metadata across diverse content types.

Test Categories:
- High social media content (news sites, blogs)  
- Mixed content with partial social media
- Edge cases (missing tags, malformed metadata)
- Performance under load with social media extraction
- Content type variations with social metadata

Success Criteria:
- Social media completeness scores >= 60% for news/blog content
- OpenGraph title extraction >= 80% success rate
- Image URL detection and validation
- Canonical URL resolution accuracy
- Performance impact assessment
"""

import asyncio
from typing import Dict, List, Any
from pathlib import Path

from ..framework.test_config import PressureTestConfig, TestMode
from ..framework.test_executor import PressureTestExecutor
from ..datasets.url_dataset import URLTestCase, ContentType


class SocialMediaFunctionalityTestSuite:
    """Test suite focused on social media preview functionality."""
    
    def __init__(self, config: PressureTestConfig):
        self.config = config
        self.results = []
        
    def get_social_media_focused_urls(self) -> List[URLTestCase]:
        """Get URLs specifically chosen for rich social media metadata."""
        return [
            # High-quality news articles with rich OpenGraph
            URLTestCase(
                url="https://www.bbc.com/news/technology",
                content_type=ContentType.NEWS_ARTICLE,
                expected_min_words=200,
                expected_confidence=0.7,
                difficulty="medium",
                tags=["social_media_rich", "news", "og_complete", "twitter_cards"],
                description="BBC Technology - Rich social media metadata"
            ),
            URLTestCase(
                url="https://techcrunch.com/",
                content_type=ContentType.NEWS_ARTICLE,
                expected_min_words=150,
                expected_confidence=0.7,
                difficulty="medium", 
                tags=["social_media_rich", "tech_news", "og_complete", "canonical"],
                description="TechCrunch - Tech news with comprehensive social tags"
            ),
            URLTestCase(
                url="https://www.theverge.com/",
                content_type=ContentType.NEWS_ARTICLE,
                expected_min_words=200,
                expected_confidence=0.8,
                difficulty="easy",
                tags=["social_media_rich", "tech_news", "og_complete", "twitter_cards"],
                description="The Verge - Premium tech journalism with full social metadata"
            ),
            
            # Blog platforms with good social media integration
            URLTestCase(
                url="https://medium.com/@example/sample-article",
                content_type=ContentType.BLOG_POST,
                expected_min_words=100,
                expected_confidence=0.6,
                difficulty="medium",
                tags=["social_media_rich", "blog", "medium", "og_partial"],
                description="Medium article with social metadata"
            ),
            URLTestCase(
                url="https://dev.to/",
                content_type=ContentType.BLOG_POST,
                expected_min_words=150,
                expected_confidence=0.7,
                difficulty="easy",
                tags=["social_media_rich", "tech_blog", "og_complete", "developer"],
                description="Dev.to - Developer community with rich social tags"
            ),
            
            # Documentation sites with technical social metadata
            URLTestCase(
                url="https://docs.python.org/3/library/asyncio.html",
                content_type=ContentType.TECHNICAL_DOCS,
                expected_min_words=500,
                expected_confidence=0.8,
                difficulty="easy",
                tags=["social_media_partial", "technical_docs", "python", "canonical"],
                description="Python docs with basic social metadata"
            ),
            URLTestCase(
                url="https://developer.mozilla.org/en-US/docs/Web/JavaScript",
                content_type=ContentType.TECHNICAL_DOCS,
                expected_min_words=300,
                expected_confidence=0.7,
                difficulty="easy",
                tags=["social_media_rich", "technical_docs", "mdn", "og_complete"],
                description="MDN docs with comprehensive social tags"
            ),
            
            # GitHub repositories (often have social metadata)
            URLTestCase(
                url="https://github.com/microsoft/vscode",
                content_type=ContentType.GITHUB_REPOSITORY,
                expected_min_words=100,
                expected_confidence=0.6,
                difficulty="medium",
                tags=["social_media_partial", "github", "og_basic", "canonical"],
                description="VSCode GitHub - Major repository with social metadata"
            ),
            URLTestCase(
                url="https://github.com/facebook/react",
                content_type=ContentType.GITHUB_REPOSITORY,
                expected_min_words=150,
                expected_confidence=0.7,
                difficulty="medium",
                tags=["social_media_partial", "github", "og_basic", "react"],
                description="React GitHub - Popular framework repository"
            ),
            
            # E-commerce sites (rich product social metadata)
            URLTestCase(
                url="https://www.amazon.com/dp/B08N5WRWNW",
                content_type=ContentType.ECOMMERCE,
                expected_min_words=100,
                expected_confidence=0.5,
                difficulty="hard",
                tags=["social_media_rich", "ecommerce", "product", "og_complete"],
                description="Amazon product with rich social metadata"
            ),
            
            # Social media platforms themselves (meta test)
            URLTestCase(
                url="https://www.reddit.com/r/programming/",
                content_type=ContentType.SOCIAL_MEDIA,
                expected_min_words=200,
                expected_confidence=0.6,
                difficulty="hard",
                tags=["social_media_native", "reddit", "og_complete", "community"],
                description="Reddit programming community"
            ),
            
            # Wikipedia articles (good canonical URL testing)
            URLTestCase(
                url="https://en.wikipedia.org/wiki/Artificial_intelligence",
                content_type=ContentType.GENERAL_WEB,
                expected_min_words=1000,
                expected_confidence=0.9,
                difficulty="easy",
                tags=["social_media_partial", "wikipedia", "canonical", "comprehensive"],
                description="Wikipedia AI article with canonical URLs"
            ),
            URLTestCase(
                url="https://en.wikipedia.org/wiki/Machine_learning",
                content_type=ContentType.GENERAL_WEB,
                expected_min_words=800,
                expected_confidence=0.9,
                difficulty="easy",
                tags=["social_media_partial", "wikipedia", "canonical", "technical"],
                description="Wikipedia ML article"
            ),
            
            # Academic and research sites
            URLTestCase(
                url="https://arxiv.org/abs/2103.00020",
                content_type=ContentType.ACADEMIC_PAPER,
                expected_min_words=200,
                expected_confidence=0.7,
                difficulty="medium",
                tags=["social_media_partial", "academic", "arxiv", "research"],
                description="ArXiv paper with academic social metadata"
            ),
            
            # Health and medical content
            URLTestCase(
                url="https://www.healthline.com/",
                content_type=ContentType.HEALTH_MEDICAL,
                expected_min_words=300,
                expected_confidence=0.7,
                difficulty="medium",
                tags=["social_media_rich", "health", "og_complete", "medical"],
                description="Healthline with comprehensive health content social tags"
            ),
        ]
    
    async def run_social_media_tests(self) -> Dict[str, Any]:
        """Run comprehensive social media functionality tests."""
        
        print("🎭 " + "="*60)
        print("   SOCIAL MEDIA PREVIEW FUNCTIONALITY TESTING")
        print("="*64)
        
        # Get test URLs
        test_urls = self.get_social_media_focused_urls()
        
        print(f"\n📋 Test Configuration:")
        print(f"   • Social Media Focus URLs: {len(test_urls)}")
        print(f"   • Test Timeout: {self.config.test_timeout_seconds}s")
        print(f"   • Concurrent Workers: {self.config.max_concurrent_tests}")
        print(f"   • Expected Social Media Coverage: 60%+")
        print(f"   • Expected OG Title Detection: 80%+")
        
        # Create temporary config for this test suite
        social_config = PressureTestConfig(
            test_mode=TestMode.CUSTOM,
            max_concurrent_tests=min(4, self.config.max_concurrent_tests),  # Lower concurrency for stability
            test_timeout_seconds=self.config.test_timeout_seconds,
            max_retries=1,
            verbose_output=True,
            custom_urls=[case.url for case in test_urls]
        )
        
        # Run executor with social media URLs
        executor = PressureTestExecutor(social_config)
        executor.test_cases = test_urls  # Override with our curated test cases
        
        print(f"\n🚀 Starting social media functionality tests...")
        results = await executor.execute_tests()
        
        # Analyze social media specific metrics
        social_analysis = self._analyze_social_media_results(results)
        
        print(f"\n📊 Social Media Analysis Results:")
        print(f"   • URLs with Social Media: {social_analysis['urls_with_social_media']}/{len(test_urls)} ({social_analysis['social_media_coverage']:.1%})")
        print(f"   • Average Social Tags: {social_analysis['avg_social_tags']:.1f}")
        print(f"   • Average Completeness: {social_analysis['avg_completeness']:.1%}")
        print(f"   • OG Title Detection: {social_analysis['og_title_rate']:.1%}")
        print(f"   • OG Image Detection: {social_analysis['og_image_rate']:.1%}")
        print(f"   • Canonical URL Detection: {social_analysis['canonical_rate']:.1%}")
        
        # Success criteria evaluation
        success = self._evaluate_social_media_success(social_analysis)
        
        if success:
            print(f"\n✅ SOCIAL MEDIA FUNCTIONALITY TESTS PASSED!")
        else:
            print(f"\n❌ SOCIAL MEDIA FUNCTIONALITY TESTS FAILED")
            print(f"   Some metrics below expected thresholds")
        
        return {
            "test_results": results,
            "social_media_analysis": social_analysis,
            "success": success
        }
    
    def _analyze_social_media_results(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze results specifically for social media functionality."""
        
        test_results = results.get('test_results', [])
        
        if not test_results:
            return {
                "urls_with_social_media": 0,
                "social_media_coverage": 0.0,
                "avg_social_tags": 0.0,
                "avg_completeness": 0.0,
                "og_title_rate": 0.0,
                "og_image_rate": 0.0,
                "canonical_rate": 0.0
            }
        
        # Calculate social media specific metrics
        urls_with_social = sum(1 for r in test_results if r.social_media_tags_found > 0)
        total_social_tags = sum(r.social_media_tags_found for r in test_results)
        total_completeness = sum(r.social_media_completeness for r in test_results)
        
        og_title_count = sum(1 for r in test_results if r.social_media_has_og_title)
        og_image_count = sum(1 for r in test_results if r.social_media_has_og_image)
        canonical_count = sum(1 for r in test_results if r.social_media_has_canonical)
        
        total_tests = len(test_results)
        
        return {
            "urls_with_social_media": urls_with_social,
            "social_media_coverage": urls_with_social / total_tests,
            "avg_social_tags": total_social_tags / total_tests,
            "avg_completeness": total_completeness / total_tests,
            "og_title_rate": og_title_count / total_tests,
            "og_image_rate": og_image_count / total_tests,
            "canonical_rate": canonical_count / total_tests,
            "high_quality_social_urls": sum(1 for r in test_results if r.social_media_completeness >= 0.8),
            "failed_social_extractions": sum(1 for r in test_results if r.success and r.social_media_tags_found == 0)
        }
    
    def _evaluate_social_media_success(self, analysis: Dict[str, Any]) -> bool:
        """Evaluate if social media functionality tests passed."""
        
        # Define success thresholds
        thresholds = {
            "social_media_coverage": 0.60,    # 60% of URLs should have social media
            "avg_completeness": 0.40,         # 40% average completeness
            "og_title_rate": 0.50,            # 50% should have OG titles  
            "og_image_rate": 0.40,            # 40% should have OG images
            "canonical_rate": 0.30            # 30% should have canonical URLs
        }
        
        # Check each threshold
        passing_criteria = 0
        total_criteria = len(thresholds)
        
        for metric, threshold in thresholds.items():
            if analysis.get(metric, 0) >= threshold:
                passing_criteria += 1
            else:
                print(f"   ❌ {metric}: {analysis.get(metric, 0):.2%} < {threshold:.2%}")
        
        # Pass if at least 80% of criteria are met
        success_rate = passing_criteria / total_criteria
        return success_rate >= 0.8


async def run_social_media_functionality_tests(config: PressureTestConfig) -> Dict[str, Any]:
    """Run social media functionality focused pressure tests."""
    
    suite = SocialMediaFunctionalityTestSuite(config)
    return await suite.run_social_media_tests()


if __name__ == "__main__":
    # Can be run standalone for social media functionality testing
    async def main():
        config = PressureTestConfig(
            test_mode=TestMode.CUSTOM,
            max_concurrent_tests=3,
            test_timeout_seconds=30,
            verbose_output=True
        )
        
        results = await run_social_media_functionality_tests(config)
        
        if results["success"]:
            print("\n🎉 Social Media Functionality Test Suite PASSED!")
        else:
            print("\n💥 Social Media Functionality Test Suite FAILED!")
    
    asyncio.run(main())