"""
Fixed test runner - uses single-process architecture instead of subprocess hell.
"""

import sys
import subprocess
import time
from pathlib import Path
import argparse
import pytest


class Color:
    """ANSI color codes for terminal output."""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    END = '\033[0m'


class SingleProcessTestRunner:
    """Test runner using single-process architecture."""
    
    def __init__(self, verbose: bool = False, fast_only: bool = False):
        self.verbose = verbose
        self.fast_only = fast_only
        self.results = []
        
    def print_status(self, name: str, passed: bool, duration: float):
        """Print formatted test status."""
        duration_str = f"{duration:.2f}s"
        if passed:
            print(f"{Color.GREEN}✅ PASS{Color.END} {Color.CYAN}{name:<50}{Color.END} ({duration_str})")
        else:
            print(f"{Color.RED}❌ FAIL{Color.END} {Color.CYAN}{name:<50}{Color.END} ({duration_str})")
            
    def run_unit_tests(self):
        """Run unit tests using single pytest process."""
        print(f"{Color.BOLD}{Color.BLUE}🏃‍♂️ RUNNING UNIT TESTS{Color.END}{Color.END}\n")
        
        # Handle being run from project root or tests directory
        if Path("tests/unit").exists():
            test_path = "tests/unit/"
        else:
            test_path = "unit/"
            
        start_time = time.time()
        
        # Build pytest arguments
        args = [test_path]
        if self.verbose:
            args.append("-v")
        else:
            args.append("-q")
            
        if self.fast_only:
            # Exclude slow timeout tests
            args.extend(["-k", "not (test_network_timeout or test_http_error_429_rate_limit or test_http_error_500_server_error)"])
            
        # Run all unit tests in single subprocess (avoids pytest.main hanging)
        if self.verbose:
            # Show output in real-time for verbose mode
            result = subprocess.run(
                ["python", "-m", "pytest"] + args,
                timeout=600  # 10 minute timeout for full test suite
            )
        else:
            # Capture output for quiet mode
            result = subprocess.run(
                ["python", "-m", "pytest"] + args,
                capture_output=True,
                text=True,
                timeout=600  # 10 minute timeout for full test suite
            )
        duration = time.time() - start_time
        passed = result.returncode == 0
        
        self.results.append(("Unit Tests", passed, duration))
        self.print_status("Unit Tests", passed, duration)
        return passed
        
    def run_integration_tests(self):
        """Run integration tests."""
        print(f"\n{Color.BOLD}{Color.BLUE}🔄 RUNNING INTEGRATION TESTS{Color.END}{Color.END}\n")
        
        # Handle being run from project root or tests directory
        integration_path = "tests/integration/" if Path("tests/integration").exists() else "integration/"
        
        start_time = time.time()
        args = [integration_path]
        if self.verbose:
            args.append("-v")
        else:
            args.append("-q")
            
        result = subprocess.run(
            ["python", "-m", "pytest"] + args,
            capture_output=True,
            text=True,
            timeout=120
        )
        duration = time.time() - start_time
        passed = result.returncode == 0
        
        self.results.append(("Integration Tests", passed, duration))
        self.print_status("Integration Tests", passed, duration)
        return passed
        
    def run_specific_test(self, pattern: str):
        """Run tests matching specific pattern."""
        print(f"{Color.BOLD}{Color.BLUE}🎯 RUNNING SPECIFIC TEST: {pattern}{Color.END}{Color.END}\n")
        
        start_time = time.time()
        args = ["-k", pattern, "-v"]
        
        result = subprocess.run(
            ["python", "-m", "pytest"] + args,
            capture_output=True,
            text=True,
            timeout=120
        )
        duration = time.time() - start_time
        passed = result.returncode == 0
        
        self.results.append((f"Pattern: {pattern}", passed, duration))
        self.print_status(f"Pattern: {pattern}", passed, duration)
        return passed
        
    def run_all_tests(self):
        """Run all tests systematically."""
        print(f"{Color.BOLD}{Color.WHITE}🧪 SYSTEMATIC TEST EXECUTION{Color.END}{Color.END}")
        print(f"{Color.BOLD}{Color.WHITE}{'='*50}{Color.END}{Color.END}\n")
        
        success = True
        
        if not self.run_unit_tests():
            success = False
            
        if not self.run_integration_tests():
            success = False
            
        return success
        
    def print_summary(self):
        """Print test run summary."""
        total = len(self.results)
        passed = sum(1 for _, p, _ in self.results if p)
        failed = total - passed
        
        print(f"\n{Color.BOLD}{'='*70}{Color.END}")
        print(f"{Color.BOLD}TEST SUMMARY{Color.END}")
        print(f"{Color.BOLD}{'='*70}{Color.END}")
        
        if failed == 0:
            print(f"{Color.GREEN}🎉 ALL TESTS PASSED!{Color.END}")
        else:
            print(f"{Color.RED}⚠️  SOME TESTS FAILED{Color.END}")
            
        print(f"\nTotal: {total}")
        print(f"{Color.GREEN}Passed: {passed}{Color.END}")
        if failed > 0:
            print(f"{Color.RED}Failed: {failed}{Color.END}")
            
        total_time = sum(duration for _, _, duration in self.results)
        print(f"Total time: {total_time:.2f}s")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Fixed web-extractor test runner")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    parser.add_argument("-f", "--fast", action="store_true", help="Fast mode (skip slow tests)")
    parser.add_argument("-t", "--test", type=str, help="Run specific test pattern")
    parser.add_argument("--unit-only", action="store_true", help="Run only unit tests")
    parser.add_argument("--integration-only", action="store_true", help="Run only integration tests")
    
    args = parser.parse_args()
    
    runner = SingleProcessTestRunner(verbose=args.verbose, fast_only=args.fast)
    
    success = True
    if args.test:
        success = runner.run_specific_test(args.test)
    elif args.unit_only:
        success = runner.run_unit_tests()
    elif args.integration_only:
        success = runner.run_integration_tests()
    else:
        success = runner.run_all_tests()
        
    runner.print_summary()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()