# Forage monorepo task runner
# Usage: just <recipe>    (run `just --list` to see all recipes)

# Run all tests across the monorepo
test: test-signal-processor test-web-extractor test-frontend

# Signal processor — unit tests (fast, ~5s)
test-signal-processor:
    cd signal-processor && uv run pytest tests/unit/ -x

# Web extractor — unit tests (~4min)
test-web-extractor:
    cd web-extractor && uv run pytest tests/ -x

# Frontend — vitest (~12s)
test-frontend:
    cd frontend && npm test -- --run

# Signal processor — integration tests (requires Neo4j)
test-integration:
    cd signal-processor && uv run pytest tests/integration/ -x -v

# Signal processor — e2e tests (requires Neo4j + API keys)
test-e2e:
    cd signal-processor && uv run pytest tests/e2e/ -x -v

# Everything including integration and e2e
test-all: test test-integration test-e2e

# Run tests with coverage
test-coverage:
    cd signal-processor && uv run pytest tests/unit/ --cov=src --cov-report=term-missing
    cd web-extractor && uv run pytest tests/ --cov=web_extractor --cov-report=term-missing

# Lint all Python projects
lint:
    cd signal-processor && uv run ruff check src/ tests/
    cd web-extractor && uv run ruff check web_extractor/ tests/

# Type check all Python projects
typecheck:
    cd signal-processor && uv run mypy src/
    cd web-extractor && uv run mypy web_extractor/

# Format all Python projects
fmt:
    cd signal-processor && uv run ruff format src/ tests/
    cd web-extractor && uv run ruff format web_extractor/ tests/

# Pre-commit quality gate (lint + typecheck + test)
check: lint typecheck test
