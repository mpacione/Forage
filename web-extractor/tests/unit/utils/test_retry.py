"""Tests for retry logic and exponential backoff."""

import asyncio
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from httpx import HTTPError, ConnectTimeout, ReadTimeout

from web_extractor.utils.retry import (
    RetryStrategy,
    RetryableError,
    NonRetryableError,
    should_retry_error,
    retry_with_backoff,
)


class TestRetryStrategy:
    """Test RetryStrategy configuration."""
    
    def test_default_strategy(self):
        """Should create strategy with default values."""
        strategy = RetryStrategy()
        
        assert strategy.max_retries == 3
        assert strategy.base_delay == 1.0
        assert strategy.max_delay == 60.0
        assert strategy.backoff_multiplier == 2.0
        assert strategy.jitter_range == 0.1
    
    def test_custom_strategy(self):
        """Should create strategy with custom values."""
        strategy = RetryStrategy(
            max_retries=5,
            base_delay=2.0,
            max_delay=120.0,
            backoff_multiplier=3.0,
            jitter_range=0.2,
        )
        
        assert strategy.max_retries == 5
        assert strategy.base_delay == 2.0
        assert strategy.max_delay == 120.0
        assert strategy.backoff_multiplier == 3.0
        assert strategy.jitter_range == 0.2
    
    def test_calculate_delay(self):
        """Should calculate delay with exponential backoff."""
        strategy = RetryStrategy(
            base_delay=1.0,
            backoff_multiplier=2.0,
            max_delay=10.0,
            jitter_range=0.0,  # No jitter for predictable testing
        )
        
        # First retry: 1.0 * 2^0 = 1.0
        delay0 = strategy.calculate_delay(0)
        assert delay0 == 1.0
        
        # Second retry: 1.0 * 2^1 = 2.0
        delay1 = strategy.calculate_delay(1)
        assert delay1 == 2.0
        
        # Third retry: 1.0 * 2^2 = 4.0
        delay2 = strategy.calculate_delay(2)
        assert delay2 == 4.0
        
        # Fourth retry: 1.0 * 2^3 = 8.0
        delay3 = strategy.calculate_delay(3)
        assert delay3 == 8.0
        
        # Fifth retry: would be 16.0, but max is 10.0
        delay4 = strategy.calculate_delay(4)
        assert delay4 == 10.0
    
    def test_calculate_delay_with_jitter(self):
        """Should add jitter to delay calculation."""
        strategy = RetryStrategy(
            base_delay=1.0,
            backoff_multiplier=2.0,
            jitter_range=0.1,
        )
        
        # Calculate multiple delays and ensure they vary due to jitter
        delays = [strategy.calculate_delay(1) for _ in range(10)]
        
        # All should be around 2.0 with some variance
        for delay in delays:
            assert 1.8 <= delay <= 2.2  # 2.0 ± 10%
        
        # Should have some variation
        assert len(set(delays)) > 1


class TestErrorClassification:
    """Test error classification for retry decisions."""
    
    def test_retryable_errors(self):
        """Should classify retryable errors correctly."""
        # Network errors
        assert should_retry_error(ConnectTimeout("Connection timeout"))
        assert should_retry_error(ReadTimeout("Read timeout"))
        
        # Custom retryable error
        assert should_retry_error(RetryableError("Temporary failure"))
    
    def test_non_retryable_errors(self):
        """Should classify non-retryable errors correctly."""
        # Authentication errors
        from httpx import HTTPStatusError, Request, Response
        
        # Mock 401 error
        request = Request("GET", "https://example.com")
        response = Response(401)
        error_401 = HTTPStatusError("Unauthorized", request=request, response=response)
        assert not should_retry_error(error_401)
        
        # Mock 403 error
        response_403 = Response(403)
        error_403 = HTTPStatusError("Forbidden", request=request, response=response_403)
        assert not should_retry_error(error_403)
        
        # Custom non-retryable error
        assert not should_retry_error(NonRetryableError("Invalid API key"))
        
        # General exceptions default to retryable
        assert should_retry_error(Exception("Generic error"))
    
    def test_rate_limit_handling(self):
        """Should handle rate limit errors with respect for Retry-After header."""
        from httpx import HTTPStatusError, Request, Response
        
        request = Request("GET", "https://example.com")
        
        # Rate limit without Retry-After header
        response_429 = Response(429)
        error_429 = HTTPStatusError("Rate limited", request=request, response=response_429)
        assert should_retry_error(error_429)
        
        # Rate limit with Retry-After header
        response_with_header = Response(429, headers={"Retry-After": "60"})
        error_with_header = HTTPStatusError("Rate limited", request=request, response=response_with_header)
        assert should_retry_error(error_with_header)


class TestRetryDecorator:
    """Test retry decorator functionality."""
    
    @pytest.mark.asyncio
    async def test_successful_first_attempt(self):
        """Should return immediately on successful first attempt."""
        call_count = 0
        
        @retry_with_backoff()
        async def mock_function():
            nonlocal call_count
            call_count += 1
            return "success"
        
        result = await mock_function()
        
        assert result == "success"
        assert call_count == 1
    
    @pytest.mark.asyncio
    async def test_retry_on_retryable_error(self):
        """Should retry on retryable errors."""
        call_count = 0
        
        @retry_with_backoff(RetryStrategy(max_retries=2, base_delay=0.01))
        async def mock_function():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise RetryableError("Temporary failure")
            return "success"
        
        start_time = datetime.now()
        result = await mock_function()
        end_time = datetime.now()
        
        assert result == "success"
        assert call_count == 2
        
        # Should have taken some time due to delay
        duration = (end_time - start_time).total_seconds()
        assert duration >= 0.01  # At least the base delay
    
    @pytest.mark.asyncio
    async def test_no_retry_on_non_retryable_error(self):
        """Should not retry on non-retryable errors."""
        call_count = 0
        
        @retry_with_backoff()
        async def mock_function():
            nonlocal call_count
            call_count += 1
            raise NonRetryableError("Invalid API key")
        
        with pytest.raises(NonRetryableError):
            await mock_function()
        
        assert call_count == 1  # Should not retry
    
    @pytest.mark.asyncio
    async def test_max_retries_exceeded(self):
        """Should raise exception after max retries exceeded."""
        call_count = 0
        
        @retry_with_backoff(RetryStrategy(max_retries=2, base_delay=0.01))
        async def mock_function():
            nonlocal call_count
            call_count += 1
            raise RetryableError("Always fails")
        
        with pytest.raises(RetryableError):
            await mock_function()
        
        assert call_count == 3  # Initial + 2 retries
    
    @pytest.mark.asyncio
    async def test_retry_with_different_strategy(self):
        """Should use custom retry strategy."""
        call_count = 0
        
        custom_strategy = RetryStrategy(
            max_retries=1,
            base_delay=0.05,
            jitter_range=0.0,
        )
        
        @retry_with_backoff(custom_strategy)
        async def mock_function():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise RetryableError("Temporary failure")
            return "success"
        
        start_time = datetime.now()
        result = await mock_function()
        end_time = datetime.now()
        
        assert result == "success"
        assert call_count == 2
        
        # Should have used custom delay
        duration = (end_time - start_time).total_seconds()
        assert 0.04 <= duration <= 0.1  # Around 0.05s with some tolerance