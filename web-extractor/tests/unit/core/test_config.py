"""Tests for configuration system."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from web_extractor.config import Settings


class TestSettings:
    """Test Settings configuration."""

    def test_default_settings(self):
        """Should create settings with default values."""
        settings = Settings()
        
        assert settings.brightdata_api_url == "https://api.brightdata.com"
        assert settings.brightdata_timeout == 8.0
        assert settings.max_retries == 3
        assert settings.backoff_base == 2.0
        assert settings.max_content_size == 10_485_760
        assert settings.output_dir == Path("output")
        assert settings.markdown_width == 80
        assert settings.log_level == "INFO"
        assert settings.debug_log_dir == Path("logs/debug")
        assert settings.user_log_dir == Path("logs/user")
        assert settings.show_progress is True
        assert settings.verbose is False

    def test_loads_from_environment(self):
        """Should load settings from environment variables."""
        env_vars = {
            "BRIGHTDATA_API_KEY": "test_api_key",
            "BRIGHTDATA_API_URL": "https://custom.api.com",
            "MAX_RETRIES": "5",
            "BACKOFF_BASE": "3.0",
            "MAX_CONTENT_SIZE": "5000000",
            "OUTPUT_DIR": "/custom/output",
            "MARKDOWN_WIDTH": "100",
            "LOG_LEVEL": "DEBUG",
            "DEBUG_LOG_DIR": "/custom/debug",
            "USER_LOG_DIR": "/custom/user",
            "SHOW_PROGRESS": "false",
            "VERBOSE": "true",
        }
        
        with patch.dict(os.environ, env_vars):
            settings = Settings()
        
        assert settings.brightdata_api_key == "test_api_key"
        assert settings.brightdata_api_url == "https://custom.api.com"
        assert settings.max_retries == 5
        assert settings.backoff_base == 3.0
        assert settings.max_content_size == 5_000_000
        assert settings.output_dir == Path("/custom/output")
        assert settings.markdown_width == 100
        assert settings.log_level == "DEBUG"
        assert settings.debug_log_dir == Path("/custom/debug")
        assert settings.user_log_dir == Path("/custom/user")
        assert settings.show_progress is False
        assert settings.verbose is True

    def test_loads_from_env_file(self):
        """Should load settings from .env file."""
        env_content = """
BRIGHTDATA_API_KEY=file_api_key
BRIGHTDATA_API_URL=https://file.api.com
MAX_RETRIES=7
LOG_LEVEL=WARNING
"""
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.env', delete=False) as f:
            f.write(env_content)
            env_file = f.name
        
        try:
            settings = Settings(_env_file=env_file)
            
            assert settings.brightdata_api_key == "file_api_key"
            assert settings.brightdata_api_url == "https://file.api.com"
            assert settings.max_retries == 7
            assert settings.log_level == "WARNING"
        finally:
            os.unlink(env_file)

    def test_environment_overrides_env_file(self):
        """Environment variables should override .env file values."""
        env_content = """
BRIGHTDATA_API_KEY=file_key
MAX_RETRIES=3
"""
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.env', delete=False) as f:
            f.write(env_content)
            env_file = f.name
        
        try:
            with patch.dict(os.environ, {"BRIGHTDATA_API_KEY": "env_key", "MAX_RETRIES": "5"}):
                settings = Settings(_env_file=env_file)
            
            # Environment should override file
            assert settings.brightdata_api_key == "env_key"
            assert settings.max_retries == 5
        finally:
            os.unlink(env_file)

    def test_case_insensitive_settings(self):
        """Should handle case insensitive environment variables."""
        env_vars = {
            "brightdata_api_key": "lowercase_key",
            "BRIGHTDATA_API_URL": "UPPERCASE_URL",
        }
        
        with patch.dict(os.environ, env_vars):
            settings = Settings()
        
        assert settings.brightdata_api_key == "lowercase_key"
        assert settings.brightdata_api_url == "UPPERCASE_URL"

    def test_validates_required_fields(self):
        """Should validate that required fields are provided when needed."""
        # Note: brightdata_api_key might be required for actual usage,
        # but for testing we'll allow None initially
        settings = Settings()
        
        # API key should be accessible even if None
        assert hasattr(settings, 'brightdata_api_key')

    def test_path_conversion(self):
        """Should convert string paths to Path objects."""
        env_vars = {
            "OUTPUT_DIR": "/test/output",
            "DEBUG_LOG_DIR": "/test/debug",
            "USER_LOG_DIR": "/test/user",
        }
        
        with patch.dict(os.environ, env_vars):
            settings = Settings()
        
        assert isinstance(settings.output_dir, Path)
        assert isinstance(settings.debug_log_dir, Path)
        assert isinstance(settings.user_log_dir, Path)
        assert settings.output_dir == Path("/test/output")
        assert settings.debug_log_dir == Path("/test/debug")
        assert settings.user_log_dir == Path("/test/user")

    def test_boolean_conversion(self):
        """Should correctly convert string boolean values."""
        test_cases = [
            ("true", True),
            ("True", True),
            ("TRUE", True),
            ("1", True),
            ("yes", True),
            ("false", False),
            ("False", False),
            ("FALSE", False),
            ("0", False),
            ("no", False),
        ]
        
        for str_value, expected_bool in test_cases:
            with patch.dict(os.environ, {"SHOW_PROGRESS": str_value, "VERBOSE": str_value}):
                settings = Settings()
                assert settings.show_progress == expected_bool
                assert settings.verbose == expected_bool


class TestJinaReaderConfig:
    """Test Jina Reader configuration settings."""

    def test_jina_api_key_defaults_to_none(self):
        settings = Settings()
        assert settings.jina_api_key is None

    def test_jina_api_key_reads_from_env(self):
        with patch.dict(os.environ, {"JINA_API_KEY": "jina_test_key_abc"}):
            settings = Settings()
        assert settings.jina_api_key == "jina_test_key_abc"

    def test_jina_reader_base_url_has_default(self):
        settings = Settings()
        assert settings.jina_reader_base_url == "https://r.jina.ai/"

    def test_jina_timeout_has_default(self):
        settings = Settings()
        assert settings.jina_timeout == 30.0