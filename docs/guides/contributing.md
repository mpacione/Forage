# 🤝 Contributing to Web Content Extractor

Thank you for your interest in contributing! This document provides guidelines for development.

## 🏗️ Development Setup

### Prerequisites
- Python 3.11+
- Poetry (recommended) or pip
- Git

### Initial Setup
### Preferred: Makefile

```bash
# One-time setup (installs Poetry, deps incl. Playwright, and Chromium)
make bootstrap

# Run the CLI during development
make run URL=https://example.com
```


```bash
# Clone the repository
git clone <repo-url>
cd web-extractor

# Install dependencies with Poetry
python3.11 -m poetry install --with dev

# Or with pip
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install pytest pytest-asyncio pytest-mock mypy ruff black

# Set up environment
cp .env.example .env
# Edit .env with your API keys (optional)
```

## 🧪 Development Workflow

### Test-Driven Development (TDD)
This project follows **strict TDD**:

1. **Red**: Write a failing test first
2. **Green**: Write minimal code to pass the test
3. **Refactor**: Clean up code while keeping tests green

**Never write production code without a failing test demanding it.**

### Running Tests
```bash
# Fast test suite (recommended for development)
python tests/quick_test.py

# Comprehensive systematic testing
python tests/run_tests.py --fast

# Individual test files (always reliable)
python -m pytest tests/unit/test_models.py -v
python -m pytest tests/unit/test_content_detection.py -v
python -m pytest tests/integration/ -v

# Avoid running all tests together (causes timeouts)
# DON'T USE: python -m pytest tests/
```

**⚠️ Important**: The project has 460+ tests that must be run systematically to avoid timeout issues. Always use the test scripts above rather than running all tests together.

📚 **Complete test documentation**: See [tests/README.md](tests/README.md)

### Code Quality
```bash
# Type checking (must pass)
make typecheck

# Linting (must pass)
make lint

# Format code
make format

# All quality checks
make check
```

## 📁 Project Structure

```
src/
├── main.py              # Entry point
├── cli.py               # CLI interface
├── config.py            # Configuration management
├── models.py            # Pydantic data models
├── extractors/          # Content extraction methods
│   ├── base.py         # Abstract base + extraction chain
│   ├── brightdata.py   # Premium API integration
│   ├── newspaper3k.py  # News article specialist
│   ├── goose3.py       # High-precision extractor
│   ├── playwright.py   # JavaScript site automation
│   ├── youtube_transcript.py # Video caption extraction
│   ├── pdf_extractor.py # Academic paper processing
│   ├── social_media.py # Social platform content
│   ├── readability.py  # Mozilla algorithm fallback
│   └── trafilatura.py  # General purpose fallback
├── utils/              # Utilities
│   ├── content_detection.py # Smart routing logic
│   ├── markdown.py     # Output generation
│   ├── retry.py        # Retry logic with backoff
│   └── url.py          # URL validation
├── logging/            # Structured logging
└── ui/                 # Rich terminal interface
```

## 🎯 Contributing Guidelines

### Code Style
- **Python 3.11+** with type hints
- **No `any` types** - use proper typing
- **Immutable patterns** - no mutation of data
- **Pure functions** where possible
- **Early returns** instead of nested conditionals
- **No comments** - code should be self-documenting

### Testing Requirements
- **100% test coverage** for new code
- **Behavior-driven testing** - test outcomes, not implementation
- **Use factory functions** for test data with `Partial<T>` overrides
- **No mocking implementation details** - only external dependencies

### Example Test Pattern
```python
def test_extract_content_successful():
    """Should extract content and return successful result."""
    # Arrange
    url = "https://example.com"
    mock_response = get_mock_api_response(content="Test content")

    # Act
    with patch('httpx.AsyncClient.post', return_value=mock_response):
        result = await extractor.extract(url, get_mock_settings())

    # Assert
    assert result.status == ExtractionStatus.SUCCESS
    assert result.metadata.word_count > 0
    assert result.content.strip() != ""
```

### Adding New Features

1. **Write failing tests** for the desired behavior
2. **Implement minimal code** to make tests pass
3. **Refactor** if code can be improved
4. **Update documentation** if public APIs change
5. **Run all quality checks** before submitting

### Adding New Extractors

To add a new extraction method:

1. **Create extractor class** inheriting from `BaseExtractor`
2. **Implement required methods**: `extraction_method`, `extract()`
3. **Add comprehensive tests** for the extractor
4. **Update extraction chain** in `cli.py`
5. **Add to models** if new `ExtractionMethod` enum needed

Example:
```python
class CustomExtractor(BaseExtractor):
    @property
    def extraction_method(self) -> ExtractionMethod:
        return ExtractionMethod.CUSTOM

    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        # Implementation here
        pass
```

## 🐛 Debugging

### Verbose Logging
```bash
# Enable detailed logging
python3.11 -m poetry run extract-web main https://example.com --verbose

# Check log files
tail -f logs/debug/debug.log
tail -f logs/user/user.log
```

### Common Issues

**Tests failing**: Run `make format` and `make typecheck` first

**Import errors**: Ensure all `__init__.py` files are present

**Async test issues**: Use `@pytest.mark.asyncio` decorator

**Mock not working**: Mock external dependencies only, not internal logic

## 📝 Pull Request Process

1. **Create feature branch** from `main`
2. **Follow TDD** for all changes
3. **Run quality checks**: `make check`
4. **Update documentation** if needed
5. **Write clear commit messages**
6. **Submit PR** with description of behavior changes

### Commit Message Format
```
feat: add new extraction method for PDF files
fix: handle timeout errors in retry logic
docs: update API documentation
test: add edge cases for URL validation
refactor: extract common validation logic
```

## 🎯 Areas for Contribution

### High Priority
- **Additional extractors** (inscriptis, boilerpy3, requests-html)
- **Parallel extraction** (run multiple extractors simultaneously)
- **Content post-processing** (table extraction, code block formatting)
- **Performance optimizations** (caching, domain learning)

### Medium Priority
- **Output formats** (JSON, CSV, plain text)
- **Batch processing** (multiple URLs from file)
- **Content filtering** (keyword extraction, content cleaning)
- **Analytics** (extraction success tracking, domain performance)

### Documentation
- **API documentation** (docstring improvements)
- **Tutorial videos** (usage examples)
- **Performance benchmarks** (speed/quality metrics)
- **Troubleshooting guides** (common issues)
## 🚢 Release process

1. Bump version in two places:
   - src/version.py (single source of truth at runtime)
   - pyproject.toml ([tool.poetry].version for packaging)
2. Update CHANGELOG.md (if present) with noteworthy changes.
3. Run quality gate:
   ```bash
   make check
   python tests/quick_test.py
   ```
4. Build and (optional) publish:
   ```bash
   python3.11 -m poetry build
   # python3.11 -m poetry publish  # requires configured credentials
   ```
5. Tag and push:
   ```bash
   git tag -a vX.Y.Z -m "Release vX.Y.Z"
   git push origin vX.Y.Z
   ```

Note: prefer releasing from a clean main branch with CI green. Keep versions consistent between src/version.py and pyproject.toml.


## 💡 Questions?

- **Issues**: Submit bug reports with detailed reproduction steps
- **Features**: Propose new features with use cases
- **Questions**: Start a discussion for general questions

## 📄 License

By contributing, you agree that your contributions will be licensed under the MIT License.

---

**Happy extracting! 🚀**