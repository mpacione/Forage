from __future__ import annotations

import logging

import structlog

from src.logging_setup import setup_logging


class TestSetupLogging:
    def test_sets_stdlib_root_logger_to_specified_level(self) -> None:
        setup_logging(log_level="WARNING", debug=False)

        assert logging.getLogger().level == logging.WARNING

    def test_configures_json_renderer_when_not_debug(self) -> None:
        setup_logging(log_level="INFO", debug=False)

        root = logging.getLogger()
        formatter = root.handlers[0].formatter
        assert isinstance(formatter, structlog.stdlib.ProcessorFormatter)
        renderer = formatter.processors[-1]
        assert "JSONRenderer" in type(renderer).__name__

    def test_configures_console_renderer_when_debug(self) -> None:
        setup_logging(log_level="DEBUG", debug=True)

        root = logging.getLogger()
        formatter = root.handlers[0].formatter
        assert isinstance(formatter, structlog.stdlib.ProcessorFormatter)
        renderer = formatter.processors[-1]
        assert "ConsoleRenderer" in type(renderer).__name__

    def test_adds_timestamper_processor(self) -> None:
        setup_logging(log_level="INFO", debug=False)

        config = structlog.get_config()
        processors = config["processors"]
        processor_types = [type(p).__name__ for p in processors]
        assert "TimeStamper" in processor_types

    def test_configures_merge_contextvars_as_first_processor(self) -> None:
        setup_logging(log_level="INFO", debug=False)

        config = structlog.get_config()
        processors = config["processors"]
        assert processors[0] is structlog.contextvars.merge_contextvars

    def test_is_idempotent(self) -> None:
        setup_logging(log_level="INFO", debug=False)
        setup_logging(log_level="INFO", debug=False)

        root = logging.getLogger()
        assert len(root.handlers) == 1
