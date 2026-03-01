#!/usr/bin/env python3
"""
🚀 Web Extractor Ultra-Pressure Testing Suite

A comprehensive testing framework that puts the web-extractor CLI through
extreme scenarios to ensure bulletproof, battle-tested performance.

This script orchestrates 1000+ real-world URL tests across:
- 15+ content types with specialized extraction
- Chaos engineering scenarios (network failures, edge cases) 
- Performance and concurrency stress testing
- CLI robustness and error handling
- Quality validation across diverse content

Usage:
    python run_pressure_tests.py [mode] [options]
    
Modes:
    smoke         - Quick validation (~150 URLs, 5 minutes)
    standard      - Comprehensive testing (~500 URLs, 20 minutes) 
    full          - Ultimate pressure test (~1000+ URLs, 60+ minutes)
    chaos         - Chaos engineering only (~200 URLs, 15 minutes)
    content       - Content type focus testing
    social-media  - Social media preview functionality testing
    image-validation - Image URL validation functionality testing
    functionality - Combined social media + image validation testing
    
Examples:
    python run_pressure_tests.py smoke
    python run_pressure_tests.py full --concurrent 8 --timeout 120
    python run_pressure_tests.py chaos --report html
    python run_pressure_tests.py content --types news_article,ecommerce
"""

import asyncio
import sys
import argparse
import time
from pathlib import Path
from typing import List, Optional

# Add the project root to the path so we can import our modules
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from tests.pressure.framework.test_executor import PressureTestExecutor
from tests.pressure.framework.test_config import PressureTestConfig, TestMode, ReportFormat


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="🎯 Web Extractor Ultra-Pressure Testing Suite",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s smoke                           # Quick smoke test
  %(prog)s standard                        # Standard comprehensive test  
  %(prog)s full --concurrent 12            # Full test with 12 workers
  %(prog)s chaos --timeout 60              # Chaos engineering tests
  %(prog)s content --types news,ecommerce  # Focus on specific content types
  %(prog)s full --api-key --report html    # Full test with BrightData API
        """
    )
    
    parser.add_argument(
        "mode",
        choices=["smoke", "standard", "full", "chaos", "content", "social-media", "image-validation", "functionality", "custom"],
        help="Test execution mode"
    )
    
    parser.add_argument(
        "--concurrent", "-c",
        type=int,
        default=None,
        help="Number of concurrent test workers"
    )
    
    parser.add_argument(
        "--timeout", "-t",
        type=int,
        default=None,
        help="Test timeout in seconds"
    )
    
    parser.add_argument(
        "--retries", "-r",
        type=int,
        default=None,
        help="Maximum retry attempts for failed tests"
    )
    
    parser.add_argument(
        "--types",
        type=str,
        help="Comma-separated content types to test (for content mode)"
    )
    
    parser.add_argument(
        "--tags",
        type=str,
        help="Comma-separated tags to include in testing"
    )
    
    parser.add_argument(
        "--exclude-tags",
        type=str,
        help="Comma-separated tags to exclude from testing"
    )
    
    parser.add_argument(
        "--difficulty",
        choices=["easy", "medium", "hard", "chaos"],
        help="Include only specific difficulty level"
    )
    
    parser.add_argument(
        "--exclude-difficulty",
        choices=["easy", "medium", "hard", "chaos"],
        help="Exclude specific difficulty level"
    )
    
    parser.add_argument(
        "--api-key",
        action="store_true",
        help="Use BrightData API key if available"
    )
    
    parser.add_argument(
        "--report",
        choices=["console", "json", "html", "markdown", "all"],
        default="console",
        help="Report format (default: console)"
    )
    
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("tests/pressure/reports"),
        help="Output directory for reports"
    )
    
    parser.add_argument(
        "--url-file",
        type=Path,
        help="File containing custom URLs to test (one per line)"
    )
    
    parser.add_argument(
        "--urls",
        nargs="+",
        help="Custom URLs to test"
    )
    
    parser.add_argument(
        "--no-monitor",
        action="store_true",
        help="Disable resource monitoring"
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose output"
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be tested without running"
    )
    
    return parser.parse_args()


def create_config_from_args(args) -> PressureTestConfig:
    """Create test configuration from command line arguments."""
    
    # Start with base config for the selected mode
    if args.mode == "smoke":
        config = PressureTestConfig.smoke_test()
    elif args.mode == "full":
        config = PressureTestConfig.full_pressure_test()
    elif args.mode == "chaos":
        config = PressureTestConfig.chaos_engineering()
    elif args.mode == "content":
        content_types = args.types.split(",") if args.types else ["news_article", "ecommerce"]
        config = PressureTestConfig.content_type_focus(content_types)
    elif args.mode == "social-media":
        config = PressureTestConfig(
            test_mode=TestMode.CUSTOM,
            max_concurrent_tests=4,
            test_timeout_seconds=30,
            verbose_output=True
        )
        config.mode_name = "social-media"
    elif args.mode == "image-validation":
        config = PressureTestConfig(
            test_mode=TestMode.CUSTOM,
            max_concurrent_tests=3,
            test_timeout_seconds=45,
            verbose_output=True
        )
        config.mode_name = "image-validation"
    elif args.mode == "functionality":
        config = PressureTestConfig(
            test_mode=TestMode.CUSTOM,
            max_concurrent_tests=3,
            test_timeout_seconds=60,
            verbose_output=True
        )
        config.mode_name = "functionality"
    elif args.mode == "custom":
        config = PressureTestConfig(test_mode=TestMode.CUSTOM)
    else:  # standard
        config = PressureTestConfig()
    
    # Apply command line overrides
    if args.concurrent:
        config.max_concurrent_tests = args.concurrent
    
    if args.timeout:
        config.test_timeout_seconds = args.timeout
    
    if args.retries is not None:
        config.max_retries = args.retries
        config.retry_failed_tests = args.retries > 0
    
    if args.types and args.mode != "content":
        config.include_content_types = set(args.types.split(","))
    
    if args.tags:
        config.include_tags = set(args.tags.split(","))
    
    if args.exclude_tags:
        config.exclude_tags = set(args.exclude_tags.split(","))
    
    if args.difficulty:
        config.include_difficulties = {args.difficulty}
    
    if args.exclude_difficulty:
        config.exclude_difficulties = {args.exclude_difficulty}
    
    if args.api_key:
        config.use_api_key = True
    
    # Set report formats
    if args.report == "all":
        config.report_formats = [ReportFormat.CONSOLE, ReportFormat.JSON, ReportFormat.HTML, ReportFormat.MARKDOWN]
    elif args.report == "console":
        config.report_formats = [ReportFormat.CONSOLE]
    elif args.report == "json":
        config.report_formats = [ReportFormat.CONSOLE, ReportFormat.JSON]
    elif args.report == "html":
        config.report_formats = [ReportFormat.CONSOLE, ReportFormat.HTML]
    elif args.report == "markdown":
        config.report_formats = [ReportFormat.CONSOLE, ReportFormat.MARKDOWN]
    
    config.report_output_dir = args.output_dir
    
    # Custom URLs
    if args.urls:
        config.custom_urls.extend(args.urls)
    
    if args.url_file:
        config.url_file_path = args.url_file
    
    # Monitoring settings
    if args.no_monitor:
        config.monitor_memory_usage = False
        config.monitor_cpu_usage = False
        config.monitor_network_usage = False
    
    config.verbose_output = args.verbose
    
    # Enable verbose output for standard and full tests by default if not explicitly set
    if config.test_mode in [TestMode.STANDARD, TestMode.FULL] and not args.verbose:
        config.verbose_output = True
    
    return config


def print_test_plan(config: PressureTestConfig):
    """Print the test execution plan."""
    print("🎯 " + "="*60)
    print("   WEB EXTRACTOR ULTRA-PRESSURE TESTING SUITE")
    print("="*64)
    
    print(f"\n📋 TEST CONFIGURATION:")
    print(f"   • Mode: {config.test_mode.value.upper()}")
    print(f"   • Concurrent Workers: {config.max_concurrent_tests}")
    print(f"   • Test Timeout: {config.test_timeout_seconds}s")
    print(f"   • Max Retries: {config.max_retries}")
    print(f"   • BrightData API: {'Yes' if config.use_api_key else 'No'}")
    print(f"   • Resource Monitoring: {'Yes' if config.monitor_memory_usage else 'No'}")
    
    if config.include_content_types:
        print(f"   • Content Types: {', '.join(config.include_content_types)}")
    
    if config.include_difficulties:
        print(f"   • Difficulties: {', '.join(config.include_difficulties)}")
    elif config.exclude_difficulties:
        print(f"   • Exclude Difficulties: {', '.join(config.exclude_difficulties)}")
    
    if config.include_tags:
        print(f"   • Include Tags: {', '.join(list(config.include_tags)[:5])}{'...' if len(config.include_tags) > 5 else ''}")
    
    if config.custom_urls:
        print(f"   • Custom URLs: {len(config.custom_urls)}")
    
    print(f"   • Report Formats: {', '.join(f.value for f in config.report_formats)}")
    print(f"   • Report Output: {config.report_output_dir}")
    
    # Estimate test scope
    from tests.pressure.datasets.url_dataset import URLDataset
    from tests.pressure.datasets.extended_url_dataset import ExtendedURLDataset
    from tests.pressure.datasets.chaos_url_dataset import ChaosURLDataset
    
    if config.test_mode == TestMode.SMOKE:
        estimated_tests = 150
    elif config.test_mode == TestMode.STANDARD:
        estimated_tests = 750
    elif config.test_mode == TestMode.FULL:
        estimated_tests = 1200 + 29  # Traditional pressure testing + functionality tests
    elif config.test_mode == TestMode.CHAOS:
        estimated_tests = 200
    else:
        estimated_tests = len(config.custom_urls) if config.custom_urls else 100
    
    estimated_time_minutes = estimated_tests * config.test_timeout_seconds / config.max_concurrent_tests / 60 * 0.3  # Rough estimate
    
    print(f"\n⏱️  ESTIMATED SCOPE:")
    print(f"   • Approximate Tests: ~{estimated_tests}")
    print(f"   • Estimated Duration: ~{estimated_time_minutes:.0f} minutes")
    print(f"   • Expected Success Rate: {_get_expected_success_rate(config)}")
    
    print(f"\n🎯 TESTING OBJECTIVES:")
    if config.test_mode == TestMode.SMOKE:
        print("   • Quick validation of core functionality")
        print("   • Verify major content types work")
        print("   • Ensure no critical regressions")
    elif config.test_mode == TestMode.STANDARD:
        print("   • Comprehensive content type coverage")
        print("   • Quality validation across extractors")
        print("   • Performance and reliability assessment")
    elif config.test_mode == TestMode.FULL:
        print("   • Ultimate stress testing (1000+ URLs)")
        print("   • Edge case and failure mode discovery")
        print("   • Performance limits and resource usage")
        print("   • PLUS: Social media preview functionality validation")
        print("   • PLUS: Image URL validation functionality testing")
        print("   • Complete production readiness validation")
    elif config.test_mode == TestMode.CHAOS:
        print("   • System resilience under adverse conditions")
        print("   • Error handling and recovery")
        print("   • Graceful degradation testing")
    
    print("\n" + "="*64)


def _get_expected_success_rate(config: PressureTestConfig) -> str:
    """Get expected success rate based on test mode."""
    if config.test_mode == TestMode.SMOKE:
        return "80-90% (easy cases only)"
    elif config.test_mode == TestMode.STANDARD:
        return "70-85% (comprehensive)"
    elif config.test_mode == TestMode.FULL:
        return "65-80% (includes edge cases)"
    elif config.test_mode == TestMode.CHAOS:
        return "15-40% (chaos scenarios)"
    else:
        return "Varies (custom)"


async def run_pressure_tests(config: PressureTestConfig) -> bool:
    """Run the pressure testing suite and return success status."""
    
    print(f"\n🚀 Starting {config.test_mode.value} pressure testing...")
    start_time = time.time()
    
    try:
        # Check if this is a functionality test mode
        mode_name = getattr(config, 'mode_name', None)
        
        if mode_name == "social-media":
            from tests.pressure.suites.test_social_media_functionality import run_social_media_functionality_tests
            results = await run_social_media_functionality_tests(config)
            passed = results.get("success", False)
            
        elif mode_name == "image-validation":
            from tests.pressure.suites.test_image_validation_functionality import run_image_validation_functionality_tests
            results = await run_image_validation_functionality_tests(config)
            passed = results.get("success", False)
            
        elif mode_name == "functionality":
            # Run both social media and image validation tests
            from tests.pressure.suites.test_social_media_functionality import run_social_media_functionality_tests
            from tests.pressure.suites.test_image_validation_functionality import run_image_validation_functionality_tests
            
            print(f"\n🎭 Running Social Media Functionality Tests...")
            social_results = await run_social_media_functionality_tests(config)
            
            print(f"\n🖼️ Running Image Validation Functionality Tests...")  
            image_results = await run_image_validation_functionality_tests(config)
            
            # Both must pass
            passed = social_results.get("success", False) and image_results.get("success", False)
            results = {
                "social_media_results": social_results,
                "image_validation_results": image_results,
                "combined_success": passed
            }
            
        elif config.test_mode == TestMode.FULL:
            # Full mode now includes traditional pressure testing + functionality tests
            print(f"\n🚀 FULL MODE: Running comprehensive pressure testing + functionality validation...")
            
            # Run traditional pressure tests first
            print(f"\n📊 Phase 1: Traditional Pressure Testing (1000+ URLs)...")
            executor = PressureTestExecutor(config)
            pressure_results = await executor.execute_tests()
            
            # Run functionality tests
            from tests.pressure.suites.test_social_media_functionality import run_social_media_functionality_tests
            from tests.pressure.suites.test_image_validation_functionality import run_image_validation_functionality_tests
            
            print(f"\n🎭 Phase 2: Social Media Functionality Tests...")
            social_results = await run_social_media_functionality_tests(config)
            
            print(f"\n🖼️ Phase 3: Image Validation Functionality Tests...")  
            image_results = await run_image_validation_functionality_tests(config)
            
            # Determine overall success
            pressure_success_rate = pressure_results["summary"]["success_rate"]
            pressure_passed = pressure_success_rate >= 0.60  # Full mode threshold
            functionality_passed = (social_results.get("success", False) and 
                                   image_results.get("success", False))
            
            # Full mode passes if both pressure tests and functionality tests pass
            passed = pressure_passed and functionality_passed
            
            results = {
                "mode": "full_comprehensive",
                "pressure_testing": pressure_results,
                "social_media_results": social_results,
                "image_validation_results": image_results,
                "pressure_success": pressure_passed,
                "functionality_success": functionality_passed,
                "overall_success": passed,
                "summary": pressure_results["summary"]  # Keep original summary for compatibility
            }
            
        else:
            # Standard pressure testing
            executor = PressureTestExecutor(config)
            results = await executor.execute_tests()
            
            # Determine if test suite passed based on mode expectations
            success_rate = results["summary"]["success_rate"]
            
            if config.test_mode == TestMode.SMOKE:
                passed = success_rate >= 0.75
            elif config.test_mode == TestMode.STANDARD:
                passed = success_rate >= 0.65
            elif config.test_mode == TestMode.FULL:
                passed = success_rate >= 0.60
            elif config.test_mode == TestMode.CHAOS:
                passed = success_rate >= 0.10  # Very low bar for chaos
            else:
                passed = success_rate >= 0.50  # Custom mode
        
        execution_time = time.time() - start_time
        
        # Print final summary
        print(f"\n✅ Testing completed in {execution_time:.1f} seconds!")
        
        # Enhanced summary for full mode
        if isinstance(results, dict) and results.get('mode') == 'full_comprehensive':
            pressure_summary = results['pressure_testing']['summary']
            print(f"📊 Pressure Test Results: {pressure_summary['successful_tests']}/{pressure_summary['total_tests']} "
                  f"({pressure_summary['success_rate']:.1%}) success rate")
            print(f"🎭 Social Media Tests: {'✅ PASSED' if results['social_media_results'].get('success') else '❌ FAILED'}")
            print(f"🖼️ Image Validation Tests: {'✅ PASSED' if results['image_validation_results'].get('success') else '❌ FAILED'}")
            print(f"📈 Combined Success: Pressure Testing {'✅' if results['pressure_success'] else '❌'} + "
                  f"Functionality {'✅' if results['functionality_success'] else '❌'} = "
                  f"{'🎉 OVERALL SUCCESS' if passed else '❌ OVERALL FAILURE'}")
        elif hasattr(results, 'get') and results.get('summary'):
            print(f"📊 Final Results: {results['summary']['successful_tests']}/{results['summary']['total_tests']} "
                  f"({results['summary']['success_rate']:.1%}) success rate")
        
        if passed:
            print("🎉 PRESSURE TEST SUITE PASSED!")
        else:
            print(f"❌ PRESSURE TEST SUITE FAILED")
        
        return passed
        
    except KeyboardInterrupt:
        print(f"\n⚠️  Testing interrupted by user")
        return False
    except Exception as e:
        print(f"\n💥 Testing failed with error: {e}")
        if config.verbose_output:
            import traceback
            traceback.print_exc()
        return False


def show_dry_run_preview(config: PressureTestConfig):
    """Show what would be tested in dry run mode."""
    print("🔍 DRY RUN - Preview of test execution:\n")
    
    # Get URLs that would be tested
    executor = PressureTestExecutor(config)
    test_urls = executor.get_test_urls()
    
    print(f"📊 Total URLs to test: {len(test_urls)}")
    
    # Group by content type
    content_type_counts = {}
    difficulty_counts = {}
    tag_counts = {}
    
    for url_case in test_urls:
        # Content type breakdown
        ct = url_case.content_type.value
        content_type_counts[ct] = content_type_counts.get(ct, 0) + 1
        
        # Difficulty breakdown
        diff = url_case.difficulty
        difficulty_counts[diff] = difficulty_counts.get(diff, 0) + 1
        
        # Tag breakdown (sample)
        for tag in url_case.tags[:3]:  # Limit to first 3 tags
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
    
    print(f"\n📝 Content Type Breakdown:")
    for ct, count in sorted(content_type_counts.items()):
        print(f"   • {ct.replace('_', ' ').title()}: {count} URLs")
    
    print(f"\n🎯 Difficulty Breakdown:")
    for diff, count in sorted(difficulty_counts.items()):
        print(f"   • {diff.title()}: {count} URLs")
    
    print(f"\n🏷️  Popular Tags:")
    for tag, count in sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:10]:
        print(f"   • {tag}: {count} URLs")
    
    print(f"\n🌐 Sample URLs:")
    for i, url_case in enumerate(test_urls[:10], 1):
        print(f"   {i:2d}. [{url_case.content_type.value}] {url_case.url[:70]}{'...' if len(url_case.url) > 70 else ''}")
    
    if len(test_urls) > 10:
        print(f"       ... and {len(test_urls) - 10} more URLs")
    
    print(f"\n⏱️  Estimated execution time: {len(test_urls) * config.test_timeout_seconds / config.max_concurrent_tests / 60 * 0.3:.0f} minutes")


def main():
    """Main entry point."""
    args = parse_arguments()
    
    try:
        # Create configuration
        config = create_config_from_args(args)
        
        # Print test plan
        print_test_plan(config)
        
        if args.dry_run:
            show_dry_run_preview(config)
            return
        
        # Ask for confirmation for long-running tests
        if config.test_mode in [TestMode.FULL, TestMode.STANDARD] and not args.verbose:
            print(f"\n⚠️  This will run extensive testing that may take significant time.")
            response = input("Continue? [y/N]: ").strip().lower()
            if response not in ['y', 'yes']:
                print("Testing cancelled.")
                return
        
        # Run the tests
        success = asyncio.run(run_pressure_tests(config))
        
        # Exit with appropriate code
        sys.exit(0 if success else 1)
        
    except KeyboardInterrupt:
        print(f"\n⚠️  Cancelled by user")
        sys.exit(130)
    except Exception as e:
        print(f"💥 Error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()