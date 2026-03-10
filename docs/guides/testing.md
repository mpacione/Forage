# 🧪 Web-Extractor Test Suite

## 🚀 **Quick Start**

### **Primary Command (Recommended)**
```bash
# From project root - fast, reliable test runner
python tests/quick_test.py
```
**Expected:** 6 test suites pass in ~30 seconds ✅

### **Comprehensive Testing**
```bash
# From project root - full systematic test runner
python tests/run_tests.py --fast

# All tests including slow timeout simulations
python tests/run_tests.py

# Verbose output with details
python tests/run_tests.py --verbose
```

## 📁 **Test Organization**

```
tests/
├── unit/                   # 370+ unit tests
│   ├── test_*.py          # Individual component tests
│   └── ...
├── integration/           # 7 integration tests
│   └── test_*.py          # End-to-end scenarios
├── pressure/              # 1000+ URL stress tests
│   ├── README.md          # Detailed pressure testing docs
│   └── run_pressure_tests.py
├── quick_test.py          # ⚡ Fast test runner (30s)
├── run_tests.py           # 🔧 Comprehensive test runner
└── README.md              # This file
```

## ⚡ **Quick Test Suite** (Development)

The `quick_test.py` script runs core functionality tests:

1. **Content Detection** (15 tests) - URL pattern matching
2. **Models** (7 tests) - Data structures and validation  
3. **CLI** (20 tests) - Command line interface
4. **Archive Recovery** (24 tests) - Archive URL handling
5. **BrightData** (1 key test) - Premium API integration
6. **Integration** (7 tests) - End-to-end functionality

**Total: ~70 core tests covering essential functionality**

## 🔧 **Comprehensive Test Runner**

The `run_tests.py` script provides systematic execution of all 370+ tests:

```bash
# Options
python tests/run_tests.py --fast          # Skip slow timeout tests (2-3 min)
python tests/run_tests.py --unit-only     # Unit tests only
python tests/run_tests.py --integration-only  # Integration tests only
python tests/run_tests.py --test "pattern"    # Run specific test pattern
python tests/run_tests.py --verbose       # Detailed output
```

## 📋 **Individual Test Commands**

For debugging or focused development:

```bash
# Individual test files (always reliable)
python -m pytest tests/unit/test_content_detection.py -v
python -m pytest tests/unit/test_archive_recovery.py -v
python -m pytest tests/unit/test_cli.py -v
python -m pytest tests/integration/ -v

# BrightData tests (excluding slow timeout simulation)
python -m pytest tests/unit/test_brightdata.py -k "not (test_network_timeout or test_http_error_429_rate_limit or test_http_error_500_server_error)" -v
```

## ⚠️ **Important: Timeout Issues**

**Problem:** Running `python -m pytest tests/` hangs after 2+ minutes due to cumulative timeout from network simulation tests.

**Solution:** Use the systematic test runners above.

- ✅ **Recommended**: `python tests/quick_test.py` (30 seconds)
- ✅ **Alternative**: `python tests/run_tests.py --fast` (2-3 minutes)
- ❌ **Avoid**: `python -m pytest tests/` (hangs after 2+ minutes)

## 📊 **Test Categories**

### **🏃‍♂️ Fast Tests** (< 30 seconds each)
- Content detection, models, CLI, config
- Most extractor tests  
- Archive recovery, URL pattern detection
- BrightData tests (excluding timeout simulation)

### **🐌 Slow Tests** (14+ seconds each)
These test retry behavior with actual network delays:
- `test_network_timeout` - Network timeout retry logic
- `test_http_error_429_rate_limit` - Rate limit retry logic
- `test_http_error_500_server_error` - Server error retry logic

### **🔄 Integration Tests** (15-20 seconds total)
- Real-world extraction scenarios
- Cross-component testing
- End-to-end functionality validation

### **💥 Pressure Tests** (Minutes to hours)
Pressure testing with 1000+ real URLs is available via `tests/pressure/run_pressure_tests.py` in the web-extractor project.

## 🛠️ **Development Workflow**

### **During Development**
```bash
# Quick validation
python tests/quick_test.py

# After making changes
python tests/run_tests.py --fast
```

### **Before Committing**
```bash
# Full validation
python tests/run_tests.py --verbose

# Or use Make targets
make test-fast
make test-full
```

### **Debugging Failed Tests**
If a test fails, run it individually with verbose output:
```bash
python -m pytest tests/unit/test_[failing_file].py -v --tb=short
```

## 📈 **Test Metrics**

### **Coverage**
- **Unit Tests**: 370+ tests covering all extractors, utilities, and core logic
- **Integration Tests**: 7 tests covering real-world scenarios  
- **Success Rate**: 100% when run systematically
- **Performance**: Fast tests complete in 30 seconds, full suite in 2-5 minutes

### **Test Performance**
- **Quick Suite**: ~30 seconds (core functionality)
- **Fast Mode**: ~2-3 minutes (excludes slow timeout tests)
- **Full Mode**: ~4-5 minutes (includes all tests)
- **Individual Files**: 0.3s - 30s each

## 🔍 **Test Infrastructure**

### **Test Runners**
- **quick_test.py**: Lightweight runner for essential tests
- **run_tests.py**: Full-featured systematic test execution
- **Make targets**: `make test`, `make test-fast`, `make test-full`

### **Recent Fixes**
- ✅ **Test Reliability Improvements** (Sept 2025): Fixed boundary condition issues, replaced flaky external URLs with reliable Python.org endpoints, resolved confidence score thresholds
- ✅ **BeautifulSoup Compatibility**: Updated deprecated `text=` parameter to `string=` for modern BeautifulSoup versions  
- ✅ **BrightData Bug**: Fixed malformed HTML handling in extractor
- ✅ **Timeout Resolution**: Isolated slow network simulation tests  
- ✅ **Systematic Execution**: Created runners to handle 370+ tests reliably
- ✅ **Documentation**: Comprehensive test guidance and troubleshooting

## 🏗️ **Architecture**

### **Test-Driven Development**
- Every feature developed using Red-Green-Refactor cycles
- 100% test coverage for business logic when run systematically
- Comprehensive mock testing for external dependencies
- Real-world URL validation for production readiness

### **Test Organization**
- **Modular**: Tests organized by component and functionality
- **Isolated**: Each test file can run independently
- **Systematic**: Custom runners prevent timeout issues
- **Comprehensive**: Unit, integration, and stress testing

## 📞 **Troubleshooting**

### **Common Issues**
1. **Tests hang**: Use systematic runners, avoid `pytest tests/`
2. **Individual test fails**: Run with `-v --tb=short` for details
3. **Import errors**: Ensure virtual environment is activated
4. **Missing dependencies**: Run `pip install -r requirements.txt`

### **Environment Setup**
```bash
# Poetry (recommended)
python3.11 -m poetry install --with dev -E javascript
python3.11 -m poetry run python -m playwright install chromium

# Or pip
python -m pip install -r requirements.txt
pip install playwright
python -m playwright install chromium
```

### **Configuration**
- **Environment variables**: Copy `.env.example` to `.env` if needed
- **API keys**: BrightData tests use mock data by default
- **Timeouts**: Configurable in test runners

---

**🎯 Key Principle**: Use systematic test execution (`quick_test.py` or `run_tests.py`) to avoid timeout issues while maintaining comprehensive coverage of all 370+ tests.