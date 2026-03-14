"""Tests for URL validation utilities."""

import pytest

from web_extractor.utils.url import (
    URLValidationError,
    validate_url,
    is_valid_domain,
    normalize_url,
    extract_domain,
    get_base_url,
    is_same_domain,
    join_url,
    parse_url_components,
    is_url,
    sanitize_url_for_filename
)


class TestURLValidation:
    """Test URL validation functionality."""
    
    def test_validate_url_success(self):
        """Should validate correct URLs."""
        # Valid URLs
        assert validate_url("https://example.com") == "https://example.com"
        assert validate_url("http://example.com/path") == "http://example.com/path"
        assert validate_url("https://sub.example.com:8080/path?q=1") == "https://sub.example.com:8080/path?q=1"
        
        # Auto-add scheme
        assert validate_url("example.com") == "https://example.com"
        assert validate_url("www.example.com/path") == "https://www.example.com/path"
    
    def test_validate_url_failures(self):
        """Should reject invalid URLs."""
        with pytest.raises(URLValidationError):
            validate_url("")
        
        with pytest.raises(URLValidationError):
            validate_url("not-a-url")
        
        with pytest.raises(URLValidationError):
            validate_url("ftp://example.com")  # Invalid scheme
        
        with pytest.raises(URLValidationError):
            validate_url("https://")  # No domain
    
    def test_is_valid_domain(self):
        """Should validate domain names correctly."""
        # Valid domains
        assert is_valid_domain("example.com")
        assert is_valid_domain("sub.example.com")
        assert is_valid_domain("example.org:8080")
        assert is_valid_domain("localhost:3000")
        
        # Invalid domains
        assert not is_valid_domain("")
        assert not is_valid_domain(".example.com")
        assert not is_valid_domain("example.com.")
        assert not is_valid_domain("example..com")
        assert not is_valid_domain("example.com:999999")  # Invalid port
    
    def test_extract_domain(self):
        """Should extract domain correctly."""
        assert extract_domain("https://example.com/path") == "example.com"
        assert extract_domain("https://sub.example.com:8080/path") == "sub.example.com"
        assert extract_domain("http://Example.COM") == "example.com"  # Case insensitive
    
    def test_normalize_url(self):
        """Should normalize URLs correctly."""
        # Remove default ports
        assert normalize_url("https://example.com:443/") == "https://example.com/"
        assert normalize_url("http://example.com:80/") == "http://example.com/"
        
        # Add path if missing
        assert normalize_url("https://example.com") == "https://example.com/"
    
    def test_get_base_url(self):
        """Should extract base URL correctly."""
        assert get_base_url("https://example.com/path?q=1#frag") == "https://example.com"
        assert get_base_url("http://sub.example.com:8080/path") == "http://sub.example.com:8080"
    
    def test_is_same_domain(self):
        """Should compare domains correctly."""
        assert is_same_domain("https://example.com/path1", "https://example.com/path2")
        assert is_same_domain("http://example.com", "https://example.com")
        assert not is_same_domain("https://example.com", "https://other.com")
    
    def test_join_url(self):
        """Should join URLs correctly."""
        assert join_url("https://example.com", "/path") == "https://example.com/path"
        assert join_url("https://example.com/", "path") == "https://example.com/path"
        assert join_url("https://example.com/base", "../other") == "https://example.com/other"
    
    def test_parse_url_components(self):
        """Should parse URL components correctly."""
        components = parse_url_components("https://example.com:8080/path?q=1#frag")
        assert components[0] == "https"  # scheme
        assert components[1] == "example.com:8080"  # netloc
        assert components[2] == "/path"  # path
        assert components[4] == "q=1"  # query
    
    def test_is_url(self):
        """Should identify valid URLs correctly."""
        assert is_url("https://example.com")
        assert is_url("example.com")  # Gets normalized
        assert not is_url("not-a-url")
        assert not is_url("")
    
    def test_sanitize_url_for_filename(self):
        """Should sanitize URLs for filenames."""
        assert sanitize_url_for_filename("https://example.com/path") == "example_com"
        assert sanitize_url_for_filename("https://sub.example.com:8080") == "sub_example_com"
        
        # Invalid URL fallback
        result = sanitize_url_for_filename("not<a>url")
        assert "<" not in result
        assert ">" not in result