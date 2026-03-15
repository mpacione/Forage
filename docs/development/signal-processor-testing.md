# Testing Guide

> **Audience**: Anyone who needs to run, write, or understand the test suite.

## Monorepo Test Runner

All tests across the monorepo are orchestrated via a `justfile` at the repo root. Install [just](https://github.com/casey/just) (`brew install just`) and run from `forage/`:

```bash
just test                     # All unit tests (signal-processor + web-extractor + frontend)
just test-signal-processor    # Signal processor units (~5s, 1187 tests)
just test-web-extractor       # Web extractor units (~4min, 366 tests)
just test-frontend            # Frontend vitest (~12s, 299 tests)
just test-integration         # Integration tests (requires Neo4j via testcontainers)
just test-e2e                 # E2E tests (requires Neo4j + API keys)
just test-all                 # Everything
just lint                     # Ruff across all Python projects
just typecheck                # Mypy across all Python projects
just fmt                      # Auto-format all Python projects
just check                    # Full quality gate: lint + typecheck + test
just test-coverage            # Unit tests with coverage reporting
```

### Per-project commands (from within each project directory)

```bash
# Signal processor
cd signal-processor
uv run pytest tests/unit/                          # All unit tests
uv run pytest tests/unit/ --cov=src --cov-report=term-missing  # With coverage
uv run pytest tests/unit/worker/test_dispatcher.py # Specific file
uv run pytest tests/unit/ -k "test_dispatches_signal"  # By name
uv run pytest tests/integration/ -m integration    # Integration tests
uv run pytest tests/e2e/ -m e2e                    # E2E tests
uv run pytest tests/e2e/ -m e2e --e2e-cleanup      # E2E with cleanup
uv run pytest tests/e2e/ -m reprocess              # Batch reprocess

# Standalone DB wipe (interactive confirmation required)
uv run python -m scripts.wipe_database
```

## E2E Test URL Configuration

All URLs used by E2E tests are centralized in `tests/e2e/test_urls.yaml`. When a URL goes stale (404, paywall, etc.), update the YAML file — no Python code changes needed.

The config has four collections:
- `default_url` — single URL for the main pipeline test
- `smoke_tests` — labeled URLs for the parametrized diverse-URL suite
- `batch_reprocess` — URL list for the batch reprocessing test
- `search_tests` — labeled URLs for the search & traversal test

The loader module (`tests/e2e/url_config.py`) reads the YAML and returns typed data. The `E2E_TEST_URL` env var still overrides the default URL if set.

## Test Tiers

### Unit Tests (`tests/unit/`)

**Requirements**: None (no external services needed)
**Speed**: ~1000+ tests in seconds
**What they test**: Business logic using in-memory fakes

Unit tests use `InMemorySignalRepository`, `FakeLLMClient`, and other test doubles from `tests/conftest.py`. No real Neo4j, no real LLM calls, no network access.

```
tests/unit/
├── api/                    # API endpoint behavior
├── pipeline/               # Each pipeline stage's logic
│   ├── graph/              # Relationship types, direction validation, critic
│   └── structuring/        # Vocabulary normalization
├── repositories/           # Repository contract tests
├── worker/                 # Polling, dispatching, DLQ sweep
├── llm/                    # LLM client wrapper, extractors, JSON parsing
├── fetcher/                # Content fetching, URL normalization
├── batch/                  # Batch operations
└── prompts/                # Prompt loading
```

### Integration Tests (`tests/integration/`)

**Requirements**: Docker (for testcontainers Neo4j)
**Marker**: `@pytest.mark.integration`
**What they test**: Real Neo4j queries, schema creation, graph traversal

Integration tests spin up a real Neo4j container using testcontainers. They verify that Cypher queries, constraints, indexes, and graph operations work correctly.

```
tests/integration/
├── conftest.py                     # TestContainers Neo4j setup
├── test_pipeline_e2e.py            # Pipeline with real DB
├── test_search_and_traversal.py    # Full-text search, related signals
└── test_community_detection_gds.py # GDS Leiden clustering
```

### End-to-End Tests (`tests/e2e/`)

**Requirements**: Running Neo4j, LLM API keys, Docker worker (for some tests)
**Marker**: `@pytest.mark.e2e`
**What they test**: Full pipeline from URL submission to COMPLETED status

E2E tests submit real URLs and verify they pass through all 6 pipeline stages. `test_url_pipeline.py` uses `claim_by_id` to process specific signals without competing with the Docker worker. `test_batch_reprocess.py` mirrors the production `PollingWorker.poll_batch()` pattern — batch claiming + `asyncio.gather` + semaphore — to process 35 URLs in parallel.

```
tests/e2e/
├── conftest.py                 # E2E infrastructure setup
├── test_urls.yaml              # Centralized URL config (edit here when URLs go stale)
├── url_config.py               # YAML loader module
├── helpers.py                  # E2E helper functions
├── test_url_pipeline.py        # Single URL test + 35-URL diverse suite
├── test_search_e2e.py          # Search with real data
└── test_batch_reprocess.py     # 35-URL parallel batch reprocess with HTML review cards
```

**Special marker**: `@pytest.mark.reprocess` for batch reprocess tests.

**CLI Options** (defined in `tests/e2e/conftest.py`):

| Flag | Default | Effect |
|------|---------|--------|
| `--e2e-cleanup` | off | Delete created signals and entities after each test |

By default, e2e tests **preserve all data** in Neo4j so you can inspect results, run searches, and review the graph after tests complete.

To wipe the entire database, use the standalone script: `uv run python -m scripts.wipe_database` (requires interactive confirmation).

### HTML Review Cards

E2E tests that process URLs generate HTML review cards in `e2e-output/`. Each card shows the full pipeline output for a signal: title, description, implications, entities, relationships, topics, and hero image.

```bash
# Open all generated cards in the browser
open e2e-output/*.html

# Open cards from a specific test run
open e2e-output/review/*.html    # batch reprocess cards
```

Hero images are stored at `data/hero-images/{signal_id}.{ext}` in the project root. The HTML cards use relative paths (`../data/hero-images/...`) so they resolve correctly when opened from the `e2e-output/` directory.

## Test Fixtures

All test fixtures live in `tests/conftest.py`.

### Factory Functions

```python
make_signal(overrides=None)       # Creates a Signal with sensible defaults
make_entity(overrides=None)       # Creates an Entity
make_dead_letter_entry(overrides=None)  # Creates a DeadLetterEntry
make_community(overrides=None)    # Creates a Community
```

Each accepts a `dict` of overrides to customize specific fields:

```python
signal = make_signal({"processing_status": ProcessingStatus.PENDING, "url": "https://custom.com"})
```

### In-Memory Repositories

| Fixture | What it replaces |
|---------|-----------------|
| `InMemorySignalRepository` | `Neo4jSignalRepository` |
| `InMemoryDeadLetterRepository` | `Neo4jDeadLetterRepository` |
| `InMemoryCommunityRepository` | `Neo4jCommunityRepository` |

These implement the same `Protocol` as the Neo4j versions, providing the full contract without any database:

- Atomic claiming (`claim_next_actionable`, `claim_by_id`)
- Compare-and-swap (`compare_and_swap_status`)
- Stuck signal recovery (`recover_stuck_signals`)
- Full-text search (substring match approximation)
- Graph traversal via MENTIONS simulation

### FakeLLMClient

A configurable LLM client double:
- Returns preset responses based on model/prompt patterns
- Records all calls for assertion
- Supports batch operations

## Pytest Configuration

From `pyproject.toml`:

```toml
[tool.pytest.ini_options]
minversion = "8.0"
addopts = "-ra -q --strict-markers --tb=short"
testpaths = ["tests"]
asyncio_mode = "auto"

markers = [
    "integration: marks tests that need a real Neo4j instance",
    "e2e: marks end-to-end tests requiring full infrastructure",
    "reprocess: marks batch reprocess tests (Neo4j wipe + regenerate)",
]
```

Key settings:
- **`asyncio_mode = "auto"`**: All async tests run automatically without `@pytest.mark.asyncio`
- **`--strict-markers`**: Unknown markers cause errors (catches typos)
- **`-ra -q`**: Show summary of all non-passing tests, quiet output
- **`--tb=short`**: Abbreviated tracebacks

## Coverage

```toml
[tool.coverage.run]
source = ["src"]
omit = ["*/tests/*", "*/conftest.py"]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "def __repr__",
    "raise AssertionError",
    "raise NotImplementedError",
    "if __name__ == .__main__.",
    "\\.\\.\\.",
]
```

Run with: `uv run pytest tests/unit/ --cov=src --cov-report=term-missing`

## Writing New Tests

### Pattern: Test Behavior, Not Implementation

Tests verify what the system does, not how it does it:

```python
# Good — tests business behavior
async def test_low_strength_signal_fails():
    signal = make_signal({"processing_status": ProcessingStatus.STRUCTURED})
    # ... set up LLM to return low-strength card
    result = await service.process(signal)
    assert signal.processing_status == ProcessingStatus.FAILED

# Bad — tests implementation detail
async def test_calls_llm_client_with_correct_model():
    # ... asserts on internal LLM call arguments
```

### Pattern: Use Factory Functions with Overrides

```python
# Only specify what matters for THIS test
signal = make_signal({
    "processing_status": ProcessingStatus.PENDING,
    "url": "https://example.com/test-article",
})
```

### Pattern: In-Memory Fakes over Mocks

```python
# Good — uses in-memory fake that implements the full protocol
repo = InMemorySignalRepository()
await repo.create(signal)
claimed = await repo.claim_next_actionable("test-worker")
assert claimed.processing_status == ProcessingStatus.EXTRACTING

# Avoid — mock that only verifies call arguments
mock_repo = AsyncMock()
mock_repo.claim_next_actionable.return_value = signal
```
