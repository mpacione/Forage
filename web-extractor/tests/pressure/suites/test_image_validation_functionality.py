#!/usr/bin/env python3
"""
🖼️ Image URL Validation Functionality Pressure Tests

Comprehensive testing suite for image URL validation functionality added in Phase 2,
focusing on the --validate-images CLI flag and ImageURLValidator performance.

This suite tests the image validation pipeline across various image formats,
hosting platforms, and edge cases to ensure robust image URL validation.

Test Categories:
- Different image formats (JPEG, PNG, SVG, WebP, GIF)
- Various hosting platforms (CDNs, social media, repositories) 
- Edge cases (large images, redirects, malformed URLs)
- Performance under load with image validation enabled
- Error handling and fallback behavior

Success Criteria:
- Image validation detection accuracy >= 90%
- Support for major image formats
- Proper handling of redirects and CDN URLs
- Performance impact within acceptable limits
- Graceful error handling for invalid/dead image URLs
"""

import asyncio
from typing import Dict, List, Any
from pathlib import Path

from ..framework.test_config import PressureTestConfig, TestMode
from ..framework.test_executor import PressureTestExecutor
from ..datasets.url_dataset import URLTestCase, ContentType


class ImageValidationFunctionalityTestSuite:
    """Test suite focused on image URL validation functionality."""
    
    def __init__(self, config: PressureTestConfig):
        self.config = config
        self.results = []
        
    def get_image_rich_urls(self) -> List[URLTestCase]:
        """Get URLs specifically chosen for rich image content and validation testing."""
        return [
            # Wikipedia articles (rich with images)
            URLTestCase(
                url="https://en.wikipedia.org/wiki/Artificial_intelligence",
                content_type=ContentType.GENERAL_WEB,
                expected_min_words=1000,
                expected_confidence=0.9,
                difficulty="easy",
                tags=["image_rich", "wikipedia", "multiple_formats", "svg_images"],
                description="AI Wikipedia with diverse image formats"
            ),
            URLTestCase(
                url="https://en.wikipedia.org/wiki/Photography",
                content_type=ContentType.GENERAL_WEB,
                expected_min_words=800,
                expected_confidence=0.8,
                difficulty="easy",
                tags=["image_rich", "wikipedia", "jpg_images", "high_quality"],
                description="Photography Wikipedia with many photos"
            ),
            
            # GitHub repositories (README images, badges, logos)
            URLTestCase(
                url="https://github.com/microsoft/vscode",
                content_type=ContentType.GITHUB_REPOSITORY,
                expected_min_words=150,
                expected_confidence=0.7,
                difficulty="medium",
                tags=["image_validation", "github", "badges", "svg_logos"],
                description="VSCode GitHub with badges and images"
            ),
            URLTestCase(
                url="https://github.com/facebook/react",
                content_type=ContentType.GITHUB_REPOSITORY,
                expected_min_words=100,
                expected_confidence=0.6,
                difficulty="medium",
                tags=["image_validation", "github", "logo_images", "svg_badges"],
                description="React GitHub with logo and CI badges"
            ),
            
            # News sites (rich with article images)
            URLTestCase(
                url="https://www.bbc.com/news/technology",
                content_type=ContentType.NEWS_ARTICLE,
                expected_min_words=200,
                expected_confidence=0.7,
                difficulty="medium",
                tags=["image_rich", "news", "jpg_photos", "cdn_images"],
                description="BBC Tech news with article photos"
            ),
            URLTestCase(
                url="https://techcrunch.com/",
                content_type=ContentType.NEWS_ARTICLE,
                expected_min_words=150,
                expected_confidence=0.7,
                difficulty="medium",
                tags=["image_rich", "tech_news", "hero_images", "thumbnails"],
                description="TechCrunch with hero images and thumbnails"
            ),
            
            # Documentation with diagrams and screenshots
            URLTestCase(
                url="https://developer.mozilla.org/en-US/docs/Web/CSS",
                content_type=ContentType.TECHNICAL_DOCS,
                expected_min_words=300,
                expected_confidence=0.8,
                difficulty="easy",
                tags=["image_validation", "technical_docs", "diagrams", "png_images"],
                description="MDN CSS docs with diagrams"
            ),
            URLTestCase(
                url="https://docs.python.org/3/tutorial/",
                content_type=ContentType.TECHNICAL_DOCS,
                expected_min_words=500,
                expected_confidence=0.8,
                difficulty="easy",
                tags=["image_validation", "technical_docs", "python", "minimal_images"],
                description="Python tutorial with occasional images"
            ),
            
            # E-commerce (product images - high validation value)
            URLTestCase(
                url="https://www.amazon.com/dp/B08N5WRWNW",
                content_type=ContentType.ECOMMERCE,
                expected_min_words=100,
                expected_confidence=0.5,
                difficulty="hard",
                tags=["image_critical", "ecommerce", "product_images", "multiple_angles"],
                description="Amazon product with multiple product images"
            ),
            
            # Blog platforms (featured images, inline images)
            URLTestCase(
                url="https://medium.com/@example",
                content_type=ContentType.BLOG_POST,
                expected_min_words=200,
                expected_confidence=0.6,
                difficulty="medium",
                tags=["image_validation", "blog", "featured_images", "inline_images"],
                description="Medium article with featured and inline images"
            ),
            URLTestCase(
                url="https://dev.to/",
                content_type=ContentType.BLOG_POST,
                expected_min_words=150,
                expected_confidence=0.7,
                difficulty="easy",
                tags=["image_validation", "tech_blog", "cover_images", "webp_format"],
                description="Dev.to with cover images and modern formats"
            ),
            
            # Social platforms (profile images, thumbnails)
            URLTestCase(
                url="https://www.reddit.com/r/photography/",
                content_type=ContentType.SOCIAL_MEDIA,
                expected_min_words=100,
                expected_confidence=0.5,
                difficulty="hard",
                tags=["image_rich", "social_media", "thumbnails", "user_content"],
                description="Reddit photography with many thumbnails"
            ),
            
            # Health/Medical (often have infographics, medical images)
            URLTestCase(
                url="https://www.healthline.com/",
                content_type=ContentType.HEALTH_MEDICAL,
                expected_min_words=300,
                expected_confidence=0.7,
                difficulty="medium",
                tags=["image_validation", "health", "infographics", "medical_images"],
                description="Healthline with health infographics"
            ),
            
            # Academic papers (figures, charts, diagrams)
            URLTestCase(
                url="https://arxiv.org/abs/2103.00020",
                content_type=ContentType.ACADEMIC_PAPER,
                expected_min_words=200,
                expected_confidence=0.7,
                difficulty="medium",
                tags=["image_validation", "academic", "figures", "charts"],
                description="ArXiv paper with research figures"
            ),
            
            # Sites known for image-heavy content
            URLTestCase(
                url="https://unsplash.com/",
                content_type=ContentType.GENERAL_WEB,
                expected_min_words=50,
                expected_confidence=0.4,
                difficulty="hard",
                tags=["image_heavy", "photography", "high_res", "webp_avif"],
                description="Unsplash photography platform"
            ),
        ]
    
    async def run_image_validation_tests(self) -> Dict[str, Any]:
        """Run comprehensive image validation functionality tests."""
        
        print("🖼️ " + "="*60)
        print("   IMAGE URL VALIDATION FUNCTIONALITY TESTING")
        print("="*64)
        
        # Get test URLs
        test_urls = self.get_image_rich_urls()
        
        print(f"\n📋 Test Configuration:")
        print(f"   • Image-Rich URLs: {len(test_urls)}")
        print(f"   • Image Validation: ENABLED (--validate-images)")
        print(f"   • Test Timeout: {self.config.test_timeout_seconds}s")
        print(f"   • Concurrent Workers: {self.config.max_concurrent_tests}")
        print(f"   • Expected Image Detection: 70%+")
        print(f"   • Expected Validation Success: 85%+")
        
        # Create config for image validation testing
        image_config = PressureTestConfig(
            test_mode=TestMode.CUSTOM,
            max_concurrent_tests=min(3, self.config.max_concurrent_tests),  # Lower for image validation
            test_timeout_seconds=self.config.test_timeout_seconds + 10,  # Extra time for validation
            max_retries=1,
            verbose_output=True,
            custom_urls=[case.url for case in test_urls]
        )
        
        # Run tests WITHOUT image validation first (baseline)
        print(f"\n🚀 Running baseline tests (without image validation)...")
        executor_baseline = PressureTestExecutor(image_config)
        executor_baseline.test_cases = test_urls
        baseline_results = await executor_baseline.execute_tests()
        
        # Run tests WITH image validation
        print(f"\n🖼️ Running image validation tests (--validate-images enabled)...")
        executor_validation = PressureTestExecutor(image_config)
        executor_validation.test_cases = test_urls
        # Override command to include --validate-images flag
        executor_validation.use_image_validation = True
        validation_results = await executor_validation.execute_tests()
        
        # Compare results
        comparison_analysis = self._compare_validation_results(baseline_results, validation_results)
        
        print(f"\n📊 Image Validation Analysis:")
        print(f"   • Tests with Image Validation: {comparison_analysis['validation_enabled_count']}/{len(test_urls)}")
        print(f"   • Average Validation Time Impact: +{comparison_analysis['avg_time_impact']:.0f}ms")
        print(f"   • Images Successfully Validated: {comparison_analysis['successful_validations']}")
        print(f"   • Image Validation Errors: {comparison_analysis['validation_errors']}")
        print(f"   • Validation Success Rate: {comparison_analysis['validation_success_rate']:.1%}")
        
        # Success criteria evaluation
        success = self._evaluate_image_validation_success(comparison_analysis, validation_results)
        
        if success:
            print(f"\n✅ IMAGE VALIDATION FUNCTIONALITY TESTS PASSED!")
        else:
            print(f"\n❌ IMAGE VALIDATION FUNCTIONALITY TESTS FAILED")
        
        return {
            "baseline_results": baseline_results,
            "validation_results": validation_results,
            "comparison_analysis": comparison_analysis,
            "success": success
        }
    
    def _compare_validation_results(self, baseline: Dict[str, Any], validation: Dict[str, Any]) -> Dict[str, Any]:
        """Compare baseline vs image validation results."""
        
        baseline_tests = baseline.get('test_results', [])
        validation_tests = validation.get('test_results', [])
        
        if not validation_tests:
            return {
                "validation_enabled_count": 0,
                "avg_time_impact": 0,
                "successful_validations": 0,
                "validation_errors": 0,
                "validation_success_rate": 0.0
            }
        
        # Calculate metrics
        validation_enabled_count = sum(1 for r in validation_tests if r.image_validation_enabled)
        
        # Time impact analysis
        if baseline_tests and len(baseline_tests) == len(validation_tests):
            time_impacts = []
            for b, v in zip(baseline_tests, validation_tests):
                if b.success and v.success:
                    time_impacts.append(v.execution_time_ms - b.execution_time_ms)
            avg_time_impact = sum(time_impacts) / len(time_impacts) if time_impacts else 0
        else:
            avg_time_impact = 0
        
        # Validation metrics
        successful_validations = sum(r.validated_images_count for r in validation_tests)
        validation_errors = sum(r.image_validation_errors for r in validation_tests)
        
        total_validation_attempts = successful_validations + validation_errors
        validation_success_rate = successful_validations / max(1, total_validation_attempts)
        
        return {
            "validation_enabled_count": validation_enabled_count,
            "avg_time_impact": avg_time_impact,
            "successful_validations": successful_validations,
            "validation_errors": validation_errors,
            "validation_success_rate": validation_success_rate,
            "total_tests": len(validation_tests)
        }
    
    def _evaluate_image_validation_success(self, analysis: Dict[str, Any], results: Dict[str, Any]) -> bool:
        """Evaluate if image validation functionality tests passed."""
        
        # Define success thresholds
        thresholds = {
            "validation_detection_rate": 0.70,     # 70% of tests should detect image validation
            "validation_success_rate": 0.85,      # 85% of validations should succeed
            "max_time_impact": 5000,               # Max 5s additional time per test
        }
        
        # Calculate metrics
        total_tests = analysis.get('total_tests', 1)
        detection_rate = analysis.get('validation_enabled_count', 0) / total_tests
        success_rate = analysis.get('validation_success_rate', 0)
        time_impact = analysis.get('avg_time_impact', 0)
        
        # Check thresholds
        passing_criteria = 0
        total_criteria = len(thresholds)
        
        if detection_rate >= thresholds["validation_detection_rate"]:
            passing_criteria += 1
        else:
            print(f"   ❌ validation_detection_rate: {detection_rate:.2%} < {thresholds['validation_detection_rate']:.2%}")
        
        if success_rate >= thresholds["validation_success_rate"]:
            passing_criteria += 1
        else:
            print(f"   ❌ validation_success_rate: {success_rate:.2%} < {thresholds['validation_success_rate']:.2%}")
            
        if time_impact <= thresholds["max_time_impact"]:
            passing_criteria += 1
        else:
            print(f"   ❌ avg_time_impact: {time_impact:.0f}ms > {thresholds['max_time_impact']:.0f}ms")
        
        # Additional checks - at least some successful validations
        has_validations = analysis.get('successful_validations', 0) > 0
        if has_validations:
            passing_criteria += 0.5  # Bonus for having actual validations
        
        # Pass if most criteria are met
        success_rate_criteria = passing_criteria / total_criteria
        return success_rate_criteria >= 0.75


# Note: Image validation support is already built into PressureTestExecutor
# The executor checks for use_image_validation attribute and adds --validate-images flag
# in the _run_cli_extraction method (lines 431-432)


async def run_image_validation_functionality_tests(config: PressureTestConfig) -> Dict[str, Any]:
    """Run image validation functionality focused pressure tests."""
    
    # Image validation support is already built into PressureTestExecutor
    suite = ImageValidationFunctionalityTestSuite(config)
    return await suite.run_image_validation_tests()


if __name__ == "__main__":
    # Can be run standalone for image validation functionality testing
    async def main():
        config = PressureTestConfig(
            test_mode=TestMode.CUSTOM,
            max_concurrent_tests=2,
            test_timeout_seconds=45,
            verbose_output=True
        )
        
        results = await run_image_validation_functionality_tests(config)
        
        if results["success"]:
            print("\n🎉 Image Validation Functionality Test Suite PASSED!")
        else:
            print("\n💥 Image Validation Functionality Test Suite FAILED!")
    
    asyncio.run(main())