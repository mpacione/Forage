"""Command-line interface for web content extractor."""

import asyncio
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import typer
from rich.console import Console
from rich.panel import Panel

from src.config import Settings
from src.extraction_service import ExtractionService
from src.logging import get_logger, setup_logging
from src.models import ExtractionResult, ExtractionStatus, ContentMetadata, ExtractionMethod

from src.version import __version__

console = Console()


def _create_error_result(url: str, error_message: str, response_time_ms: int = 0) -> ExtractionResult:
    """Create a failed ExtractionResult for testing purposes."""
    metadata = ContentMetadata(
        url=url,
        scraped_at=datetime.now(),
        extraction_method=ExtractionMethod.TRAFILATURA,  # Default method for failures
        methods_tried=[],
        word_count=0,
        character_count=0,
        extraction_confidence=0.0
    )

    return ExtractionResult(
        metadata=metadata,
        content="",
        status=ExtractionStatus.FAILED,
        errors=[error_message],
        response_time_ms=response_time_ms
    )


app = typer.Typer(
    name="extract-web",
    help="Web Content Extractor - Extract complete text content from a website using cost-optimized BrightData fallback",
    rich_markup_mode="rich",
)

def version_callback(value: bool):
    """Handle version flag."""
    if value:
        console.print(f"[bold blue]Web Content Extractor v{__version__}[/bold blue]")
        raise typer.Exit()


def validate_url(url: str) -> str:
    """Validate URL format.

    Args:
        url: URL to validate

    Returns:
        Validated URL

    Raises:
        typer.BadParameter: If URL is invalid
    """
    try:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError("Invalid URL format")
        if parsed.scheme not in ("http", "https"):
            raise ValueError("URL must use http or https")
        return url
    except ValueError as e:
        raise typer.BadParameter(f"Invalid URL: {e}")


@app.command()
def main(
    url: Optional[str] = typer.Argument(
        None,
        help="URL to extract content from",
        callback=lambda _, value: validate_url(value) if value else None,
    ),
    output_dir: Optional[Path] = typer.Option(
        None,
        "--output-dir", "-o",
        help="Output directory for markdown files",
        file_okay=False,
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Enable verbose logging",
    ),
    no_progress: bool = typer.Option(
        False,
        "--no-progress",
        help="Disable progress bar",
    ),
    timeout: int = typer.Option(
        None,
        "--timeout",
        help="Request timeout in seconds",
        min=1,
        max=300,
    ),
    max_retries: int = typer.Option(
        None,
        "--max-retries",
        help="Maximum retry attempts",
        min=1,
        max=10,
    ),
    interactive: bool = typer.Option(
        False,
        "--interactive", "-i",
        help="Interactive mode with prompts",
    ),
    config: Optional[Path] = typer.Option(
        None,
        "--config",
        help="Custom config file path",
        exists=True,
        file_okay=True,
        dir_okay=False,
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Test extraction without saving files",
    ),
    validate_images: bool = typer.Option(
        False,
        "--validate-images",
        help="Validate social media image URLs",
    ),
    no_headless: bool = typer.Option(
        False,
        "--no-headless",
        help="Run Playwright with a visible browser (disable headless mode)",
    ),
    screenshot_on_fail: bool = typer.Option(
        False,
        "--screenshot-on-fail",
        help="Capture a screenshot to logs/screenshots when Playwright extraction fails",
    ),
    parallel_extractors: Optional[int] = typer.Option(
        None,
        "--parallel-extractors",
        help="Run up to N primary extractors in parallel per URL (1 disables parallelism; 1-3).",
    ),
    force_brightdata: bool = typer.Option(
        False,
        "--force-brightdata",
        help="Force BrightData usage regardless of quality and detection heuristics",
    ),


    version: bool = typer.Option(
        False,
        "--version",
        callback=version_callback,
        is_eager=True,
        help="Show version and exit",
    ),
) -> None:
    """Extract complete text content from a website and save as markdown."""

    try:
        # Handle missing URL
        if not url and not interactive:
            console.print("[red]Error:[/red] URL is required unless using --interactive mode")
            console.print("Use [bold]extract-web --help[/bold] for more information")
            raise typer.Exit(1)

        # Load configuration
        settings_kwargs = {}
        if config:
            settings_kwargs["_env_file"] = str(config)

        settings = Settings(**settings_kwargs)

        # Override settings with CLI arguments
        if output_dir:
            settings.output_dir = output_dir
        if verbose:
            settings.verbose = verbose
        if no_progress:
            settings.show_progress = False
        if timeout:
            settings.extraction_global_timeout = timeout  # Use the new timeout setting
        if max_retries:
            settings.max_retries = max_retries
        if validate_images:
            settings.validate_social_media_images = validate_images
        # Parallel primary extractors (guarded)
        if parallel_extractors is not None:
            try:
                n = int(parallel_extractors)
            except Exception:
                raise typer.BadParameter("--parallel-extractors must be an integer between 1 and 3")
            if n < 1 or n > 3:
                raise typer.BadParameter("--parallel-extractors must be between 1 and 3")
            settings.primary_extractors_parallel_first_n = n

        # Force BrightData if requested
        if force_brightdata:
            settings.force_brightdata = True

        # Playwright-specific overrides
        if no_headless:
            settings.playwright_headless = False
        if screenshot_on_fail:
            settings.playwright_screenshot_on_fail = True

        # Check for required URL argument
        if not url and not interactive:
            console.print("[red]Error:[/red] URL is required when not in interactive mode")
            raise typer.Exit(1)

        # Set up logging
        setup_logging(settings)
        logger = get_logger(__name__)

        # Show header
        if not settings.verbose:
            console.print(Panel(
                f"[bold blue]Web Content Extractor v{__version__}[/bold blue]\\n"
                "Extracting content using fallback chain",
                title="🌐 Web Extractor",
                border_style="blue"
            ))

        if interactive:
            asyncio.run(interactive_extract(settings, dry_run))
        else:
            result = asyncio.run(extract_content(url, settings, dry_run))
            # For CLI usage, we don't need the return value

    except KeyboardInterrupt:
        console.print("\\n[yellow]Extraction cancelled by user[/yellow]")
        raise typer.Exit(130)
    except Exception as e:
        logger = get_logger(__name__)
        logger.error("Extraction failed", error=str(e))
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


async def interactive_extract(settings: Settings, dry_run: bool = False) -> None:
    """Run interactive extraction mode.

    Args:
        settings: Application settings
        dry_run: If True, don't save files
    """
    console.print("[bold cyan]Interactive Mode[/bold cyan]")
    console.print("Enter URLs to extract (press Ctrl+C to exit)")

    while True:
        try:
            # Use lower-level input() instead of typer.prompt() for better EOF handling
            try:
                url = input("URL: ")
            except EOFError:
                # Handle EOF gracefully (Ctrl+D or pipe ending)
                console.print("\\n[blue]Goodbye![/blue]")
                break

            # Handle empty input gracefully
            url_stripped = url.strip()
            if not url_stripped:
                console.print("[yellow]Please enter a valid URL or press Ctrl+C to exit[/yellow]")
                continue

            # Check for exit commands (case insensitive)
            if url_stripped.lower() in ("exit", "quit", "q"):
                break

            # Validate URL
            try:
                validate_url(url_stripped)
            except typer.BadParameter as e:
                console.print(f"[red]Error:[/red] {e}")
                continue

            await extract_content(url_stripped, settings, dry_run)

        except KeyboardInterrupt:
            console.print("\\n[yellow]Exiting interactive mode[/yellow]")
            break
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")
            # Continue the loop even if extraction fails


async def extract_content(url: str, settings: Settings, dry_run: bool = False, timeout: Optional[float] = None) -> Optional[ExtractionResult]:
    """Extract content from a URL.

    Args:
        url: URL to extract from
        settings: Application settings
        dry_run: If True, don't save files
        timeout: Override default timeout (for testing)

    Returns:
        ExtractionResult for testing, None for CLI usage
    """
    logger = get_logger(__name__)
    logger.info("Starting extraction", url=url, dry_run=dry_run)

    if settings.verbose:
        console.print(f"[dim]Extracting content from: {url}[/dim]")

    if dry_run:
        console.print("[yellow]DRY RUN:[/yellow] Would extract content from:", url)
        console.print("[dim]No files will be saved[/dim]")
        return

    try:
        # Import here to avoid circular imports
        from src.utils.markdown import save_markdown_file, format_extraction_summary
        from src.utils.dns_validation import dns_validator

        service = ExtractionService()

        # DNS pre-validation for fast failure
        if not dns_validator.validate_domain_sync(url):
            console.print(f"[red]✗[/red] DNS validation failed for: {url}")
            console.print("[dim]Domain does not exist or is not reachable[/dim]")
            # Return failed result for testing
            return _create_error_result(url, "DNS validation failed")

        # Apply timeout (use setting or override)
        extraction_timeout = timeout if timeout is not None else settings.extraction_global_timeout

        try:
            # Show progress
            with console.status("[bold blue]Extracting content...", spinner="dots"):
                # Use smart extraction with cost-optimized BrightData fallback
                extraction_result, metadata = await asyncio.wait_for(
                    service.extract_with_metadata(url, settings),
                    timeout=extraction_timeout
                )
        except asyncio.TimeoutError:
            error_msg = f"Extraction timed out after {extraction_timeout}s"
            console.print(f"[red]✗[/red] {error_msg}")
            return _create_error_result(url, error_msg, int(extraction_timeout * 1000))

        # Apply quality validation to prevent silent failures
        if extraction_result and metadata['extraction_successful']:
            from src.models import validate_extraction_quality
            content_type = metadata.get('content_type', 'general_web')
            extraction_result = validate_extraction_quality(extraction_result, str(content_type))

            # Update metadata if validation failed the result
            if extraction_result.status == ExtractionStatus.FAILED:
                metadata['extraction_successful'] = False
                metadata['error'] = extraction_result.errors[0] if extraction_result.errors else "Quality validation failed"

        # Display results with smart summary
        if metadata['extraction_successful'] and extraction_result:
            summary = service.get_summary(metadata)
            console.print(summary)

            # Show detailed info if verbose
            if settings.verbose:
                content_type = metadata.get('content_type', 'unknown')
                console.print(f"[dim]Content type: {content_type}[/dim]")

                methods_tried = metadata.get('methods_tried', [])
                if methods_tried:
                    console.print(f"[dim]Methods tried: {' → '.join(methods_tried)}[/dim]")

                quality_analysis = metadata.get('quality_analysis')
                if quality_analysis:
                    console.print(f"[dim]Quality: {quality_analysis['level']} ({quality_analysis['score']:.2f})[/dim]")

                cost_decision = metadata.get('cost_decision')
                if cost_decision:
                    console.print(f"[dim]Decision: {cost_decision['reason']}[/dim]")

                total_time = metadata.get('total_time_ms', 0)
                console.print(f"[dim]Time: {total_time}ms[/dim]")

                # Show social media preview info if available
                if hasattr(extraction_result, 'metadata') and extraction_result.metadata.social_media_preview:
                    preview = extraction_result.metadata.social_media_preview
                    if preview.extraction_successful:
                        console.print(f"[dim]Social Media: {preview.tags_found_count} tags found, {preview.completeness_score:.1%} complete[/dim]")

                        # Show key social media data
                        social_info = []
                        if preview.og_title:
                            social_info.append(f"OG: {preview.og_title[:40]}...")
                        if preview.twitter_card:
                            social_info.append(f"Twitter: {preview.twitter_card}")
                        if preview.article_author:
                            social_info.append(f"Author: {preview.article_author}")
                        if preview.og_type:
                            social_info.append(f"Type: {preview.og_type}")

                        if social_info:
                            console.print(f"[dim]  {' | '.join(social_info[:3])}[/dim]")  # Show first 3 items
        else:
            console.print(f"[red]✗[/red] Extraction failed for: {url}")
            error_msg = metadata.get('error', "Unknown extraction failure")
            if error_msg:
                console.print(f"[red]  Error:[/red] {error_msg}")
            return _create_error_result(url, error_msg)

        # Save to file
        try:
            saved_path = save_markdown_file(extraction_result, settings.output_dir)
            console.print(f"[green]✓[/green] Saved to: [blue]{saved_path.name}[/blue]")
        except Exception as e:
            console.print(f"[red]Error saving file:[/red] {e}")
            # Still return the extraction result even if file save fails
            pass

        # Show extraction statistics if verbose
        if settings.verbose:
            stats = service.get_stats()
            if stats.get('total_extractions', 0) > 0:
                console.print(f"[dim]📊 Pipeline Stats: {stats['brightdata_usage_rate']} BrightData usage, {stats['cost_savings_rate']} cost savings[/dim]")

        # Log completion using normalized final word count from metadata
        word_count = getattr(extraction_result.metadata, "word_count", 0)
        final_method = metadata.get('final_method', 'unknown')

        logger.info("Extraction completed successfully",
                   url=url,
                   file_path=str(saved_path if 'saved_path' in locals() else 'unsaved'),
                   word_count=word_count,
                   method=final_method)

        # Return the extraction result for testing
        return extraction_result

    except Exception as e:
        logger.error("Extraction failed", url=url, error=str(e))
        console.print(f"[red]Error:[/red] {e}")
        # Return error result for testing instead of raising
        return _create_error_result(url, str(e))


@app.command("stats")
def show_stats() -> None:
    """Show extraction pipeline statistics."""
    from rich.table import Table
    from rich import box

    service = ExtractionService()
    stats = service.get_stats()

    if stats.get('message'):
        console.print(f"[yellow]{stats['message']}[/yellow]")
        return

    # Create summary table
    table = Table(title="🚀 Smart Extraction Pipeline Statistics", box=box.ROUNDED)
    table.add_column("Metric", style="bold blue")
    table.add_column("Value", style="green")

    table.add_row("Total Extractions", str(stats['total_extractions']))
    table.add_row("BrightData Usage", stats['brightdata_usage_rate'])
    table.add_row("Cost Savings Rate", stats['cost_savings_rate'])
    table.add_row("Cost Savings Count", str(stats['cost_savings_count']))
    table.add_row("Avg Quality Improvement", stats['average_quality_improvement'])

    console.print(table)

    # Show recent improvements
    recent = stats.get('recent_improvements', [])
    if recent:
        console.print("\n[bold]🏆 Recent Quality Improvements:[/bold]")
        for improvement in recent:
            url_short = improvement['url'].split('/')[-1][:40] + "..." if len(improvement['url'].split('/')[-1]) > 40 else improvement['url'].split('/')[-1]
            console.print(f"  • {url_short}: {improvement['primary_words']} → {improvement['brightdata_words']} words ({improvement['improvement_factor']:.1f}x)")


if __name__ == "__main__":
    app()