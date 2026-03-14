"""Structured logging setup using structlog."""

import logging
import logging.handlers
from pathlib import Path
from typing import Any, Dict

import structlog
from structlog.processors import JSONRenderer, TimeStamper
from structlog.stdlib import LoggerFactory, add_log_level, filter_by_level

from web_extractor.config import Settings


def setup_logging(settings: Settings) -> None:
    """Set up structured logging with JSON format.
    
    Args:
        settings: Application settings containing log configuration
    """
    # Ensure log directories exist
    settings.debug_log_dir.mkdir(parents=True, exist_ok=True)
    settings.user_log_dir.mkdir(parents=True, exist_ok=True)
    
    # Configure Python's logging
    logging.basicConfig(
        format="%(message)s",
        level=getattr(logging, settings.log_level.upper()),
        handlers=[],  # We'll add handlers below
    )
    
    # Create formatters
    json_formatter = logging.Formatter("%(message)s")
    
    # Create handlers for different log types
    
    # Debug log - everything to debug.log
    debug_handler = logging.handlers.RotatingFileHandler(
        settings.debug_log_dir / "debug.log",
        maxBytes=10_000_000,  # 10MB
        backupCount=5,
    )
    debug_handler.setLevel(logging.DEBUG)
    debug_handler.setFormatter(json_formatter)
    
    # User log - INFO and above to user.log
    user_handler = logging.handlers.RotatingFileHandler(
        settings.user_log_dir / "user.log",
        maxBytes=5_000_000,  # 5MB
        backupCount=3,
    )
    user_handler.setLevel(logging.INFO)
    user_handler.setFormatter(json_formatter)
    
    # Error log - ERROR and above to error.log
    error_handler = logging.handlers.RotatingFileHandler(
        settings.debug_log_dir / "error.log",
        maxBytes=10_000_000,  # 10MB
        backupCount=5,
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(json_formatter)
    
    # Console handler for verbose mode
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG if settings.verbose else logging.INFO)
    console_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    console_handler.setFormatter(console_formatter)
    
    # Clear existing handlers to prevent duplication on repeated calls
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(debug_handler)
    root_logger.addHandler(user_handler)
    root_logger.addHandler(error_handler)
    
    if settings.verbose:
        root_logger.addHandler(console_handler)
    
    # Configure structlog
    structlog.configure(
        processors=[
            # Add log level to event dict
            add_log_level,
            # Add timestamp
            TimeStamper(fmt="ISO"),
            # Filter by log level
            filter_by_level,
            # Render as JSON
            JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=LoggerFactory(),
        context_class=dict,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.BoundLogger:
    """Get a structured logger instance.
    
    Args:
        name: Logger name, typically __name__ or module name
        
    Returns:
        Configured structlog logger
    """
    return structlog.get_logger(name)