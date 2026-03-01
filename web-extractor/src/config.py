"""Configuration management using Pydantic Settings."""

from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application configuration settings."""

    # Bright Data API
    brightdata_api_key: Optional[str] = Field(default=None)
    brightdata_api_url: str = Field(default="https://api.brightdata.com")
    brightdata_timeout: float = Field(default=8.0, ge=3.0, le=60.0)  # BrightData API timeout

    # Bright Data controls
    force_brightdata: bool = Field(default=False, description="Force BrightData usage regardless of quality/detection")
    brightdata_escalate_on_blocked_or_timeout: bool = Field(
        default=True,
        description="Attempt BrightData on timeouts/blocked responses before archive recovery",
    )

    # Extraction
    max_retries: int = Field(default=3)
    backoff_base: float = Field(default=2.0)
    max_content_size: int = Field(default=10_485_760)  # 10MB

    # Playwright/browser settings
    playwright_headless: bool = Field(default=True)
    playwright_screenshot_on_fail: bool = Field(default=False)
    playwright_screenshot_dir: Path = Field(default=Path("logs/screenshots"))
    playwright_user_agent: Optional[str] = Field(default=None, description="Override default browser User-Agent")

    # Timeout settings
    extraction_global_timeout: float = Field(default=15.0, ge=1.0, le=300.0)  # Global extraction timeout
    extractor_individual_timeout: float = Field(default=5.0, ge=1.0, le=30.0)  # Per-extractor timeout
    playwright_timeout: float = Field(default=10.0, ge=3.0, le=60.0)  # Playwright-specific timeout


    # Concurrency for primary extractors (per URL)
    # Run up to N primary extractors in parallel before falling back to sequential
    # Guardrails: keep small (1–3). 1 disables parallelism.
    primary_extractors_parallel_first_n: int = Field(default=1, ge=1, le=3)

    # Quality control - LEGACY (use quality_system for new code)
    quality_threshold: float = Field(default=0.70, ge=0.0, le=1.0, deprecated=True)
    min_word_count: int = Field(default=50, deprecated=True)

    # Centralized quality system (NEW - preferred way)
    @property
    def quality_system(self):
        """Get centralized quality configuration system."""
        from src.utils.quality_thresholds import QualityThresholds
        return QualityThresholds()

    # Cost optimization
    daily_budget: float = Field(default=10.0)  # $10/day for premium extractions
    current_spending: float = Field(default=0.0)

    # Output
    output_dir: Path = Field(default=Path("output"))
    markdown_width: int = Field(default=80)

    # Logging
    log_level: str = Field(default="INFO")
    debug_log_dir: Path = Field(default=Path("logs/debug"))
    user_log_dir: Path = Field(default=Path("logs/user"))

    # UI
    show_progress: bool = Field(default=True)
    verbose: bool = Field(default=False)

    # Dead Link Recovery Settings
    enable_dead_link_recovery: bool = Field(default=True)
    recovery_timeout_seconds: int = Field(default=30, ge=5, le=300)
    max_recovery_attempts: int = Field(default=2, ge=1, le=5)

    # Archive Recovery Settings
    enable_wayback_machine: bool = Field(default=True)
    enable_archive_today: bool = Field(default=True)
    wayback_timeout_seconds: int = Field(default=15, ge=5, le=120)
    archive_today_timeout_seconds: int = Field(default=15, ge=5, le=120)

    # Recovery Caching
    cache_recovery_results: bool = Field(default=True)
    recovery_cache_ttl_hours: int = Field(default=24, ge=1, le=168)  # 1 hour to 1 week

    # Recovery Reporting
    include_recovery_info_in_output: bool = Field(default=True)
    show_recovery_progress: bool = Field(default=True)

    # Image URL Validation Settings
    validate_social_media_images: bool = Field(default=False)
    image_validation_timeout: int = Field(default=5, ge=1, le=30)
    max_image_size_mb: int = Field(default=10, ge=1, le=100)

    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "ignore",
    }