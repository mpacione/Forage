"""Main test executor for pressure testing suite."""

import asyncio
import time
import subprocess
import psutil
import signal
import json
import tempfile
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import queue
import resource
import gc

from ..datasets.url_dataset import URLTestCase, URLDataset
from ..datasets.extended_url_dataset import ExtendedURLDataset  
from ..datasets.chaos_url_dataset import ChaosURLDataset
from .test_config import PressureTestConfig, TestMode
from .test_reporter import PressureTestReporter
from src.models import ContentType


@dataclass
class TestResult:
    """Result of a single URL test."""
    url_case: URLTestCase
    success: bool
    execution_time_ms: int
    word_count: int
    confidence: float
    extraction_method: Optional[str]
    file_path: Optional[Path]
    error_message: Optional[str]
    stdout: str
    stderr: str
    exit_code: int
    memory_peak_mb: float
    cpu_usage_percent: float
    network_bytes: int
    retry_count: int
    timestamp: float
    # New social media and image validation metrics
    social_media_tags_found: int = 0
    social_media_completeness: float = 0.0
    social_media_has_og_title: bool = False
    social_media_has_og_image: bool = False
    social_media_has_canonical: bool = False
    image_validation_enabled: bool = False
    validated_images_count: int = 0
    image_validation_errors: int = 0


@dataclass
class SystemMetrics:
    """System resource metrics during test execution."""
    timestamp: float
    memory_used_mb: float
    memory_available_mb: float
    cpu_percent: float
    disk_io_read_bytes: int
    disk_io_write_bytes: int
    network_bytes_sent: int
    network_bytes_recv: int


class ResourceMonitor:
    """Monitor system resources during test execution."""
    
    def __init__(self):
        self.metrics: List[SystemMetrics] = []
        self.monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        
    def start_monitoring(self, interval_seconds: float = 1.0):
        """Start resource monitoring."""
        self.monitoring = True
        self.monitor_thread = threading.Thread(
            target=self._monitor_loop, 
            args=(interval_seconds,),
            daemon=True
        )
        self.monitor_thread.start()
        
    def stop_monitoring(self):
        """Stop resource monitoring."""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2.0)
            
    def _monitor_loop(self, interval: float):
        """Monitor resources in background thread."""
        while self.monitoring:
            try:
                # Get system metrics
                memory = psutil.virtual_memory()
                disk_io = psutil.disk_io_counters()
                network_io = psutil.net_io_counters()
                
                metric = SystemMetrics(
                    timestamp=time.time(),
                    memory_used_mb=memory.used / 1024 / 1024,
                    memory_available_mb=memory.available / 1024 / 1024,
                    cpu_percent=psutil.cpu_percent(),
                    disk_io_read_bytes=disk_io.read_bytes if disk_io else 0,
                    disk_io_write_bytes=disk_io.write_bytes if disk_io else 0,
                    network_bytes_sent=network_io.bytes_sent if network_io else 0,
                    network_bytes_recv=network_io.bytes_recv if network_io else 0,
                )
                
                self.metrics.append(metric)
                time.sleep(interval)
                
            except Exception as e:
                print(f"Resource monitoring error: {e}")
                time.sleep(interval)
                
    def get_peak_memory_mb(self) -> float:
        """Get peak memory usage during monitoring."""
        if not self.metrics:
            return 0.0
        return max(metric.memory_used_mb for metric in self.metrics)
        
    def get_average_cpu_percent(self) -> float:
        """Get average CPU usage during monitoring."""
        if not self.metrics:
            return 0.0
        return sum(metric.cpu_percent for metric in self.metrics) / len(self.metrics)


class PressureTestExecutor:
    """Executes comprehensive pressure tests against web-extractor CLI."""
    
    def __init__(self, config: PressureTestConfig):
        self.config = config
        self.reporter = PressureTestReporter(config)
        self.resource_monitor = ResourceMonitor()
        self.results: List[TestResult] = []
        self.start_time = 0.0
        self.end_time = 0.0
        # Create a unique timestamp for this test run so all files go to the same directory
        self.run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        # Clean up old output directories to prevent accumulation of thousands of files
        self._wipe_output_directory()
    
    def _cleanup_old_outputs(self):
        """Clean up pressure test output directories older than 7 days."""
        try:
            output_base = Path("tests/pressure/output")
            if not output_base.exists():
                return
            
            import shutil
            from datetime import timedelta
            
            cutoff_date = datetime.now() - timedelta(days=7)
            
            for run_dir in output_base.glob("run_*"):
                if run_dir.is_dir():
                    try:
                        # Extract timestamp from directory name: run_YYYYMMDD_HHMMSS
                        timestamp_str = run_dir.name[4:]  # Remove 'run_' prefix
                        dir_date = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                        
                        if dir_date < cutoff_date:
                            shutil.rmtree(run_dir)
                            if self.config.verbose_output:
                                print(f"   🗑️ Cleaned up old pressure test output: {run_dir}")
                    except (ValueError, OSError):
                        # Skip directories that don't match expected format or can't be removed
                        continue
                        
        except Exception:
            # Silent cleanup failure - don't interrupt testing
            pass
    
    def _wipe_output_directory(self):
        """Clean up old pressure test output directories, keeping recent ones for inspection."""
        try:
            output_base = Path("tests/pressure/output")
            if not output_base.exists():
                return
            
            import shutil
            from datetime import datetime, timedelta
            
            # Count existing run directories
            existing_runs = list(output_base.glob("run_*"))
            
            # Only clean up if there are already 5+ test runs (keep more results for investigation)
            # This prevents premature deletion during active development/debugging
            if len(existing_runs) >= 5:
                # Sort by creation time and keep the 3 most recent runs
                run_dirs_with_time = []
                for run_dir in existing_runs:
                    try:
                        # Extract timestamp from directory name: run_YYYYMMDD_HHMMSS
                        timestamp_str = run_dir.name[4:]  # Remove 'run_' prefix
                        dir_date = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                        run_dirs_with_time.append((run_dir, dir_date))
                    except (ValueError, OSError):
                        # If we can't parse the date, consider it old and mark for deletion
                        run_dirs_with_time.append((run_dir, datetime.min))
                
                # Sort by date (newest first) and keep the 3 most recent
                run_dirs_with_time.sort(key=lambda x: x[1], reverse=True)
                dirs_to_keep = [item[0] for item in run_dirs_with_time[:3]]
                dirs_to_remove = [item[0] for item in run_dirs_with_time[3:]]
                
                # Remove old directories
                removed_count = 0
                for dir_to_remove in dirs_to_remove:
                    try:
                        shutil.rmtree(dir_to_remove)
                        removed_count += 1
                    except OSError:
                        continue  # Skip if we can't remove it
                
                if self.config.verbose_output:
                    print(f"   🧹 Cleaned up {removed_count} old pressure test runs, kept {len(dirs_to_keep)} recent runs")
            elif self.config.verbose_output and existing_runs:
                print(f"   📁 Keeping all {len(existing_runs)} existing pressure test run(s) for inspection")
                
        except Exception:
            # Silent cleanup failure - don't interrupt testing
            pass
        
    def get_test_urls(self) -> List[URLTestCase]:
        """Get URLs to test based on configuration."""
        all_urls = []
        
        if self.config.test_mode == TestMode.SMOKE:
            # Quick smoke test - 10 URLs per major content type
            all_urls.extend(URLDataset.NEWS_ARTICLES[:5])
            all_urls.extend(URLDataset.ECOMMERCE[:5])
            all_urls.extend(URLDataset.YOUTUBE_VIDEOS[:5])
            all_urls.extend(URLDataset.TECHNICAL_DOCS[:10])
            all_urls.extend(ExtendedURLDataset.GITHUB_REPOSITORIES[:5])
            all_urls.extend(ExtendedURLDataset.PDF_DOCUMENTS[:3])
            
        elif self.config.test_mode == TestMode.STANDARD:
            # Standard test - most URLs except chaos
            all_urls.extend(URLDataset.get_all_urls())
            all_urls.extend(ExtendedURLDataset.get_all_extended_urls())
            
        elif self.config.test_mode == TestMode.FULL:
            # Full test - everything
            all_urls.extend(URLDataset.get_all_urls()) 
            all_urls.extend(ExtendedURLDataset.get_all_extended_urls())
            all_urls.extend(ChaosURLDataset.get_all_chaos_urls())
            
        elif self.config.test_mode == TestMode.CHAOS:
            # Chaos engineering only
            all_urls.extend(ChaosURLDataset.get_all_chaos_urls())
            
        elif self.config.test_mode == TestMode.CUSTOM:
            # Custom URLs from config
            if self.config.url_file_path and self.config.url_file_path.exists():
                all_urls.extend(self._load_urls_from_file())
            # Add programmatic custom URLs
            for url in self.config.custom_urls:
                all_urls.append(URLTestCase(
                    url=url,
                    content_type=ContentType.GENERAL_WEB,
                    expected_min_words=50,
                    expected_confidence=0.60,
                    difficulty="medium", 
                    description=f"Custom URL: {url}",
                    tags=["custom"]
                ))
                
        # Apply filters
        filtered_urls = [url for url in all_urls if self.config.should_include_url(url)]
        
        # Shuffle for better load distribution
        import random
        random.shuffle(filtered_urls)
        
        return filtered_urls
    
    def _load_urls_from_file(self) -> List[URLTestCase]:
        """Load custom URLs from file."""
        urls = []
        try:
            with open(self.config.url_file_path, 'r') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if line and not line.startswith('#'):
                        urls.append(URLTestCase(
                            url=line,
                            content_type=ContentType.GENERAL_WEB, 
                            expected_min_words=30,
                            expected_confidence=0.50,
                            difficulty="medium",
                            description=f"File URL line {line_num}",
                            tags=["file_input"]
                        ))
        except Exception as e:
            print(f"Error loading URLs from file: {e}")
            
        return urls
    
    async def execute_tests(self) -> Dict[str, Any]:
        """Execute all pressure tests and return results."""
        print(f"🚀 Starting {self.config.test_mode.value} pressure testing suite...")
        
        self.start_time = time.time()
        
        # Start resource monitoring
        if any([self.config.monitor_memory_usage, self.config.monitor_cpu_usage]):
            self.resource_monitor.start_monitoring()
            
        try:
            # Get test URLs
            test_urls = self.get_test_urls()
            print(f"📊 Testing {len(test_urls)} URLs with {self.config.max_concurrent_tests} concurrent workers")
            
            # Execute tests with controlled concurrency
            await self._execute_concurrent_tests(test_urls)
            
        finally:
            self.resource_monitor.stop_monitoring()
            self.end_time = time.time()
            
        # Generate comprehensive results
        results_summary = self._generate_results_summary()
        
        # Generate reports
        await self.reporter.generate_reports(self.results, results_summary)
        
        return results_summary
    
    async def _execute_concurrent_tests(self, test_urls: List[URLTestCase]):
        """Execute tests with controlled concurrency."""
        semaphore = asyncio.Semaphore(self.config.max_concurrent_tests)
        
        async def run_single_test(url_case: URLTestCase) -> TestResult:
            async with semaphore:
                return await self._execute_single_test(url_case)
        
        # Create tasks for all tests
        tasks = [run_single_test(url_case) for url_case in test_urls]
        
        # Execute with progress tracking
        completed = 0
        total = len(tasks)
        
        for future in asyncio.as_completed(tasks):
            result = await future
            self.results.append(result)
            completed += 1
            
            # Progress update every 10 completions or at major milestones
            if completed % 10 == 0 or completed in [1, 25, 50, 100, 250, 500]:
                success_rate = sum(1 for r in self.results if r.success) / len(self.results) * 100
                avg_time = sum(r.execution_time_ms for r in self.results) / len(self.results)
                print(f"⚡ Progress: {completed}/{total} ({completed/total*100:.1f}%) | "
                      f"Success: {success_rate:.1f}% | Avg time: {avg_time:.0f}ms")
    
    async def _execute_single_test(self, url_case: URLTestCase) -> TestResult:
        """Execute a single URL test."""
        retry_count = 0
        max_retries = self.config.max_retries if self.config.retry_failed_tests else 0
        
        # Verbose logging for test start
        if self.config.verbose_output:
            url_display = url_case.url[:100] + "..." if len(url_case.url) > 100 else url_case.url
            print(f"🔍 Testing [{url_case.content_type.value}]: {url_display}")
            if len(url_case.url) > 200:
                print(f"⚠️  WARNING: Very long URL ({len(url_case.url)} chars) - potential malformed URL test")
        
        while retry_count <= max_retries:
            try:
                result = await self._run_cli_extraction(url_case, retry_count)
                
                # Verbose logging for result
                if self.config.verbose_output:
                    status = "✅ SUCCESS" if result.success else "❌ FAILED"
                    print(f"   {status} in {result.execution_time_ms}ms - {result.word_count} words")
                    if not result.success and result.error_message:
                        print(f"   📝 Error: {result.error_message[:200]}...")
                
                # If successful or we don't retry failures, return result
                if result.success or not self.config.retry_failed_tests:
                    return result
                    
                # If failed and we have retries left, continue loop
                retry_count += 1
                if retry_count <= max_retries:
                    if self.config.verbose_output:
                        print(f"   🔄 Retrying in {1.0 * retry_count}s... (attempt {retry_count + 1}/{max_retries + 1})")
                    await asyncio.sleep(1.0 * retry_count)  # Exponential backoff
                    
            except Exception as e:
                error_details = f"Test execution error: {str(e)}"
                if self.config.verbose_output:
                    print(f"   💥 EXCEPTION: {error_details}")
                    import traceback
                    print(f"   📋 Stack trace: {traceback.format_exc()}")
                
                # Create error result
                return TestResult(
                    url_case=url_case,
                    success=False,
                    execution_time_ms=0,
                    word_count=0,
                    confidence=0.0,
                    extraction_method=None,
                    file_path=None,
                    error_message=error_details,
                    stdout="",
                    stderr=str(e),
                    exit_code=-1,
                    memory_peak_mb=0.0,
                    cpu_usage_percent=0.0,
                    network_bytes=0,
                    retry_count=retry_count,
                    timestamp=time.time()
                )
        
        # If we get here, all retries failed - return the last result
        return result
    
    async def _run_cli_extraction(self, url_case: URLTestCase, retry_count: int) -> TestResult:
        """Run the CLI extraction for a single URL."""
        start_time = time.time()
        
        # Verbose logging for CLI execution start
        if self.config.verbose_output:
            print(f"   🚀 Starting CLI extraction (attempt {retry_count + 1})")
            if len(url_case.url) > 300:
                print(f"   ⚠️  URL length: {len(url_case.url)} chars - monitoring for timeout issues")
        
        # Create persistent output directory for this test
        persistent_output_base = Path("tests/pressure/output")
        
        # Create directory structure: tests/pressure/output/run_YYYYMMDD_HHMMSS/content_type/
        content_type_dir = url_case.content_type.value.replace('_', '-')
        persistent_output_dir = persistent_output_base / f"run_{self.run_timestamp}" / content_type_dir
        persistent_output_dir.mkdir(parents=True, exist_ok=True)
        
        if self.config.verbose_output:
            print(f"   📁 Output will be saved to: {persistent_output_dir}")
        
        # Build CLI command
        cmd = [
            "python", "-m", "src.main", "main",
            url_case.url,
            "--output-dir", str(persistent_output_dir),
            "--verbose"
        ]
        
        # Add image validation flag if enabled
        if hasattr(self, 'use_image_validation') and self.use_image_validation:
            # Insert before the URL to maintain proper flag order
            cmd.insert(4, '--validate-images')
        
        # Add timeout handling
        if self.config.test_timeout_seconds:
            cmd.extend(["--timeout", str(self.config.test_timeout_seconds)])
            if self.config.verbose_output:
                print(f"   ⏰ CLI timeout set to {self.config.test_timeout_seconds}s")
        
        # Set up environment
        env = self.config.get_env_vars()
        
        # Track resource usage
        process = None
        memory_peak_mb = 0.0
        cpu_usage_percent = 0.0
        
        try:
            # Start process with resource monitoring
            if self.config.verbose_output:
                print(f"   📡 Launching subprocess: {' '.join(cmd[:4])}... [URL] {' '.join(cmd[5:])}")
            
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                cwd=Path.cwd()
            )
            
            if self.config.verbose_output:
                print(f"   🔄 Process {process.pid} started, monitoring...")
            
            # Monitor process resources with timeout
            psutil_process = psutil.Process(process.pid)
            memory_samples = []
            cpu_samples = []
            monitoring_start = time.time()
            
            # Wait for completion with resource monitoring and improved timeout
            while process.poll() is None:
                try:
                    # Check for our own timeout (more reliable than subprocess timeout)
                    elapsed = time.time() - monitoring_start
                    if elapsed > self.config.test_timeout_seconds:
                        if self.config.verbose_output:
                            print(f"   ⏰ TIMEOUT: Process exceeded {self.config.test_timeout_seconds}s, terminating...")
                        process.terminate()
                        time.sleep(2)  # Give it time to cleanup
                        if process.poll() is None:
                            if self.config.verbose_output:
                                print(f"   💀 Force killing unresponsive process...")
                            process.kill()
                        break
                    
                    memory_info = psutil_process.memory_info()
                    memory_samples.append(memory_info.rss / 1024 / 1024)  # MB
                    cpu_samples.append(psutil_process.cpu_percent())
                    await asyncio.sleep(0.1)  # Sample every 100ms
                    
                    # Verbose monitoring for long-running processes
                    if self.config.verbose_output and elapsed > 15 and int(elapsed) % 15 == 0:
                        print(f"   ⏱️  Still running... {elapsed:.0f}s elapsed, {memory_samples[-1]:.1f}MB memory")
                    
                except psutil.NoSuchProcess:
                    if self.config.verbose_output:
                        print(f"   ✅ Process completed normally")
                    break
                except Exception as e:
                    if self.config.verbose_output:
                        print(f"   ⚠️  Monitoring error: {e}")
                    # Process might have finished, continue to get results
                    break
            
            # Get final result
            try:
                stdout, stderr = process.communicate(timeout=5)  # Short timeout for reading output
            except subprocess.TimeoutExpired:
                if self.config.verbose_output:
                    print(f"   💀 Process unresponsive, force killing...")
                    process.kill()
                stdout, stderr = process.communicate()
            
            exit_code = process.returncode
            execution_time_ms = int((time.time() - start_time) * 1000)
            
            # Calculate resource usage
            memory_peak_mb = max(memory_samples) if memory_samples else 0.0
            cpu_usage_percent = sum(cpu_samples) / len(cpu_samples) if cpu_samples else 0.0
            
            if self.config.verbose_output:
                print(f"   📊 Process completed: exit_code={exit_code}, time={execution_time_ms}ms, peak_memory={memory_peak_mb:.1f}MB")
                if stderr:
                    print(f"   📝 STDERR (first 300 chars): {stderr[:300]}...")
            
            # Parse extraction results
            (success, word_count, confidence, extraction_method, file_path,
             social_media_metrics, image_validation_metrics) = await self._parse_extraction_output(
                stdout, stderr, exit_code, persistent_output_dir, url_case
            )
            
            # Additional verbose logging for parsing results
            if self.config.verbose_output:
                print(f"   📋 Parsed: success={success}, words={word_count}, confidence={confidence:.2f}, method={extraction_method}")
            
            return TestResult(
                url_case=url_case,
                success=success,
                execution_time_ms=execution_time_ms,
                word_count=word_count,
                confidence=confidence,
                extraction_method=extraction_method,
                file_path=file_path,
                error_message=stderr if not success else None,
                stdout=stdout,
                stderr=stderr,
                exit_code=exit_code,
                memory_peak_mb=memory_peak_mb,
                cpu_usage_percent=cpu_usage_percent,
                network_bytes=0,  # TODO: Implement network monitoring
                retry_count=retry_count,
                timestamp=start_time,
                # Social media metrics
                social_media_tags_found=social_media_metrics['tags_found'],
                social_media_completeness=social_media_metrics['completeness'],
                social_media_has_og_title=social_media_metrics['has_og_title'],
                social_media_has_og_image=social_media_metrics['has_og_image'],
                social_media_has_canonical=social_media_metrics['has_canonical'],
                # Image validation metrics
                image_validation_enabled=image_validation_metrics['enabled'],
                validated_images_count=image_validation_metrics['validated_count'],
                image_validation_errors=image_validation_metrics['error_count']
            )
                
        except subprocess.TimeoutExpired:
            if self.config.verbose_output:
                print(f"   ⏰ SUBPROCESS TIMEOUT after {self.config.test_timeout_seconds}s")
            if process:
                process.kill()
                process.wait()
            
            return TestResult(
                url_case=url_case,
                success=False,
                execution_time_ms=self.config.test_timeout_seconds * 1000,
                word_count=0,
                confidence=0.0,
                extraction_method=None,
                file_path=None,
                error_message=f"Subprocess timeout after {self.config.test_timeout_seconds}s",
                stdout="",
                stderr="Timeout",
                exit_code=-1,
                memory_peak_mb=memory_peak_mb,
                cpu_usage_percent=cpu_usage_percent,
                network_bytes=0,
                retry_count=retry_count,
                timestamp=start_time
            )
                
        except Exception as e:
            error_details = f"CLI execution error: {str(e)}"
            if self.config.verbose_output:
                print(f"   💥 EXCEPTION in CLI execution: {error_details}")
                import traceback
                print(f"   📋 Full traceback: {traceback.format_exc()}")
            
            return TestResult(
                url_case=url_case,
                success=False,
                execution_time_ms=int((time.time() - start_time) * 1000),
                word_count=0,
                confidence=0.0,
                extraction_method=None,
                file_path=None,
                error_message=error_details,
                stdout="",
                stderr=str(e),
                exit_code=-1,
                memory_peak_mb=memory_peak_mb,
                cpu_usage_percent=cpu_usage_percent,
                network_bytes=0,
                retry_count=retry_count,
                timestamp=start_time
            )
    
    async def _parse_extraction_output(self, stdout: str, stderr: str, exit_code: int, output_dir: Path, url_case: URLTestCase) -> Tuple[bool, int, float, Optional[str], Optional[Path], Dict[str, Any], Dict[str, Any]]:
        """Parse CLI output to extract metrics including social media and image validation."""
        import re
        
        success = exit_code == 0
        word_count = 0
        confidence = 0.0
        extraction_method = None
        file_path = None
        
        # Initialize social media metrics
        social_media_metrics = {
            'tags_found': 0,
            'completeness': 0.0,
            'has_og_title': False,
            'has_og_image': False,
            'has_canonical': False
        }
        
        # Initialize image validation metrics
        image_validation_metrics = {
            'enabled': '--validate-images' in stdout or 'Image validation:' in stdout,
            'validated_count': 0,
            'error_count': 0
        }
        
        # Extract social media metrics from stdout
        if stdout:
            # Look for social media summary line: "Social Media: 16 tags found, 100.0% complete"
            social_match = re.search(r'Social Media:\s*(\d+)\s*tags\s*found,\s*([0-9.]+)%\s*complete', stdout)
            if social_match:
                social_media_metrics['tags_found'] = int(social_match.group(1))
                social_media_metrics['completeness'] = float(social_match.group(2)) / 100.0
            
            # Look for specific OpenGraph metadata in output
            if 'OG:' in stdout and '|' in stdout:
                social_media_metrics['has_og_title'] = True
                if 'og:image' in stdout.lower() or 'image' in stdout:
                    social_media_metrics['has_og_image'] = True
            
            # Look for canonical URL presence
            if 'canonical' in stdout.lower():
                social_media_metrics['has_canonical'] = True
        
        # Look for output files
        output_files = list(output_dir.glob("*.md"))
        if output_files:
            file_path = output_files[0]  # Take first file
            
            # Parse markdown file for metadata
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                # Extract metadata from YAML front matter
                if content.startswith('---'):
                    yaml_end = content.find('---', 3)
                    if yaml_end > 0:
                        yaml_content = content[3:yaml_end]
                        
                        # Parse YAML-like content
                        lines = yaml_content.split('\n')
                        i = 0
                        while i < len(lines):
                            line = lines[i].strip()
                            
                            # Basic metadata
                            if line.startswith('word_count:'):
                                try:
                                    word_count = int(line.split(':', 1)[1].strip())
                                except (ValueError, IndexError):
                                    pass
                            elif line.startswith('extraction_confidence:'):
                                try:
                                    confidence = float(line.split(':', 1)[1].strip())
                                except (ValueError, IndexError):
                                    pass
                            elif line.startswith('extraction_method:'):
                                try:
                                    extraction_method = line.split(':', 1)[1].strip()
                                except IndexError:
                                    pass
                            
                            # Social media preview section
                            elif line.startswith('social_media_preview:'):
                                i += 1
                                # Parse social media section
                                while i < len(lines) and (lines[i].startswith('  ') or lines[i].strip() == ''):
                                    subline = lines[i].strip()
                                    if subline.startswith('og_title:') and subline != 'og_title:':
                                        social_media_metrics['has_og_title'] = True
                                    elif subline.startswith('og_image:') and subline != 'og_image:':
                                        social_media_metrics['has_og_image'] = True
                                    elif subline.startswith('canonical_url:') and subline != 'canonical_url:':
                                        social_media_metrics['has_canonical'] = True
                                    elif subline.startswith('tags_found:'):
                                        try:
                                            social_media_metrics['tags_found'] = int(subline.split(':', 1)[1].strip())
                                        except (ValueError, IndexError):
                                            pass
                                    elif subline.startswith('completeness_score:'):
                                        try:
                                            social_media_metrics['completeness'] = float(subline.split(':', 1)[1].strip())
                                        except (ValueError, IndexError):
                                            pass
                                    i += 1
                                i -= 1  # Adjust for the outer loop increment
                            
                            i += 1
                
            except Exception as e:
                if self.config.verbose_output:
                    print(f"   ⚠️ Error parsing output file {file_path}: {e}")
        
        # If no file found but CLI reported success, check stdout for basic info
        if not file_path and success:
            word_match = re.search(r'(\d+)\s+words', stdout)
            if word_match:
                word_count = int(word_match.group(1))
                
            conf_match = re.search(r'confidence[:\s]+([0-9.]+)', stdout, re.IGNORECASE)
            if conf_match:
                confidence = float(conf_match.group(1))
        
        return success, word_count, confidence, extraction_method, file_path, social_media_metrics, image_validation_metrics
    
    def _generate_results_summary(self) -> Dict[str, Any]:
        """Generate comprehensive results summary."""
        if not self.results:
            return {"error": "No test results available"}
        
        total_tests = len(self.results)
        successful_tests = sum(1 for r in self.results if r.success)
        failed_tests = total_tests - successful_tests
        
        # Performance metrics
        execution_times = [r.execution_time_ms for r in self.results if r.execution_time_ms > 0]
        avg_execution_time = sum(execution_times) / len(execution_times) if execution_times else 0
        
        # Quality metrics
        word_counts = [r.word_count for r in self.results if r.success and r.word_count > 0]
        confidences = [r.confidence for r in self.results if r.success and r.confidence > 0]
        
        avg_word_count = sum(word_counts) / len(word_counts) if word_counts else 0
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0
        
        # Resource usage metrics
        memory_peaks = [r.memory_peak_mb for r in self.results if r.memory_peak_mb > 0]
        cpu_usages = [r.cpu_usage_percent for r in self.results if r.cpu_usage_percent > 0]
        
        peak_memory = max(memory_peaks) if memory_peaks else 0
        avg_cpu_usage = sum(cpu_usages) / len(cpu_usages) if cpu_usages else 0
        
        # Content type breakdown
        content_type_stats = {}
        for result in self.results:
            ct = result.url_case.content_type.value
            if ct not in content_type_stats:
                content_type_stats[ct] = {"total": 0, "successful": 0}
            content_type_stats[ct]["total"] += 1
            if result.success:
                content_type_stats[ct]["successful"] += 1
        
        # Add success rates
        for ct_stats in content_type_stats.values():
            ct_stats["success_rate"] = ct_stats["successful"] / ct_stats["total"] if ct_stats["total"] > 0 else 0
        
        # Difficulty breakdown
        difficulty_stats = {}
        for result in self.results:
            diff = result.url_case.difficulty
            if diff not in difficulty_stats:
                difficulty_stats[diff] = {"total": 0, "successful": 0}
            difficulty_stats[diff]["total"] += 1
            if result.success:
                difficulty_stats[diff]["successful"] += 1
                
        # Add success rates
        for diff_stats in difficulty_stats.values():
            diff_stats["success_rate"] = diff_stats["successful"] / diff_stats["total"] if diff_stats["total"] > 0 else 0
        
        # Error analysis
        error_types = {}
        for result in self.results:
            if not result.success and result.error_message:
                error_msg = result.error_message[:100]  # Truncate long errors
                error_types[error_msg] = error_types.get(error_msg, 0) + 1
        
        return {
            "summary": {
                "test_mode": self.config.test_mode.value,
                "total_tests": total_tests,
                "successful_tests": successful_tests,
                "failed_tests": failed_tests,
                "success_rate": successful_tests / total_tests,
                "total_execution_time_seconds": self.end_time - self.start_time,
                "average_test_time_ms": avg_execution_time,
            },
            "quality_metrics": {
                "average_word_count": avg_word_count,
                "average_confidence": avg_confidence,
                "urls_meeting_word_threshold": sum(1 for r in self.results if r.word_count >= r.url_case.expected_min_words),
                "urls_meeting_confidence_threshold": sum(1 for r in self.results if r.confidence >= r.url_case.expected_confidence),
            },
            "social_media_metrics": {
                "urls_with_social_media": sum(1 for r in self.results if r.social_media_tags_found > 0),
                "average_social_media_tags": sum(r.social_media_tags_found for r in self.results) / len(self.results) if self.results else 0,
                "average_social_media_completeness": sum(r.social_media_completeness for r in self.results) / len(self.results) if self.results else 0,
                "urls_with_og_title": sum(1 for r in self.results if r.social_media_has_og_title),
                "urls_with_og_image": sum(1 for r in self.results if r.social_media_has_og_image),
                "urls_with_canonical": sum(1 for r in self.results if r.social_media_has_canonical),
                "high_completeness_urls": sum(1 for r in self.results if r.social_media_completeness >= 0.8),
            },
            "image_validation_metrics": {
                "tests_with_image_validation": sum(1 for r in self.results if r.image_validation_enabled),
                "total_validated_images": sum(r.validated_images_count for r in self.results),
                "total_image_validation_errors": sum(r.image_validation_errors for r in self.results),
                "successful_image_validation_rate": (
                    sum(r.validated_images_count for r in self.results) / 
                    max(1, sum(r.validated_images_count + r.image_validation_errors for r in self.results))
                ) if any(r.image_validation_enabled for r in self.results) else 0,
            },
            "performance_metrics": {
                "peak_memory_usage_mb": peak_memory,
                "average_cpu_usage_percent": avg_cpu_usage,
                "system_peak_memory_mb": self.resource_monitor.get_peak_memory_mb(),
                "system_avg_cpu_percent": self.resource_monitor.get_average_cpu_percent(),
            },
            "content_type_breakdown": content_type_stats,
            "difficulty_breakdown": difficulty_stats,
            "error_analysis": dict(sorted(error_types.items(), key=lambda x: x[1], reverse=True)[:20]),  # Top 20 errors
            "test_config": asdict(self.config),
            "timestamp": time.time(),
        }