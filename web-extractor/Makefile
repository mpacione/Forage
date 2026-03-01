.PHONY: help install dev test test-fast test-full test-unit test-integration coverage lint format typecheck clean run interactive debug bump-version release bootstrap lock-export
SHELL := /bin/bash

# Python interpreter used to run Poetry (prefer Homebrew path to avoid venv)
HOMEBREW_PY := /opt/homebrew/bin/python3.11
PYTHON := $(if $(wildcard $(HOMEBREW_PY)),$(HOMEBREW_PY),python3.11)
POETRY := "$(PYTHON)" -m poetry
# Ensure we don't inherit an already-activated venv; keep Poetry's venv in-project
ENV := env -u VIRTUAL_ENV POETRY_VIRTUALENVS_IN_PROJECT=true

# Accept lowercase 'url' as an alias for 'URL' (convenience)
URL_ARG := $(if $(URL),$(URL),$(url))

# Help
help:
	@echo "Available targets:"
	@echo "  bootstrap        Install Poetry, deps (+Playwright), and Chromium"
	@echo "  run URL=...      Run extractor on a URL"
	@echo "  interactive      Run extractor in interactive mode"
	@echo "  debug            Run with verbose logging on example.com"
	@echo "  install          Install project dependencies"
	@echo "  dev              Install dev dependencies"
	@echo "  test             Run fast test suite"
	@echo "  test-fast        Alias for fast test suite"
	@echo "  test-full        Systematic test runner (fast mode)"
	@echo "  test-unit        Unit tests only"
	@echo "  test-integration Integration tests only"
	@echo "  coverage         Run coverage report"
	@echo "  lint             Lint with ruff"
	@echo "  format           Format with black + ruff"
	@echo "  typecheck        Type-check with mypy"
	@echo "  check            Lint, typecheck, and fast tests"
	@echo "  lock-export      Export requirements.txt from poetry.lock"
	@echo "  bump-version     Bump patch version via Poetry"
	@echo "  release          Build distributables"


# Note: Tests use systematic runners (tests/quick_test.py, tests/run_tests.py) to avoid timeout issues
# with the 460+ test suite. Direct pytest on full test suite causes 2+ minute hangs.

# Bootstrap (simplest): install Poetry, deps (+Playwright), and Chromium browser
bootstrap:
	@command -v $(PYTHON) >/dev/null 2>&1 || { \
		echo "Python 3.11 not found. Install it first (e.g., brew install python@3.11)."; \
		exit 1; \
	}
	"$(PYTHON)" -m pip install -U pip setuptools wheel poetry poetry-plugin-export
	$(ENV) $(POETRY) install -E javascript
	$(ENV) $(POETRY) run python -m playwright install chromium

# Export requirements.txt from poetry.lock
lock-export:
	$(ENV) $(POETRY) export -f requirements.txt --output requirements.txt --without-hashes


# Development
install:
	$(ENV) $(POETRY) install -E javascript

dev:
	$(ENV) $(POETRY) install --with dev -E javascript

test:
	$(ENV) $(POETRY) run python tests/quick_test.py

test-fast:
	$(ENV) $(POETRY) run python tests/quick_test.py

test-full:
	$(ENV) $(POETRY) run python tests/run_tests.py --fast

test-unit:
	$(ENV) $(POETRY) run python tests/run_tests.py --unit-only

test-integration:
	$(ENV) $(POETRY) run python tests/run_tests.py --integration-only

coverage:
	$(ENV) $(POETRY) run pytest --cov=src --cov-report=html --cov-report=term-missing

lint:
	$(ENV) $(POETRY) run ruff check src tests

format:
	$(ENV) $(POETRY) run black src tests
	$(ENV) $(POETRY) run ruff format src tests

typecheck:
	$(ENV) $(POETRY) run mypy src

clean:
	rm -rf .coverage htmlcov .pytest_cache
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

# Running
run:
	@:$(if $(URL_ARG),,$(error Usage: make run URL=https://example.com))
	$(ENV) $(POETRY) run extract-web main $(URL_ARG) -v -o ./output

interactive:
	$(ENV) $(POETRY) run extract-web main --interactive

debug:
	$(ENV) $(POETRY) run extract-web main https://example.com --verbose

# Quality checks
check: lint typecheck test-fast


# Release
bump-version:
	$(ENV) $(POETRY) version patch

release: clean check
	$(ENV) $(POETRY) build