#!/usr/bin/env python3
"""
Quick test runner for web-extractor - runs essential tests without timeouts.
"""

import subprocess
import sys
import time

def run_test(name, cmd, timeout=30):
    """Run a single test and return result."""
    print(f"🧪 Running {name}...")
    start = time.time()
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        duration = time.time() - start
        if result.returncode == 0:
            print(f"✅ {name} PASSED ({duration:.1f}s)")
            return True
        else:
            print(f"❌ {name} FAILED ({duration:.1f}s)")
            if "--verbose" in sys.argv:
                print(f"Error: {result.stderr}")
            return False
    except subprocess.TimeoutExpired:
        print(f"⏰ {name} TIMED OUT ({timeout}s)")
        return False

def main():
    print("🚀 Web-Extractor Quick Test Suite\n")
    
    tests = [
        ("Content Detection", ["python", "-m", "pytest", "tests/unit/test_content_detection.py", "-q"]),
        ("Models", ["python", "-m", "pytest", "tests/unit/test_models.py", "-q"]), 
        ("CLI", ["python", "-m", "pytest", "tests/unit/test_cli.py", "-q"]),
        ("Archive Recovery", ["python", "-m", "pytest", "tests/unit/test_archive_recovery.py", "-q"]),
        ("BrightData (Single)", ["python", "-m", "pytest", "tests/unit/test_brightdata.py::TestBrightDataExtractor::test_successful_extraction", "-q"]),
        ("Integration", ["python", "-m", "pytest", "tests/integration/", "-q"])
    ]
    
    passed = 0
    total = len(tests)
    
    for name, cmd in tests:
        if run_test(name, cmd):
            passed += 1
        print()
    
    print("=" * 50)
    print(f"RESULTS: {passed}/{total} tests passed")
    if passed == total:
        print("🎉 ALL TESTS PASSED!")
    else:
        print(f"⚠️  {total - passed} tests failed")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)