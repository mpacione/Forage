"""Custom logging handlers."""

import logging
import logging.handlers
from pathlib import Path
from typing import Optional


class ErrorOnlyHandler(logging.Handler):
    """Handler that only processes ERROR level and above."""
    
    def __init__(self, filepath: Path, max_bytes: int = 10_000_000, backup_count: int = 5):
        super().__init__(level=logging.ERROR)
        self._handler = logging.handlers.RotatingFileHandler(
            filepath, maxBytes=max_bytes, backupCount=backup_count
        )
        self._handler.setLevel(logging.ERROR)
    
    def emit(self, record: logging.LogRecord) -> None:
        """Emit a log record only if it's ERROR or above."""
        if record.levelno >= logging.ERROR:
            self._handler.emit(record)


class ConditionalConsoleHandler(logging.StreamHandler):
    """Console handler that can be enabled/disabled based on verbose setting."""
    
    def __init__(self, verbose: bool = False):
        super().__init__()
        self.verbose = verbose
        self.setLevel(logging.DEBUG if verbose else logging.INFO)
    
    def emit(self, record: logging.LogRecord) -> None:
        """Emit record only if verbose mode is enabled."""
        if self.verbose:
            super().emit(record)