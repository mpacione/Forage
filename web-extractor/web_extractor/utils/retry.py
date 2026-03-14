"""Retry logic with exponential backoff."""

import asyncio
import random
from functools import wraps
from typing import Callable, TypeVar, Any
from dataclasses import dataclass

import httpx

from web_extractor.logging import get_logger

logger = get_logger(__name__)

F = TypeVar('F', bound=Callable[..., Any])


class RetryableError(Exception):
    """Error that should trigger a retry."""
    pass


class NonRetryableError(Exception):
    """Error that should not trigger a retry."""
    pass


@dataclass
class RetryStrategy:
    """Configuration for retry behavior."""
    
    max_retries: int = 3
    base_delay: float = 1.0
    max_delay: float = 60.0
    backoff_multiplier: float = 2.0
    jitter_range: float = 0.1
    
    def calculate_delay(self, attempt: int) -> float:
        """Calculate delay for given attempt with exponential backoff and jitter.
        
        Args:
            attempt: Current attempt number (0-based)
            
        Returns:
            Delay in seconds
        """
        # Exponential backoff: base_delay * (backoff_multiplier ^ attempt)
        delay = self.base_delay * (self.backoff_multiplier ** attempt)
        
        # Apply maximum delay limit
        delay = min(delay, self.max_delay)
        
        # Add jitter to avoid thundering herd
        if self.jitter_range > 0:
            jitter = random.uniform(-self.jitter_range, self.jitter_range)
            delay = delay * (1 + jitter)
        
        # Ensure minimum delay of 0
        return max(0, delay)


def should_retry_error(error: Exception) -> bool:
    """Determine if an error should trigger a retry.
    
    Args:
        error: Exception to classify
        
    Returns:
        True if the error should trigger a retry
    """
    # Explicitly non-retryable errors
    if isinstance(error, NonRetryableError):
        return False
    
    # Explicitly retryable errors
    if isinstance(error, RetryableError):
        return True
    
    # HTTPX specific errors
    if isinstance(error, httpx.HTTPStatusError):
        status_code = error.response.status_code

        # Don't retry client errors (except rate limits)
        if 400 <= status_code < 500:
            if status_code == 429:  # Too Many Requests - rate limit
                return True
            return False  # 401, 403, 404, etc. - don't retry

        # Retry server errors
        if 500 <= status_code < 600:
            return True

        return False

    # Do not retry on simple validation/classification errors
    if isinstance(error, ValueError):
        return False

    # Retry network-related errors
    if isinstance(error, (
        httpx.ConnectTimeout,
        httpx.ReadTimeout,
        httpx.WriteTimeout,
        httpx.PoolTimeout,
        httpx.NetworkError,
        httpx.TimeoutException,
    )):
        return True

    # Default: retry most other errors
    return True


def retry_with_backoff(strategy: RetryStrategy = None) -> Callable[[F], F]:
    """Decorator to add retry logic with exponential backoff.
    
    Args:
        strategy: Retry strategy to use (default: RetryStrategy())
        
    Returns:
        Decorated function with retry logic
    """
    if strategy is None:
        strategy = RetryStrategy()
    
    def decorator(func: F) -> F:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_error = None
            
            for attempt in range(strategy.max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                
                except Exception as e:
                    last_error = e
                    
                    # Don't retry on non-retryable errors
                    if not should_retry_error(e):
                        logger.warning("Non-retryable error", 
                                     error=str(e), 
                                     error_type=type(e).__name__)
                        raise
                    
                    # Don't sleep after the last attempt
                    if attempt >= strategy.max_retries:
                        break
                    
                    delay = strategy.calculate_delay(attempt)
                    
                    # Handle rate limiting with Retry-After header
                    if isinstance(e, httpx.HTTPStatusError) and e.response.status_code == 429:
                        retry_after = e.response.headers.get('Retry-After')
                        if retry_after:
                            try:
                                delay = max(delay, float(retry_after))
                            except ValueError:
                                pass  # Invalid Retry-After header, use calculated delay
                    
                    logger.info("Retrying after error",
                              attempt=attempt + 1,
                              max_retries=strategy.max_retries,
                              delay=delay,
                              error=str(e),
                              error_type=type(e).__name__)
                    
                    await asyncio.sleep(delay)
            
            # All retries exhausted
            logger.error("All retry attempts exhausted",
                        max_retries=strategy.max_retries,
                        final_error=str(last_error),
                        error_type=type(last_error).__name__)
            
            raise last_error
        
        return wrapper
    return decorator


async def retry_async_operation(
    operation: Callable[[], Any],
    strategy: RetryStrategy = None,
) -> Any:
    """Retry an async operation with the given strategy.
    
    Args:
        operation: Async callable to retry
        strategy: Retry strategy (default: RetryStrategy())
        
    Returns:
        Result of the operation
        
    Raises:
        Exception: Last exception if all retries fail
    """
    if strategy is None:
        strategy = RetryStrategy()
    
    @retry_with_backoff(strategy)
    async def wrapped_operation():
        return await operation()
    
    return await wrapped_operation()