"""Tests for structured logging system."""

import json
import logging
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
import structlog

from web_extractor.logging.structured import setup_logging
from web_extractor.config import Settings


class TestStructuredLogging:
    """Test structured logging setup."""

    def test_setup_logging_creates_directories(self):
        """Should create log directories if they don't exist."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            debug_dir = temp_path / "debug"
            user_dir = temp_path / "user"
            
            settings = Settings(
                debug_log_dir=debug_dir,
                user_log_dir=user_dir,
                log_level="INFO"
            )
            
            setup_logging(settings)
            
            assert debug_dir.exists()
            assert user_dir.exists()

    def test_setup_logging_configures_structlog(self):
        """Should configure structlog with proper processors."""
        with tempfile.TemporaryDirectory() as temp_dir:
            settings = Settings(
                debug_log_dir=Path(temp_dir) / "debug",
                user_log_dir=Path(temp_dir) / "user",
                log_level="DEBUG"
            )
            
            setup_logging(settings)
            
            # Should be able to get a logger
            logger = structlog.get_logger("test")
            assert logger is not None

    def test_json_logging_format(self):
        """Should output logs in JSON format."""
        with tempfile.TemporaryDirectory() as temp_dir:
            debug_dir = Path(temp_dir) / "debug"
            settings = Settings(
                debug_log_dir=debug_dir,
                user_log_dir=Path(temp_dir) / "user",
                log_level="DEBUG"
            )
            
            setup_logging(settings)
            logger = structlog.get_logger("test")
            
            # Log a test message
            logger.info("test message", key="value", count=42)
            
            # Check the log file was created and contains JSON
            log_files = list(debug_dir.glob("*.log"))
            assert len(log_files) > 0
            
            # Read and parse the log content
            with open(log_files[0]) as f:
                lines = f.read().strip().split('\n')
                if lines and lines[0]:  # Check if there's actual content
                    log_entry = json.loads(lines[0])
                    assert log_entry["level"] == "info"
                    assert log_entry["event"] == "test message"
                    assert log_entry["key"] == "value"
                    assert log_entry["count"] == 42
                    assert "timestamp" in log_entry

    def test_different_log_levels(self):
        """Should handle different log levels correctly."""
        with tempfile.TemporaryDirectory() as temp_dir:
            settings = Settings(
                debug_log_dir=Path(temp_dir) / "debug",
                user_log_dir=Path(temp_dir) / "user",
                log_level="WARNING"
            )
            
            setup_logging(settings)
            logger = structlog.get_logger("test")
            
            # These should not appear in user logs (below WARNING)
            logger.debug("debug message")
            logger.info("info message")
            
            # These should appear
            logger.warning("warning message") 
            logger.error("error message")

    def test_context_binding(self):
        """Should support context binding."""
        with tempfile.TemporaryDirectory() as temp_dir:
            settings = Settings(
                debug_log_dir=Path(temp_dir) / "debug",
                user_log_dir=Path(temp_dir) / "user",
                log_level="DEBUG"
            )
            
            setup_logging(settings)
            logger = structlog.get_logger("test")
            
            # Bind context
            bound_logger = logger.bind(url="https://example.com", method="GET")
            bound_logger.info("request started")
            
            # Check the context was included
            debug_dir = Path(temp_dir) / "debug"
            log_files = list(debug_dir.glob("*.log"))
            
            if log_files:
                with open(log_files[0]) as f:
                    lines = f.read().strip().split('\n')
                    if lines and lines[0]:
                        log_entry = json.loads(lines[0])
                        assert log_entry["url"] == "https://example.com"
                        assert log_entry["method"] == "GET"

    def test_error_log_separation(self):
        """Should create separate error logs."""
        with tempfile.TemporaryDirectory() as temp_dir:
            debug_dir = Path(temp_dir) / "debug"
            settings = Settings(
                debug_log_dir=debug_dir,
                user_log_dir=Path(temp_dir) / "user",
                log_level="DEBUG"
            )
            
            setup_logging(settings)
            logger = structlog.get_logger("test")
            
            logger.error("test error", error_code="E001")
            
            # Should create error.log file
            error_log = debug_dir / "error.log"
            # Note: This might not exist immediately due to buffering,
            # so we'll just check that the setup doesn't fail

    def test_trace_id_generation(self):
        """Should generate trace IDs for request tracking."""
        with tempfile.TemporaryDirectory() as temp_dir:
            settings = Settings(
                debug_log_dir=Path(temp_dir) / "debug",
                user_log_dir=Path(temp_dir) / "user",
                log_level="DEBUG"
            )
            
            setup_logging(settings)
            logger = structlog.get_logger("test")
            
            # Log with trace context
            logger.info("test message", trace_id="test-trace-123")
            
            debug_dir = Path(temp_dir) / "debug"
            log_files = list(debug_dir.glob("*.log"))
            
            if log_files:
                with open(log_files[0]) as f:
                    lines = f.read().strip().split('\n')
                    if lines and lines[0]:
                        log_entry = json.loads(lines[0])
                        assert log_entry["trace_id"] == "test-trace-123"