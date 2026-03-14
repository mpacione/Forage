"""DNS pre-validation utility for fast failure detection."""

import asyncio
import socket
import threading
from typing import Optional
from urllib.parse import urlparse

from web_extractor.logging import get_logger

logger = get_logger(__name__)


class DNSValidator:
    """DNS pre-validation to fail fast for non-existent domains."""
    
    _timeout_lock = threading.Lock()

    def __init__(self, timeout: float = 3.0):
        """Initialize DNS validator.

        Args:
            timeout: DNS lookup timeout in seconds
        """
        self.timeout = timeout
    
    async def validate_domain(self, url: str) -> bool:
        """Validate that domain exists via DNS lookup.
        
        Args:
            url: URL to validate
            
        Returns:
            True if domain resolves, False otherwise
        """
        try:
            parsed = urlparse(url)
            hostname = parsed.hostname
            
            if not hostname:
                logger.warning("No hostname found in URL", url=url)
                return False
            
            # Perform async DNS lookup with timeout
            loop = asyncio.get_event_loop()
            
            def dns_lookup():
                return socket.gethostbyname(hostname)
            
            # Run DNS lookup in thread pool with timeout
            try:
                await asyncio.wait_for(
                    loop.run_in_executor(None, dns_lookup),
                    timeout=self.timeout
                )
                
                logger.debug("DNS validation successful", url=url, hostname=hostname)
                return True
                
            except asyncio.TimeoutError:
                logger.warning("DNS lookup timeout", url=url, hostname=hostname, timeout=self.timeout)
                return False
                
        except socket.gaierror as e:
            logger.warning("DNS resolution failed", url=url, hostname=hostname, error=str(e))
            return False
            
        except Exception as e:
            logger.error("DNS validation error", url=url, error=str(e))
            return False
    
    def validate_domain_sync(self, url: str) -> bool:
        """Synchronous DNS validation.
        
        Args:
            url: URL to validate
            
        Returns:
            True if domain resolves, False otherwise
        """
        try:
            parsed = urlparse(url)
            hostname = parsed.hostname
            
            if not hostname:
                logger.warning("No hostname found in URL", url=url)
                return False
            
            with self._timeout_lock:
                original_timeout = socket.getdefaulttimeout()
                socket.setdefaulttimeout(self.timeout)
                try:
                    socket.gethostbyname(hostname)
                    logger.debug("DNS validation successful", url=url, hostname=hostname)
                    return True
                finally:
                    socket.setdefaulttimeout(original_timeout)
                
        except socket.gaierror as e:
            logger.warning("DNS resolution failed", url=url, hostname=hostname, error=str(e))
            return False
            
        except Exception as e:
            logger.error("DNS validation error", url=url, error=str(e))
            return False


# Global instance for easy access
dns_validator = DNSValidator()