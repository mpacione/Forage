"""Configuration for pressure testing suite."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set
from pathlib import Path
from enum import Enum
import os


class TestMode(str, Enum):
    """Test execution modes."""
    SMOKE = "smoke"           # Quick validation (~150 URLs)
    STANDARD = "standard"     # Standard testing (~500 URLs) 
    FULL = "full"            # Full pressure testing (~1000+ URLs)
    CHAOS = "chaos"          # Chaos engineering only
    CUSTOM = "custom"        # Custom URL set


class ReportFormat(str, Enum):
    """Report output formats."""
    JSON = "json"
    HTML = "html"
    MARKDOWN = "markdown"
    CONSOLE = "console"


@dataclass
class PressureTestConfig:
    """Configuration for pressure testing execution."""
    
    # Test execution settings
    test_mode: TestMode = TestMode.STANDARD
    max_concurrent_tests: int = 10
    test_timeout_seconds: int = 120
    retry_failed_tests: bool = True
    max_retries: int = 2
    
    # URL filtering
    include_content_types: Optional[Set[str]] = None
    exclude_content_types: Optional[Set[str]] = None
    include_difficulties: Optional[Set[str]] = None
    exclude_difficulties: Optional[Set[str]] = None
    include_tags: Optional[Set[str]] = None
    exclude_tags: Optional[Set[str]] = None
    
    # Custom URL sets
    custom_urls: List[str] = field(default_factory=list)
    url_file_path: Optional[Path] = None
    
    # CLI testing settings
    cli_executable: str = "python -m src.main main"
    output_dir: Path = Path("output")
    test_output_dir: Path = Path("tests/pressure/output")
    
    # Environment settings  
    use_api_key: bool = False
    api_key_env_var: str = "BRIGHTDATA_API_KEY"
    test_env_vars: Dict[str, str] = field(default_factory=dict)
    
    # Performance monitoring
    monitor_memory_usage: bool = True
    monitor_cpu_usage: bool = True
    monitor_network_usage: bool = True
    memory_limit_mb: int = 2048  # 2GB limit
    
    # Quality validation
    enforce_quality_thresholds: bool = True
    min_success_rate: float = 0.75  # 75% minimum success rate
    min_average_confidence: float = 0.60  # 60% minimum average confidence
    
    # Chaos engineering settings
    inject_network_failures: bool = False
    inject_memory_pressure: bool = False
    inject_disk_pressure: bool = False
    network_failure_rate: float = 0.1  # 10% of requests
    
    # Reporting settings
    report_formats: List[ReportFormat] = field(default_factory=lambda: [ReportFormat.CONSOLE, ReportFormat.JSON])
    report_output_dir: Path = Path("tests/pressure/reports")
    detailed_failure_analysis: bool = True
    include_performance_graphs: bool = True
    
    # Logging settings
    log_level: str = "INFO"
    log_file_path: Optional[Path] = None
    verbose_output: bool = False
    
    def __post_init__(self):
        """Validate configuration after initialization."""
        # Ensure directories exist
        self.test_output_dir.mkdir(exist_ok=True, parents=True)
        self.report_output_dir.mkdir(exist_ok=True, parents=True)
        
        # Set default URL filters based on test mode
        if self.test_mode == TestMode.SMOKE:
            self.max_concurrent_tests = 5
            self.exclude_difficulties = self.exclude_difficulties or {"chaos"}
            
        elif self.test_mode == TestMode.CHAOS:
            self.include_difficulties = {"chaos"}
            self.inject_network_failures = True
            
        elif self.test_mode == TestMode.FULL:
            self.max_concurrent_tests = 15
            self.monitor_memory_usage = True
            self.monitor_cpu_usage = True
            
        # Validate numeric settings
        if self.max_concurrent_tests < 1:
            raise ValueError("max_concurrent_tests must be at least 1")
        if not 0 <= self.min_success_rate <= 1:
            raise ValueError("min_success_rate must be between 0 and 1")
        if not 0 <= self.min_average_confidence <= 1:
            raise ValueError("min_average_confidence must be between 0 and 1")
            
    @classmethod
    def smoke_test(cls) -> "PressureTestConfig":
        """Create configuration for smoke testing."""
        return cls(
            test_mode=TestMode.SMOKE,
            max_concurrent_tests=3,
            test_timeout_seconds=60,
            exclude_difficulties={"chaos"},
            report_formats=[ReportFormat.CONSOLE],
            monitor_memory_usage=False,
            monitor_cpu_usage=False,
        )
    
    @classmethod
    def full_pressure_test(cls) -> "PressureTestConfig":
        """Create configuration for full pressure testing."""
        return cls(
            test_mode=TestMode.FULL,
            max_concurrent_tests=20,
            test_timeout_seconds=180,
            retry_failed_tests=True,
            max_retries=3,
            monitor_memory_usage=True,
            monitor_cpu_usage=True,
            monitor_network_usage=True,
            report_formats=[ReportFormat.CONSOLE, ReportFormat.JSON, ReportFormat.HTML],
            detailed_failure_analysis=True,
            include_performance_graphs=True,
        )
    
    @classmethod
    def chaos_engineering(cls) -> "PressureTestConfig":
        """Create configuration for chaos engineering tests."""
        return cls(
            test_mode=TestMode.CHAOS,
            include_difficulties={"chaos"},
            inject_network_failures=True,
            inject_memory_pressure=True,
            network_failure_rate=0.2,  # 20% failure rate
            max_concurrent_tests=5,
            test_timeout_seconds=300,  # Longer timeout for chaos tests
            min_success_rate=0.40,  # Lower success rate expected
            report_formats=[ReportFormat.CONSOLE, ReportFormat.JSON],
            detailed_failure_analysis=True,
        )
    
    @classmethod
    def content_type_focus(cls, content_types: List[str]) -> "PressureTestConfig":
        """Create configuration focused on specific content types."""
        return cls(
            test_mode=TestMode.CUSTOM,
            include_content_types=set(content_types),
            max_concurrent_tests=8,
            enforce_quality_thresholds=True,
            report_formats=[ReportFormat.CONSOLE, ReportFormat.MARKDOWN],
        )
    
    def get_env_vars(self) -> Dict[str, str]:
        """Get environment variables for test execution."""
        env_vars = os.environ.copy()
        env_vars.update(self.test_env_vars)
        
        if self.use_api_key and self.api_key_env_var in os.environ:
            env_vars[self.api_key_env_var] = os.environ[self.api_key_env_var]
        elif self.use_api_key:
            # Use empty API key to test free-tier fallback
            env_vars[self.api_key_env_var] = ""
            
        return env_vars
    
    def should_include_url(self, url_case) -> bool:
        """Check if a URL case should be included based on filters."""
        # Content type filtering
        if self.include_content_types and url_case.content_type.value not in self.include_content_types:
            return False
        if self.exclude_content_types and url_case.content_type.value in self.exclude_content_types:
            return False
            
        # Difficulty filtering
        if self.include_difficulties and url_case.difficulty not in self.include_difficulties:
            return False
        if self.exclude_difficulties and url_case.difficulty in self.exclude_difficulties:
            return False
            
        # Tag filtering
        if self.include_tags and not any(tag in self.include_tags for tag in url_case.tags):
            return False
        if self.exclude_tags and any(tag in self.exclude_tags for tag in url_case.tags):
            return False
            
        return True