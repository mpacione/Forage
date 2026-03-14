"""URL validation and manipulation utilities."""

import re
from typing import Optional, Tuple
from urllib.parse import urlparse, urlunparse, urljoin

from web_extractor.logging import get_logger

logger = get_logger(__name__)


class URLValidationError(ValueError):
    """Raised when URL validation fails."""
    pass


def validate_url(url: str) -> str:
    """Validate URL format and return normalized URL.
    
    Args:
        url: URL to validate
        
    Returns:
        Validated and normalized URL
        
    Raises:
        URLValidationError: If URL is invalid
    """
    if not url or not isinstance(url, str):
        raise URLValidationError("URL must be a non-empty string")
    
    url = url.strip()
    if not url:
        raise URLValidationError("URL cannot be empty")
    
    # Check if it looks like a URL before adding scheme
    if not _looks_like_url(url):
        raise URLValidationError("Text does not appear to be a URL")
    
    # Add scheme if missing
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    
    try:
        parsed = urlparse(url)
        
        # Validate required components
        if not parsed.scheme:
            raise URLValidationError("URL must have a scheme")
        if not parsed.netloc:
            raise URLValidationError("URL must have a domain")
        
        # Validate scheme
        if parsed.scheme not in ("http", "https"):
            raise URLValidationError("URL must use http or https")
        
        # Validate domain format
        if not is_valid_domain(parsed.netloc):
            raise URLValidationError(f"Invalid domain: {parsed.netloc}")
        
        return url
        
    except Exception as e:
        if isinstance(e, URLValidationError):
            raise
        raise URLValidationError(f"Invalid URL format: {e}")


def _looks_like_url(text: str) -> bool:
    """Check if text looks like it could be a URL.
    
    Args:
        text: Text to check
        
    Returns:
        True if text looks like a URL
    """
    if not text:
        return False
    
    # Already has scheme
    if text.startswith(('http://', 'https://')):
        return True
    
    # Contains domain-like pattern (at least one dot and valid chars)
    if '.' in text and len(text.split('.')) >= 2:
        # Check for valid domain characters
        domain_part = text.split('/')[0]  # Get domain part before any path
        if re.match(r'^[a-zA-Z0-9.-]+$', domain_part):
            return True
    
    return False


def is_valid_domain(domain: str) -> bool:
    """Check if domain name is valid format.
    
    Args:
        domain: Domain name to validate
        
    Returns:
        True if domain is valid format
    """
    if not domain:
        return False
    
    # Remove port if present
    domain_parts = domain.split(':')
    domain_name = domain_parts[0]
    
    # Check port if present
    if len(domain_parts) > 2:
        return False
    if len(domain_parts) == 2:
        try:
            port = int(domain_parts[1])
            if not (1 <= port <= 65535):
                return False
        except ValueError:
            return False
    
    # Basic domain validation
    if len(domain_name) > 255:
        return False
    
    if domain_name.startswith('.') or domain_name.endswith('.'):
        return False
    
    # Check for valid characters and structure
    domain_pattern = re.compile(
        r'^[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?'
        r'(\.[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?)*$'
    )
    
    return bool(domain_pattern.match(domain_name))


def normalize_url(url: str) -> str:
    """Normalize URL by removing unnecessary components.
    
    Args:
        url: URL to normalize
        
    Returns:
        Normalized URL
    """
    try:
        url = validate_url(url)
        parsed = urlparse(url)
        
        # Remove default ports
        netloc = parsed.netloc
        if (parsed.scheme == 'https' and netloc.endswith(':443')):
            netloc = netloc[:-4]
        elif (parsed.scheme == 'http' and netloc.endswith(':80')):
            netloc = netloc[:-3]
        
        # Remove fragment
        normalized = urlunparse((
            parsed.scheme,
            netloc,
            parsed.path or '/',
            parsed.params,
            parsed.query,
            ''  # Remove fragment
        ))
        
        return normalized
        
    except URLValidationError:
        raise
    except Exception as e:
        raise URLValidationError(f"Failed to normalize URL: {e}")


def extract_domain(url: str) -> str:
    """Extract domain name from URL.
    
    Args:
        url: URL to extract domain from
        
    Returns:
        Domain name
        
    Raises:
        URLValidationError: If URL is invalid
    """
    try:
        parsed = urlparse(validate_url(url))
        domain = parsed.netloc
        
        # Remove port if present
        if ':' in domain:
            domain = domain.split(':')[0]
        
        return domain.lower()
        
    except URLValidationError:
        raise
    except Exception as e:
        raise URLValidationError(f"Failed to extract domain: {e}")


def get_base_url(url: str) -> str:
    """Get base URL (scheme + netloc) from full URL.
    
    Args:
        url: Full URL
        
    Returns:
        Base URL
        
    Raises:
        URLValidationError: If URL is invalid
    """
    try:
        parsed = urlparse(validate_url(url))
        return f"{parsed.scheme}://{parsed.netloc}"
        
    except URLValidationError:
        raise
    except Exception as e:
        raise URLValidationError(f"Failed to get base URL: {e}")


def is_same_domain(url1: str, url2: str) -> bool:
    """Check if two URLs are from the same domain.
    
    Args:
        url1: First URL
        url2: Second URL
        
    Returns:
        True if both URLs are from the same domain
    """
    try:
        domain1 = extract_domain(url1)
        domain2 = extract_domain(url2)
        return domain1 == domain2
    except URLValidationError:
        return False


def join_url(base: str, path: str) -> str:
    """Join base URL with path safely.
    
    Args:
        base: Base URL
        path: Path to join
        
    Returns:
        Joined URL
        
    Raises:
        URLValidationError: If base URL is invalid
    """
    try:
        base = validate_url(base)
        return urljoin(base, path)
        
    except URLValidationError:
        raise
    except Exception as e:
        raise URLValidationError(f"Failed to join URL: {e}")


def parse_url_components(url: str) -> Tuple[str, str, str, str, str, str]:
    """Parse URL into components.
    
    Args:
        url: URL to parse
        
    Returns:
        Tuple of (scheme, netloc, path, params, query, fragment)
        
    Raises:
        URLValidationError: If URL is invalid
    """
    try:
        url = validate_url(url)
        parsed = urlparse(url)
        return (
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            parsed.query,
            parsed.fragment
        )
        
    except URLValidationError:
        raise
    except Exception as e:
        raise URLValidationError(f"Failed to parse URL: {e}")


def is_url(text: str) -> bool:
    """Check if text is a valid URL.
    
    Args:
        text: Text to check
        
    Returns:
        True if text is a valid URL
    """
    try:
        validate_url(text)
        return True
    except URLValidationError:
        return False


def sanitize_url_for_filename(url: str) -> str:
    """Sanitize URL to be safe for use in filenames.
    
    Args:
        url: URL to sanitize
        
    Returns:
        Sanitized string safe for filenames
    """
    try:
        domain = extract_domain(url)
        
        # Remove invalid filename characters
        safe_domain = re.sub(r'[<>:"/\\|?*]', '_', domain)
        safe_domain = safe_domain.replace('.', '_')
        
        # Limit length
        return safe_domain[:50]
        
    except URLValidationError:
        # Fallback for invalid URLs
        safe_text = re.sub(r'[<>:"/\\|?*.]', '_', url)
        return safe_text[:50]