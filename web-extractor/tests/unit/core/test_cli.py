"""Tests for CLI interface."""

import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock
from typer.testing import CliRunner
import asyncio
from io import StringIO
import sys

import pytest

from web_extractor.cli import app, interactive_extract
from web_extractor.config import Settings


class TestCLI:
    """Test CLI functionality."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    def test_help_command(self):
        """Should display help information."""
        result = self.runner.invoke(app, ["--help"])
        
        assert result.exit_code == 0
        assert "Extract complete text content from a website" in result.output
        assert "Commands" in result.output
        assert "main" in result.output

    def test_version_command(self):
        """Should display version information."""
        from web_extractor.version import __version__
        result = self.runner.invoke(app, ["main", "--version"])
        assert result.exit_code == 0
        assert __version__ in result.output

    def test_extract_url_argument(self):
        """Should accept URL as positional argument."""
        with patch('web_extractor.cli.extract_content') as mock_extract:
            mock_extract.return_value = None
            
            result = self.runner.invoke(app, ["main", "https://example.com"])
            
            # Should not fail due to missing URL
            mock_extract.assert_called_once()

    def test_extract_with_options(self):
        """Should accept and process command line options."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch('web_extractor.cli.extract_content') as mock_extract:
                mock_extract.return_value = None
                
                result = self.runner.invoke(app, [
                    "main",
                    "https://example.com",
                    "--output-dir", temp_dir,
                    "--verbose",
                    "--no-progress",
                    "--timeout", "60",
                    "--max-retries", "5"
                ])
                
                mock_extract.assert_called_once()
                # The function should be called with modified settings

    def test_interactive_mode(self):
        """Should support interactive mode."""
        with patch('web_extractor.cli.interactive_extract') as mock_interactive:
            mock_interactive.return_value = None
            
            result = self.runner.invoke(app, ["main", "--interactive"])
            
            mock_interactive.assert_called_once()

    def test_dry_run_mode(self):
        """Should support dry run mode."""
        with patch('web_extractor.cli.extract_content') as mock_extract:
            mock_extract.return_value = None
            
            result = self.runner.invoke(app, ["main", "https://example.com", "--dry-run"])
            
            mock_extract.assert_called_once()

    def test_custom_config_file(self):
        """Should support custom config file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.env', delete=False) as f:
            f.write("LOG_LEVEL=DEBUG\nMAX_RETRIES=10")
            config_file = f.name
        
        try:
            with patch('web_extractor.cli.extract_content') as mock_extract:
                mock_extract.return_value = None
                
                result = self.runner.invoke(app, [
                    "main",
                    "https://example.com",
                    "--config", config_file
                ])
                
                mock_extract.assert_called_once()
        finally:
            Path(config_file).unlink()

    def test_validates_url_format(self):
        """Should validate URL format."""
        with patch('web_extractor.cli.extract_content') as mock_extract:
            result = self.runner.invoke(app, ["main", "not-a-url"])
            
            # Should fail with invalid URL
            assert result.exit_code != 0
            mock_extract.assert_not_called()

    def test_missing_required_arguments(self):
        """Should handle missing required arguments gracefully."""
        # No URL and not interactive
        result = self.runner.invoke(app, [])
        
        # Should show help or error message
        assert result.exit_code != 0

    @patch('web_extractor.cli.extract_content')
    def test_extraction_error_handling(self, mock_extract):
        """Should handle extraction errors gracefully."""
        mock_extract.side_effect = Exception("Extraction failed")
        
        result = self.runner.invoke(app, ["main", "https://example.com"])
        
        # Should exit with error code but not crash
        assert result.exit_code != 0
        assert "Extraction failed" in result.output or "Error" in result.output

    def test_rich_output_formatting(self):
        """Should use Rich for formatted output."""
        result = self.runner.invoke(app, ["--help"])
        
        # Rich should format the help nicely
        assert result.exit_code == 0
        # The exact formatting depends on Rich, but it shouldn't be plain text
        assert result.output is not None

    def test_progress_bar_control(self):
        """Should control progress bar display."""
        with patch('web_extractor.cli.extract_content') as mock_extract:
            mock_extract.return_value = None
            
            # With progress (default)
            result1 = self.runner.invoke(app, ["main", "https://example.com"])
            
            # Without progress
            result2 = self.runner.invoke(app, ["main", "https://example.com", "--no-progress"])
            
            # Both should succeed
            assert result1.exit_code == 0
            assert result2.exit_code == 0


class TestInteractiveMode:
    """Test interactive mode functionality."""

    def setup_method(self):
        """Set up test fixtures."""
        self.settings = Settings()

    @pytest.mark.asyncio
    async def test_interactive_empty_input_handling(self):
        """Should handle empty input gracefully without infinite loop."""
        # Mock input() to return empty string once, then exit command
        with patch('builtins.input') as mock_input:
            mock_input.side_effect = ['', 'exit']
            
            with patch('web_extractor.cli.console') as mock_console:
                await interactive_extract(self.settings, dry_run=True)
                
                # Should have prompted for URL twice (empty, then exit)
                assert mock_input.call_count == 2
                
                # Should have shown appropriate message for empty input
                mock_console.print.assert_any_call(
                    "[yellow]Please enter a valid URL or press Ctrl+C to exit[/yellow]"
                )

    @pytest.mark.asyncio 
    async def test_interactive_whitespace_input_handling(self):
        """Should handle whitespace-only input gracefully."""
        with patch('builtins.input') as mock_input:
            mock_input.side_effect = ['   ', '\\t\\n  ', 'quit']
            
            with patch('web_extractor.cli.console') as mock_console:
                await interactive_extract(self.settings, dry_run=True)
                
                # Should have prompted three times (two whitespace, then quit)
                assert mock_input.call_count == 3
                
                # Should have shown empty input message twice
                assert mock_console.print.call_count >= 2

    @pytest.mark.asyncio
    async def test_interactive_exit_commands(self):
        """Should exit on 'exit', 'quit', 'q' commands."""
        exit_commands = ['exit', 'quit', 'q', 'EXIT', 'QUIT', 'Q']
        
        for command in exit_commands:
            with patch('builtins.input') as mock_input:
                mock_input.return_value = command
                
                with patch('web_extractor.cli.console') as mock_console:
                    await interactive_extract(self.settings, dry_run=True)
                    
                    # Should have prompted only once then exited
                    assert mock_input.call_count == 1

    @pytest.mark.asyncio
    async def test_interactive_eof_handling(self):
        """Should handle EOF (Ctrl+D) gracefully."""
        with patch('builtins.input') as mock_input:
            mock_input.side_effect = EOFError()
            
            with patch('web_extractor.cli.console') as mock_console:
                # Should not raise exception
                await interactive_extract(self.settings, dry_run=True)
                
                mock_input.assert_called_once()

    @pytest.mark.asyncio
    async def test_interactive_keyboard_interrupt_handling(self):
        """Should handle KeyboardInterrupt (Ctrl+C) gracefully."""
        with patch('builtins.input') as mock_input:
            mock_input.side_effect = KeyboardInterrupt()
            
            with patch('web_extractor.cli.console') as mock_console:
                # Should not raise exception
                await interactive_extract(self.settings, dry_run=True)
                
                # Should show exit message
                mock_console.print.assert_called_with("\\n[yellow]Exiting interactive mode[/yellow]")

    @pytest.mark.asyncio
    async def test_interactive_invalid_url_handling(self):
        """Should handle invalid URLs gracefully and continue prompting."""
        with patch('builtins.input') as mock_input:
            mock_input.side_effect = ['not-a-url', 'still-not-valid', 'https://example.com', 'exit']
            
            with patch('web_extractor.cli.console') as mock_console:
                with patch('web_extractor.cli.extract_content') as mock_extract:
                    mock_extract.return_value = None
                    
                    await interactive_extract(self.settings, dry_run=True)
                    
                    # Should have prompted 4 times
                    assert mock_input.call_count == 4
                    
                    # Should have shown error messages for invalid URLs
                    error_calls = [call for call in mock_console.print.call_args_list 
                                 if 'Error' in str(call)]
                    assert len(error_calls) >= 2

    @pytest.mark.asyncio
    async def test_interactive_successful_extraction(self):
        """Should successfully extract content from valid URL in interactive mode."""
        with patch('builtins.input') as mock_input:
            mock_input.side_effect = ['https://example.com', 'exit']
            
            with patch('web_extractor.cli.extract_content') as mock_extract:
                mock_extract.return_value = None
                
                await interactive_extract(self.settings, dry_run=False)
                
                # Should have called extract_content once with the URL
                mock_extract.assert_called_once()
                args, kwargs = mock_extract.call_args
                assert args[0] == 'https://example.com'

    @pytest.mark.asyncio
    async def test_interactive_extraction_error_handling(self):
        """Should handle extraction errors gracefully and continue prompting."""
        with patch('builtins.input') as mock_input:
            mock_input.side_effect = ['https://example.com', 'exit']
            
            with patch('web_extractor.cli.extract_content') as mock_extract:
                mock_extract.side_effect = Exception("Extraction failed")
                
                with patch('web_extractor.cli.console') as mock_console:
                    await interactive_extract(self.settings, dry_run=False)
                    
                    # Should show error message but continue
                    error_calls = [call for call in mock_console.print.call_args_list
                                 if 'Error' in str(call)]
                    assert len(error_calls) >= 1


class TestCLIUsesExtractionService:
    """CLI should delegate to ExtractionService, not smart_handler directly."""

    @pytest.mark.asyncio
    async def test_extract_content_uses_extraction_service(self, make_extraction_result):
        """extract_content should call ExtractionService.extract_with_metadata()."""
        from web_extractor.cli import extract_content

        expected_result = make_extraction_result(content="Service result")
        mock_metadata = {
            "extraction_successful": True,
            "final_method": "trafilatura",
            "methods_tried": ["trafilatura"],
            "content_type": "general_web",
            "quality_analysis": {"word_count": 200, "level": "good", "score": 0.8},
        }

        with patch("web_extractor.cli.ExtractionService") as MockService:
            mock_instance = MockService.return_value
            mock_instance.extract_with_metadata = AsyncMock(
                return_value=(expected_result, mock_metadata)
            )
            mock_instance.get_summary.return_value = "✅ Success"
            mock_instance.get_stats.return_value = {"message": "No extractions yet"}

            with patch("web_extractor.utils.dns_validation.dns_validator") as mock_dns:
                mock_dns.validate_domain_sync.return_value = True

                with patch("web_extractor.utils.markdown.save_markdown_file") as mock_save:
                    mock_save.return_value = Path("/tmp/test.md")

                    with patch("web_extractor.cli.console"):
                        settings = Settings()
                        result = await extract_content("https://example.com", settings, dry_run=False)

            mock_instance.extract_with_metadata.assert_called_once()

    @pytest.mark.asyncio
    async def test_extract_content_uses_service_get_summary(self, make_extraction_result):
        """extract_content should call service.get_summary() for display."""
        from web_extractor.cli import extract_content

        expected_result = make_extraction_result(content="Summary test")
        mock_metadata = {
            "extraction_successful": True,
            "final_method": "trafilatura",
            "methods_tried": ["trafilatura"],
            "content_type": "general_web",
            "quality_analysis": {"word_count": 300, "level": "good", "score": 0.85},
        }

        with patch("web_extractor.cli.ExtractionService") as MockService:
            mock_instance = MockService.return_value
            mock_instance.extract_with_metadata = AsyncMock(
                return_value=(expected_result, mock_metadata)
            )
            mock_instance.get_summary.return_value = "✅ Extraction successful"
            mock_instance.get_stats.return_value = {"message": "No extractions yet"}

            with patch("web_extractor.utils.dns_validation.dns_validator") as mock_dns:
                mock_dns.validate_domain_sync.return_value = True

                with patch("web_extractor.utils.markdown.save_markdown_file") as mock_save:
                    mock_save.return_value = Path("/tmp/test.md")

                    with patch("web_extractor.cli.console"):
                        settings = Settings()
                        await extract_content("https://example.com", settings, dry_run=False)

            mock_instance.get_summary.assert_called_once_with(mock_metadata)

    def test_show_stats_uses_extraction_service(self):
        """show_stats command should call ExtractionService.get_stats()."""
        runner = CliRunner()

        with patch("web_extractor.cli.ExtractionService") as MockService:
            mock_instance = MockService.return_value
            mock_instance.get_stats.return_value = {"message": "No extractions yet"}

            with patch("web_extractor.cli.console"):
                result = runner.invoke(app, ["stats"])

            mock_instance.get_stats.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_direct_smart_handler_import_in_extract_content(self):
        """extract_content should not import smart_handler directly."""
        import inspect
        from web_extractor.cli import extract_content

        source = inspect.getsource(extract_content)
        assert "smart_handler" not in source, (
            "extract_content still references smart_handler directly"
        )