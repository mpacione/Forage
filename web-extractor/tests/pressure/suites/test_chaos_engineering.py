"""Chaos engineering tests - validate system resilience under adverse conditions."""

import pytest
import asyncio
import random
import time
from typing import List, Dict, Any

from ..framework.test_executor import PressureTestExecutor
from ..framework.test_config import PressureTestConfig, TestMode
from ..datasets.chaos_url_dataset import ChaosURLDataset


class TestChaosEngineering:
    """Test system resilience under chaotic and adverse conditions."""
    
    @pytest.mark.asyncio
    async def test_network_failure_resilience(self):
        """Test behavior with network failures and dead URLs."""
        config = PressureTestConfig.chaos_engineering()
        config.test_timeout_seconds = 60  # Shorter timeout for dead URLs
        
        # Focus on network failure URLs
        dead_urls = ChaosURLDataset.get_network_failure_urls()
        config.custom_urls = [url.url for url in dead_urls[:10]]  # Test subset
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # We expect most of these to fail, but system should handle gracefully
        assert results["summary"]["success_rate"] <= 0.20, "Most network failure URLs should fail"
        
        # Check that failures are handled gracefully (no crashes)
        assert all(r.exit_code in [0, 1] for r in executor.results), "System should exit gracefully on network failures"
        
        # DNS validation should catch many failures quickly
        fast_failures = [r for r in executor.results if r.execution_time_ms < 5000]
        assert len(fast_failures) >= len(executor.results) * 0.5, "DNS validation should enable fast failure detection"
    
    @pytest.mark.asyncio
    async def test_http_error_handling(self):
        """Test handling of various HTTP error codes."""
        config = PressureTestConfig.chaos_engineering()
        
        # Focus on HTTP error URLs
        http_error_urls = ChaosURLDataset.get_http_error_urls()
        config.custom_urls = [url.url for url in http_error_urls[:8]]
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # System should handle HTTP errors without crashing
        assert all(r.exit_code in [0, 1] for r in executor.results), "System should handle HTTP errors gracefully"
        
        # Error messages should be informative
        failed_results = [r for r in executor.results if not r.success]
        assert all(r.error_message for r in failed_results), "Failed tests should have error messages"
        
        # Different HTTP errors should be distinguishable
        error_types = set()
        for result in failed_results:
            if result.stderr:
                # Extract HTTP status codes from errors
                if "404" in result.stderr:
                    error_types.add("404")
                elif "403" in result.stderr:
                    error_types.add("403") 
                elif "500" in result.stderr:
                    error_types.add("500")
                elif "429" in result.stderr:
                    error_types.add("429")
        
        assert len(error_types) >= 2, "Should distinguish between different HTTP error types"
    
    @pytest.mark.asyncio
    async def test_large_content_handling(self):
        """Test system behavior with very large content."""
        config = PressureTestConfig.chaos_engineering()
        config.test_timeout_seconds = 300  # Allow more time for large content
        config.memory_limit_mb = 1024  # Set memory limit
        
        # Focus on large content URLs
        large_content_urls = ChaosURLDataset.get_parsing_stress_urls()
        config.custom_urls = [url.url for url in large_content_urls[:8]]
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Some large content should succeed
        assert results["summary"]["success_rate"] >= 0.30, f"Some large content should be handleable: {results['summary']['success_rate']:.1%}"
        
        # Memory usage should be reasonable
        peak_memory = results["performance_metrics"]["peak_memory_usage_mb"]
        assert peak_memory <= 800, f"Memory usage should be controlled: {peak_memory}MB"
        
        # No memory-related crashes
        memory_errors = [r for r in executor.results if r.error_message and "memory" in r.error_message.lower()]
        assert len(memory_errors) <= len(executor.results) * 0.2, "Should not have excessive memory errors"
    
    @pytest.mark.asyncio
    async def test_unicode_and_international_content(self):
        """Test handling of Unicode and international content."""
        config = PressureTestConfig.chaos_engineering()
        
        # Focus on Unicode/international URLs
        unicode_urls = ChaosURLDataset.get_unicode_urls()
        config.custom_urls = [url.url for url in unicode_urls[:12]]
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Unicode content should generally work
        assert results["summary"]["success_rate"] >= 0.50, f"Unicode content success rate: {results['summary']['success_rate']:.1%}"
        
        # Check for encoding-related errors
        encoding_errors = [r for r in executor.results if r.error_message and any(
            term in r.error_message.lower() for term in ["encoding", "unicode", "utf", "decode"]
        )]
        assert len(encoding_errors) <= len(executor.results) * 0.3, "Should handle Unicode gracefully"
        
        # Successful extractions should have reasonable content
        successful_results = [r for r in executor.results if r.success and r.word_count > 0]
        if successful_results:
            avg_words = sum(r.word_count for r in successful_results) / len(successful_results)
            assert avg_words >= 100, "Unicode content extractions should yield substantial text"
    
    @pytest.mark.asyncio
    async def test_malformed_url_handling(self):
        """Test system behavior with malformed and edge case URLs."""
        config = PressureTestConfig.chaos_engineering()
        config.test_timeout_seconds = 45  # Shorter timeout for malformed URLs
        
        # Focus on malformed URLs
        malformed_urls = ChaosURLDataset.get_malformed_urls()
        config.custom_urls = [url.url for url in malformed_urls[:15]]
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Most malformed URLs should fail, but gracefully
        assert results["summary"]["success_rate"] <= 0.30, "Most malformed URLs should fail"
        
        # System should not crash on malformed URLs
        assert all(r.exit_code in [0, 1] for r in executor.results), "System should handle malformed URLs gracefully"
        
        # Should have appropriate error messages
        failed_results = [r for r in executor.results if not r.success]
        error_messages_exist = sum(1 for r in failed_results if r.error_message)
        assert error_messages_exist >= len(failed_results) * 0.8, "Most failures should have error messages"
    
    @pytest.mark.asyncio
    async def test_concurrent_chaos_load(self):
        """Test system behavior under concurrent chaotic load."""
        config = PressureTestConfig.chaos_engineering()
        config.max_concurrent_tests = 8  # Higher concurrency for chaos
        config.test_timeout_seconds = 120
        
        # Mix of different chaos URL types
        all_chaos_urls = ChaosURLDataset.get_all_chaos_urls()
        
        # Sample from different categories
        sample_urls = []
        sample_urls.extend(ChaosURLDataset.get_network_failure_urls()[:5])
        sample_urls.extend(ChaosURLDataset.get_http_error_urls()[:4])
        sample_urls.extend(ChaosURLDataset.get_parsing_stress_urls()[:3])
        sample_urls.extend(ChaosURLDataset.get_unicode_urls()[:4])
        sample_urls.extend(ChaosURLDataset.get_malformed_urls()[:4])
        
        config.custom_urls = [url.url for url in sample_urls]
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Under concurrent chaos, expect some failures but no crashes
        assert results["summary"]["success_rate"] <= 0.40, "Chaos testing should reveal failures"
        
        # Resource usage should be controlled even under stress
        peak_memory = results["performance_metrics"]["peak_memory_usage_mb"]
        assert peak_memory <= 1000, f"Memory usage under chaos should be controlled: {peak_memory}MB"
        
        # No test should take excessively long
        long_running_tests = [r for r in executor.results if r.execution_time_ms > config.test_timeout_seconds * 1000 * 0.9]
        assert len(long_running_tests) <= len(executor.results) * 0.2, "Most tests should complete within timeout"
    
    @pytest.mark.asyncio
    async def test_rapid_failure_recovery(self):
        """Test system recovery after rapid succession of failures."""
        config = PressureTestConfig(
            test_mode=TestMode.CHAOS,
            max_concurrent_tests=1,  # Sequential to test recovery
            test_timeout_seconds=30,
            retry_failed_tests=False  # No retries to see raw failure handling
        )
        
        # Create sequence: failures -> success -> failures -> success
        test_sequence = []
        
        # Add some failing URLs
        dead_urls = ChaosURLDataset.get_network_failure_urls()
        test_sequence.extend([url.url for url in dead_urls[:3]])
        
        # Add a working URL
        test_sequence.append("https://httpbin.org/get")
        
        # Add more failing URLs
        error_urls = ChaosURLDataset.get_http_error_urls()
        test_sequence.extend([url.url for url in error_urls[:3]])
        
        # Add another working URL
        test_sequence.append("https://httpbin.org/json")
        
        config.custom_urls = test_sequence
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Check that working URLs still work after failures
        working_url_results = [r for r in executor.results if "httpbin.org" in r.url_case.url]
        working_success_rate = sum(1 for r in working_url_results if r.success) / len(working_url_results)
        
        assert working_success_rate >= 0.5, f"Working URLs should succeed even after failures: {working_success_rate:.1%}"
        
        # Verify no degradation in processing of good URLs
        working_times = [r.execution_time_ms for r in working_url_results if r.success]
        if working_times:
            avg_working_time = sum(working_times) / len(working_times)
            assert avg_working_time <= 15000, f"Working URLs should not be slowed by previous failures: {avg_working_time}ms"
    
    @pytest.mark.asyncio
    async def test_timeout_handling(self):
        """Test system behavior with various timeout scenarios."""
        config = PressureTestConfig.chaos_engineering()
        config.test_timeout_seconds = 30  # Aggressive timeout
        
        # Mix of slow and normal URLs
        slow_urls = [
            "https://httpstat.us/200?sleep=25000",  # 25 second delay
            "https://httpstat.us/200?sleep=35000",  # 35 second delay (should timeout)
            "https://httpbin.org/delay/40",         # 40 second delay (should timeout)
            "https://httpbin.org/get",              # Should work fine
            "https://httpbin.org/delay/5",          # 5 second delay (should work)
        ]
        
        config.custom_urls = slow_urls
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Check timeout handling
        timeout_results = [r for r in executor.results if "timeout" in (r.error_message or "").lower()]
        assert len(timeout_results) >= 2, "Should properly detect and handle timeouts"
        
        # Fast URLs should still work
        fast_results = [r for r in executor.results if r.execution_time_ms < 10000]
        if fast_results:
            fast_success_rate = sum(1 for r in fast_results if r.success) / len(fast_results)
            assert fast_success_rate >= 0.5, "Fast URLs should succeed despite timeouts elsewhere"
    
    @pytest.mark.asyncio
    async def test_error_message_quality(self):
        """Test that error messages are informative and helpful."""
        config = PressureTestConfig.chaos_engineering()
        
        # Select URLs that should produce different types of errors
        error_urls = [
            "https://this-domain-does-not-exist-12345.com/",  # DNS error
            "https://httpstat.us/404",                        # HTTP 404
            "https://httpstat.us/500",                        # Server error
            "https://httpstat.us/403",                        # Forbidden
            "https://httpstat.us/429",                        # Rate limit
        ]
        
        config.custom_urls = error_urls
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        failed_results = [r for r in executor.results if not r.success]
        
        # All failures should have error messages
        assert all(r.error_message for r in failed_results), "All failures should have error messages"
        
        # Error messages should be reasonably informative (not just "failed")
        informative_errors = [
            r for r in failed_results 
            if r.error_message and len(r.error_message) > 10 and "failed" not in r.error_message.lower()
        ]
        assert len(informative_errors) >= len(failed_results) * 0.6, "Error messages should be informative"
        
        # Should distinguish between different error types
        error_patterns = set()
        for result in failed_results:
            error_msg = (result.error_message or "").lower()
            if "dns" in error_msg or "domain" in error_msg or "resolve" in error_msg:
                error_patterns.add("dns")
            elif "404" in error_msg or "not found" in error_msg:
                error_patterns.add("404")
            elif "403" in error_msg or "forbidden" in error_msg:
                error_patterns.add("403")
            elif "500" in error_msg or "server error" in error_msg:
                error_patterns.add("500")
            elif "429" in error_msg or "rate limit" in error_msg:
                error_patterns.add("429")
        
        assert len(error_patterns) >= 3, f"Should distinguish error types, found: {error_patterns}"
    
    @pytest.mark.asyncio 
    async def test_chaos_monkey_simulation(self):
        """Simulate chaos monkey style random failures and issues."""
        config = PressureTestConfig.chaos_engineering()
        config.max_concurrent_tests = 6
        config.test_timeout_seconds = 90
        
        # Create a chaos scenario with mixed challenges
        chaos_scenarios = []
        
        # Add some working URLs to establish baseline
        working_urls = [
            "https://httpbin.org/get",
            "https://httpbin.org/json",
            "https://example.com",
        ]
        chaos_scenarios.extend(working_urls)
        
        # Add various failure modes
        all_chaos = ChaosURLDataset.get_all_chaos_urls()
        
        # Randomly sample from chaos URLs
        random.seed(42)  # Reproducible chaos
        sampled_chaos = random.sample(all_chaos, min(15, len(all_chaos)))
        chaos_scenarios.extend([url.url for url in sampled_chaos])
        
        # Shuffle the final list for maximum chaos
        random.shuffle(chaos_scenarios)
        
        config.custom_urls = chaos_scenarios
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # In chaos conditions, we expect significant failures
        assert results["summary"]["success_rate"] <= 0.50, "Chaos testing should reveal system limits"
        
        # But working URLs should still mostly work
        working_results = [r for r in executor.results if any(url in r.url_case.url for url in working_urls)]
        if working_results:
            working_success_rate = sum(1 for r in working_results if r.success) / len(working_results)
            assert working_success_rate >= 0.6, f"Working URLs should mostly succeed in chaos: {working_success_rate:.1%}"
        
        # System should not completely break down
        total_crashes = sum(1 for r in executor.results if r.exit_code not in [0, 1])
        assert total_crashes <= len(executor.results) * 0.1, f"System should not crash frequently: {total_crashes} crashes"
        
        # Resource usage should remain bounded
        peak_memory = results["performance_metrics"]["peak_memory_usage_mb"]
        assert peak_memory <= 1200, f"Memory usage should be bounded under chaos: {peak_memory}MB"


@pytest.mark.asyncio
async def test_chaos_resilience_benchmark():
    """Benchmark test to establish chaos resilience baseline."""
    config = PressureTestConfig.chaos_engineering()
    config.max_concurrent_tests = 4
    config.test_timeout_seconds = 60
    
    # Use a representative sample of chaos scenarios
    executor = PressureTestExecutor(config)
    results = await executor.execute_tests()
    
    # Document baseline performance under chaos
    print(f"\n🎭 CHAOS RESILIENCE BENCHMARK RESULTS:")
    print(f"   Success Rate: {results['summary']['success_rate']:.1%}")
    print(f"   Average Time: {results['summary']['average_test_time_ms']:.0f}ms")
    print(f"   Peak Memory: {results['performance_metrics']['peak_memory_usage_mb']:.0f}MB")
    print(f"   Total Tests: {results['summary']['total_tests']}")
    
    # Establish minimum acceptable chaos performance
    assert results["summary"]["success_rate"] >= 0.15, "Should handle at least 15% of chaos scenarios"
    assert results["summary"]["average_test_time_ms"] <= 45000, "Average response time should be reasonable"
    assert results["performance_metrics"]["peak_memory_usage_mb"] <= 1000, "Memory usage should be controlled"