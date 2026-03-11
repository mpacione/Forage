# Forage — Technical Design Document

Version: 0.1.0
Date: 2026-03-01
Status: DRAFT
Companion to: SIGNAL_PROCESSING_SPEC.md v0.3.0-draft

---

## 1. Monorepo Structure

```
forage/
├── docker-compose.yml              # API + worker + Neo4j
├── .env.example                    # Template for required env vars
├── .gitignore
├── README.md
│
├── web-extractor/                  # Existing project (moved from standalone repo)
│   ├── pyproject.toml              # Poetry-managed (existing)
│   ├── src/
│   └── tests/
│
├── signal-processor/               # New project
│   ├── pyproject.toml              # uv-managed
│   ├── uv.lock
│   ├── Dockerfile
│   ├── prompts/                    # Prompt templates (versioned with code)
│   │   ├── structuring/
│   │   │   ├── system_base.md
│   │   │   ├── user_template.md
│   │   │   └── overrides/
│   │   │       ├── anthropic.md
│   │   │       ├── openai.md
│   │   │       └── google.md
│   │   ├── entity_extraction/
│   │   ├── verification/
│   │   ├── implications/
│   │   └── community_descriptions/
│   ├── src/
│   │   ├── __init__.py
│   │   ├── api/                    # FastAPI routes + request/response models
│   │   │   ├── __init__.py
│   │   │   ├── app.py              # FastAPI application factory
│   │   │   ├── routes/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── signals.py      # POST /signals, GET /signals/{id}
│   │   │   │   └── health.py       # GET /health
│   │   │   └── schemas/
│   │   │       ├── __init__.py
│   │   │       ├── requests.py     # CreateSignalRequest, etc.
│   │   │       └── responses.py    # SignalResponse, SignalCardResponse, etc.
│   │   ├── worker/                 # Queue polling loop + task dispatch
│   │   │   ├── __init__.py
│   │   │   ├── main.py             # Worker entry point
│   │   │   ├── queue.py            # Poll Neo4j for signals needing processing
│   │   │   └── dispatcher.py       # Route signal to correct pipeline stage
│   │   ├── pipeline/               # Core pipeline stages
│   │   │   ├── __init__.py
│   │   │   ├── structuring/        # Stage 2: LLM structuring
│   │   │   │   ├── __init__.py
│   │   │   │   ├── service.py      # Orchestrates structuring for one signal
│   │   │   │   ├── routing.py      # Content routing by token count
│   │   │   │   ├── prompts.py      # Prompt template loading + rendering
│   │   │   │   └── postprocessing.py  # Schema validation, defaults, derived fields
│   │   │   ├── entities/           # Stage 3: GLiNER + LLM cascade
│   │   │   │   ├── __init__.py
│   │   │   │   ├── service.py      # Orchestrates entity extraction
│   │   │   │   ├── gliner.py       # Layer 1: GLiNER zero-shot NER
│   │   │   │   ├── llm_extraction.py  # Layer 2: cheap LLM relationship extraction
│   │   │   │   ├── verification.py # Layer 3: expensive LLM verification (sampled)
│   │   │   │   └── resolution.py   # Entity resolution + dedup
│   │   │   ├── graph/              # Stage 4: Neo4j ingestion + community detection
│   │   │   │   ├── __init__.py
│   │   │   │   ├── service.py      # Orchestrates graph operations
│   │   │   │   ├── ingestion.py    # Signal + entity node/edge creation
│   │   │   │   ├── communities.py  # Hierarchical Leiden + description generation
│   │   │   │   └── foresight.py    # Corpus-level metrics (novelty, diversity, etc.)
│   │   │   ├── relationships/      # Stage 5: relationship discovery
│   │   │   │   ├── __init__.py
│   │   │   │   ├── service.py      # Orchestrates relationship computation
│   │   │   │   ├── heuristics.py   # SUCCESSOR/BUILDS_ON/TENSION detection
│   │   │   │   └── expansion.py    # Single-hop + search-driven expansion
│   │   │   └── implications/       # Stage 6: two-pass implications
│   │   │       ├── __init__.py
│   │   │       └── service.py      # Pass 2 re-generation with graph context
│   │   ├── llm/                    # LLM client abstraction
│   │   │   ├── __init__.py
│   │   │   ├── client.py           # LiteLLM wrapper + retry logic
│   │   │   └── batch.py            # Batch API submission + result polling
│   │   ├── repositories/           # Neo4j data access
│   │   │   ├── __init__.py
│   │   │   ├── protocols.py        # Protocol definitions (for testing)
│   │   │   ├── signal_repository.py
│   │   │   ├── entity_repository.py
│   │   │   ├── community_repository.py
│   │   │   └── dead_letter_repository.py
│   │   ├── models/                 # Pydantic domain models
│   │   │   ├── __init__.py
│   │   │   ├── signal.py           # Signal, SignalCard, ProcessingStatus
│   │   │   ├── entity.py           # Entity, EntityRelationship
│   │   │   ├── community.py        # Community (with description, hero_image)
│   │   │   └── dead_letter.py      # DeadLetterEntry
│   │   └── config/                 # Pydantic Settings
│   │       ├── __init__.py
│   │       └── settings.py         # All configuration loaded from env
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py             # Shared fixtures, in-memory fakes
│   │   ├── unit/                   # Fast tests, in-memory fakes
│   │   │   ├── __init__.py
│   │   │   ├── pipeline/
│   │   │   │   ├── test_structuring.py
│   │   │   │   ├── test_entities.py
│   │   │   │   ├── test_graph.py
│   │   │   │   ├── test_relationships.py
│   │   │   │   └── test_implications.py
│   │   │   ├── api/
│   │   │   │   └── test_signals.py
│   │   │   └── worker/
│   │   │       └── test_dispatcher.py
│   │   └── integration/            # Real Neo4j via testcontainers
│   │       ├── __init__.py
│   │       ├── conftest.py         # Testcontainers Neo4j fixture
│   │       └── repositories/
│   │           ├── test_signal_repository.py
│   │           ├── test_entity_repository.py
│   │           └── test_vector_search.py
│   └── scripts/
│       └── batch_process.py        # CLI batch script for 14K+ URLs
│
└── shared/                         # Shared utilities
    ├── pyproject.toml              # uv-managed
    ├── src/
    │   ├── __init__.py
    │   ├── url.py                  # URL validation + normalisation
    │   ├── logging.py              # structlog configuration
    │   ├── types.py                # Common enums + branded types
    │   └── config.py               # Base settings patterns (Neo4j connection, API keys)
    └── tests/
        └── unit/
            └── test_url.py

```

---

## 2. Docker Compose

```yaml
# docker-compose.yml

services:
  neo4j:
    image: neo4j:5.26-community
    ports:
      - "7474:7474"    # Neo4j Browser (development)
      - "7687:7687"    # Bolt protocol
    environment:
      - NEO4J_AUTH=neo4j/forage-dev-password
      - NEO4J_PLUGINS=["apoc"]
      - NEO4J_dbms_security_procedures_unrestricted=apoc.*
    volumes:
      - neo4j_data:/data
      - neo4j_logs:/logs
    healthcheck:
      test: ["CMD", "neo4j", "status"]
      interval: 10s
      timeout: 5s
      retries: 5

  api:
    build:
      context: .
      dockerfile: signal-processor/Dockerfile
      target: api
    ports:
      - "8000:8000"
    environment:
      - NEO4J_URI=bolt://neo4j:7687
      - NEO4J_USER=neo4j
      - NEO4J_PASSWORD=forage-dev-password
    env_file:
      - .env
    depends_on:
      neo4j:
        condition: service_healthy
    volumes:
      - extracted_content:/data/extracted  # Shared markdown files from web-extractor

  worker:
    build:
      context: .
      dockerfile: signal-processor/Dockerfile
      target: worker
    environment:
      - NEO4J_URI=bolt://neo4j:7687
      - NEO4J_USER=neo4j
      - NEO4J_PASSWORD=forage-dev-password
    env_file:
      - .env
    depends_on:
      neo4j:
        condition: service_healthy
    volumes:
      - extracted_content:/data/extracted

volumes:
  neo4j_data:
  neo4j_logs:
  extracted_content:
```

**Multi-stage Dockerfile:**

```dockerfile
# signal-processor/Dockerfile

FROM python:3.11-slim AS base

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy dependency files
COPY signal-processor/pyproject.toml signal-processor/uv.lock ./signal-processor/
COPY shared/pyproject.toml ./shared/

# Install dependencies
RUN cd signal-processor && uv sync --frozen --no-dev

# Copy source code
COPY shared/src ./shared/src
COPY signal-processor/src ./signal-processor/src
COPY signal-processor/prompts ./signal-processor/prompts

# --- API target ---
FROM base AS api
CMD ["uv", "run", "--directory", "signal-processor", "uvicorn", "src.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

# --- Worker target ---
FROM base AS worker
CMD ["uv", "run", "--directory", "signal-processor", "python", "-m", "src.worker.main"]
```

---

## 3. API Design

### 3.1 Endpoints

```
POST   /signals              Create a signal from a URL (on-demand)
GET    /signals/{signal_id}  Get signal by ID (includes processing_status)
GET    /signals              List signals (paginated, filterable)
GET    /health               Health check (API + Neo4j connectivity)
```

### 3.2 Request/Response Contracts

**POST /signals**

```json
// Request
{
  "url": "https://www.physicalintelligence.company/blog/pi0"
}

// Response (201 Created)
{
  "signal_id": "a1b2c3d4-...",
  "processing_status": "structured",
  "card": {
    "title": "Our First Generalist Policy",
    "subtitle": "pi0: A prototype generalist robot foundation model",
    "source_domain": "physicalintelligence.company",
    "source_url": "https://www.physicalintelligence.company/blog/pi0",
    "date": "2024-10-31",
    "hero_image": "https://...",
    "topics": ["Robotics", "Machine Intelligence", "Foundation Models"],
    "sentiment": { "polarity": 0.7, "confidence": 0.8 },
    "signal_strength": 0.85,
    "maturity": "research",
    "signal_horizon_type": null,
    "effective_freshness": null,
    "description": "Physical Intelligence introduces pi0...",
    "implications": "Generalist robot policies could dramatically...",
    "shared_by": null,
    "related_signals": null
  }
}
```

Fields that require async enrichment (`signal_horizon_type`, `effective_freshness`,
`related_signals`) are `null` in the initial response. The client polls
`GET /signals/{signal_id}` to see them populate.

**GET /signals/{signal_id}**

```json
// Response (200 OK) — after enrichment completes
{
  "signal_id": "a1b2c3d4-...",
  "processing_status": "implications_enriched",
  "card": {
    "title": "Our First Generalist Policy",
    "subtitle": "pi0: A prototype generalist robot foundation model",
    "source_domain": "physicalintelligence.company",
    "source_url": "https://www.physicalintelligence.company/blog/pi0",
    "date": "2024-10-31",
    "hero_image": "https://...",
    "topics": ["Robotics", "Machine Intelligence", "Foundation Models"],
    "sentiment": { "polarity": 0.7, "confidence": 0.8 },
    "signal_strength": 0.85,
    "maturity": "research",
    "signal_horizon_type": "emerging_pattern",
    "effective_freshness": 0.65,
    "description": "Physical Intelligence introduces pi0...",
    "implications": "pi0 represents the first viable path to...",
    "shared_by": null,
    "related_signals": [
      {
        "signal_id": "e5f6g7h8-...",
        "title": "Menteebot: Natural Language Humanoid Control",
        "relationship_type": "CONVERGENCE",
        "strength": 0.78,
        "shared_entities": ["humanoid robotics"]
      }
    ]
  },
  "entities": [
    { "name": "Physical Intelligence", "type": "company", "confidence": 0.95 },
    { "name": "pi0", "type": "product", "confidence": 0.92 }
  ],
  "foresight": {
    "corpus_novelty": 0.45,
    "source_diversity": 0.3,
    "community_integration": 0.6,
    "signal_horizon_type": "emerging_pattern",
    "effective_freshness": 0.65
  }
}
```

**GET /signals**

```json
// Request: GET /signals?topic=Robotics&status=implications_enriched&limit=20&offset=0

// Response (200 OK)
{
  "signals": [ ... ],
  "total": 142,
  "limit": 20,
  "offset": 0
}
```

**GET /health**

```json
// Response (200 OK)
{
  "status": "healthy",
  "neo4j": "connected",
  "worker": "running",
  "queue_depth": 3,
  "dead_letter_count": 0
}
```

### 3.3 Error Responses

All errors follow a consistent format:

```json
{
  "error": {
    "code": "DUPLICATE_URL",
    "message": "This URL has already been processed",
    "existing_signal_id": "a1b2c3d4-..."
  }
}
```

| Code | HTTP Status | Meaning |
|------|-------------|---------|
| `DUPLICATE_URL` | 409 Conflict | URL already exists (exact URL match) |
| `DUPLICATE_CONTENT` | 409 Conflict | Different URL, same content fingerprint |
| `EXTRACTION_FAILED` | 422 Unprocessable | web-extractor couldn't get content |
| `INVALID_URL` | 400 Bad Request | Malformed URL |
| `SIGNAL_NOT_FOUND` | 404 Not Found | No signal with that ID |
| `NEO4J_UNAVAILABLE` | 503 Service Unavailable | Database connection failed |

---

## 4. Database-Backed Queue

The worker process polls Neo4j for signals that need advancing through the
pipeline. The `processing_status` field on `:Signal` nodes IS the queue.

### 4.1 Worker Polling Loop

```python
# Pseudocode — worker/polling.py

POLL_INTERVAL_SECONDS = 2.0

async def run_worker(settings: Settings):
    neo4j_driver = create_neo4j_driver(settings)
    dispatcher = PipelineDispatcher(settings, neo4j_driver)

    while not shutdown_requested:
        signal = await signal_repo.claim_next_actionable(worker_id)
        if signal is not None:
            should_halt = await dispatcher.dispatch(signal)
            if should_halt:
                logger.critical("auth_error_detected_halting")
                request_shutdown()
        else:
            await asyncio.sleep(POLL_INTERVAL_SECONDS)

        # Periodically sweep DLQ for retryable entries
        if time_since_last_sweep > DLQ_SWEEP_INTERVAL:
            await sweep_once()
```

### 4.2 Queue Query

```cypher
// Fetch the oldest signal that needs processing.
// Actionable states: completed stages waiting for the next stage.
// Ordering by extracted_at ensures FIFO within each status.

MATCH (s:Signal)
WHERE s.processing_status IN [
  "pending",              // Needs content fetching
  "extracted",            // Needs structuring
  "structured",           // Needs entity extraction
  "entities_resolved",    // Needs graph linking
  "graph_linked",         // Needs implications enrichment
  "implications_enriched" // Needs image generation
]
RETURN s
ORDER BY s.extracted_at ASC
LIMIT 1
```

### 4.3 Dispatcher Logic

```python
# Pseudocode — worker/dispatcher.py

def _classify_error(exc: Exception) -> ErrorType:
    if isinstance(exc, (LLMAuthError, LLMBadRequestError)):
        return ErrorType.NON_RETRYABLE
    return ErrorType.RETRYABLE

STATUS_TO_STAGE = {
    "pending": ("content_fetching", content_fetching_service.process),
    "extracted": ("structuring", structuring_service.process),
    "structured": ("entity_extracting", entity_service.process),
    "entities_resolved": ("graph_linking", graph_service.process),
    "graph_linked": ("implications_enriching", implications_service.process),
    "implications_enriched": ("image_generating", image_generation_service.process),
}

async def dispatch(self, signal: Signal) -> bool:
    """Returns True if auth error detected (halt recommended)."""
    status = signal.processing_status
    original_status = IN_PROGRESS_TO_ACTIONABLE.get(status)
    if original_status is None or original_status not in self._stage_functions:
        return False

    stage_fn = self._stage_functions[original_status]

    try:
        await stage_fn(signal)
    except Exception as exc:
        error_type = _classify_error(exc)
        await self.signal_repo.compare_and_swap_status(
            signal.id, status, "failed"
        )
        await self.signal_repo.set_failure_info(
            signal.id,
            failure_stage=status,
            failure_message=str(exc),
        )
        await self.dead_letter_repo.create(DeadLetterEntry(
            url=signal.url,
            stage=status,
            error_type=error_type,
            error_message=str(exc),
        ))
        return isinstance(exc, LLMAuthError)

    return False
```

### 4.4 Preventing Double-Processing

When a worker claims a signal (transitions to an `-ing` state), the queue
query no longer returns it because `-ing` states are not in the
`WHERE s.processing_status IN [...]` list. This prevents a second worker
(if we ever scale to multiple) from picking up the same signal.

For single-worker deployment, this is inherently safe. For multi-worker,
the status update would need a compare-and-swap (optimistic lock):

```cypher
MATCH (s:Signal {id: $signal_id, processing_status: $expected_status})
SET s.processing_status = $new_status
RETURN count(s) AS updated
```

If `updated = 0`, another worker claimed it first — skip and poll again.

---

## 5. Interface Abstractions + Testing Strategy

### 5.1 Protocol Definitions

Every external dependency has a protocol (Python `Protocol` class) that
defines the contract. Production uses real implementations. Tests use
in-memory fakes.

```python
# repositories/protocols.py

from typing import Protocol

class SignalRepository(Protocol):
    async def create(self, signal: Signal) -> str: ...
    async def get_by_id(self, signal_id: str) -> Signal | None: ...
    async def get_by_url(self, url: str) -> Signal | None: ...
    async def get_by_content_fingerprint(self, fingerprint: str) -> Signal | None: ...
    async def update_status(self, signal_id: str, status: str) -> None: ...
    async def list_signals(self, filters: SignalFilters) -> PaginatedResult[Signal]: ...
    async def fetch_next_actionable(self) -> Signal | None: ...

class EntityRepository(Protocol):
    async def create(self, entity: Entity) -> str: ...
    async def find_by_name(self, name: str) -> Entity | None: ...
    async def find_similar_by_embedding(self, embedding: list[float], threshold: float) -> list[Entity]: ...
    async def merge_descriptions(self, entity_id: str, new_description: str) -> None: ...

class LLMClient(Protocol):
    async def complete(self, model: str, messages: list[dict], response_format: type) -> LLMResponse: ...
    async def complete_batch(self, requests: list[BatchRequest]) -> str: ...  # Returns batch_id
    async def get_batch_results(self, batch_id: str) -> list[LLMResponse] | None: ...

class DeadLetterRepository(Protocol):
    async def create(self, entry: DeadLetterEntry) -> str: ...
    async def list_retryable(self) -> list[DeadLetterEntry]: ...
    async def mark_retried(self, entry_id: str) -> None: ...
```

### 5.2 In-Memory Fakes (Unit Tests)

```python
# tests/conftest.py

class InMemorySignalRepository:
    def __init__(self):
        self._signals: dict[str, Signal] = {}

    async def create(self, signal: Signal) -> str:
        signal_id = str(uuid4())
        self._signals[signal_id] = signal
        return signal_id

    async def get_by_id(self, signal_id: str) -> Signal | None:
        return self._signals.get(signal_id)

    async def get_by_url(self, url: str) -> Signal | None:
        return next(
            (s for s in self._signals.values() if s.url == url),
            None,
        )

    async def get_by_content_fingerprint(self, fingerprint: str) -> Signal | None:
        return next(
            (s for s in self._signals.values() if s.content_fingerprint == fingerprint),
            None,
        )

    # ... etc


class FakeLLMClient:
    def __init__(
        self,
        responses: dict[str, LLMResponse] | None = None,
        error: Exception | None = None,
    ):
        self._responses = responses or {}
        self._error = error
        self._default_response: LLMResponse | None = None
        self.calls: list[dict] = []  # Record calls for assertion

    async def complete(self, model: str, messages: list[dict], response_format: type) -> LLMResponse:
        self.calls.append({"model": model, "messages": messages})
        if self._error is not None:
            raise self._error
        key = messages[-1]["content"][:100]  # Use first 100 chars as lookup key
        if key in self._responses:
            return self._responses[key]
        if self._default_response is not None:
            return self._default_response
        return LLMResponse(content="{}", model=model)
```

### 5.3 Testcontainers (Integration Tests)

```python
# tests/integration/conftest.py

import pytest
from testcontainers.neo4j import Neo4jContainer

@pytest.fixture(scope="session")
def neo4j_container():
    with Neo4jContainer("neo4j:5.26-community") as container:
        yield container

@pytest.fixture
async def neo4j_driver(neo4j_container):
    from neo4j import AsyncGraphDatabase
    driver = AsyncGraphDatabase.driver(
        neo4j_container.get_connection_url(),
        auth=("neo4j", "test"),
    )
    yield driver
    # Clean up after each test
    async with driver.session() as session:
        await session.run("MATCH (n) DETACH DELETE n")
    await driver.close()

@pytest.fixture
async def signal_repository(neo4j_driver):
    from src.repositories.signal_repository import Neo4jSignalRepository
    return Neo4jSignalRepository(neo4j_driver)
```

### 5.4 Test Organisation Principles

- **Unit tests** (`tests/unit/`): test pipeline behaviour through service-level
  public APIs. Use in-memory fakes for all repositories and a fake LLM client.
  Run in <10 seconds. These are the primary TDD loop.

- **Integration tests** (`tests/integration/`): verify that Neo4j Cypher queries,
  vector indexes, and transaction logic work against a real database. Run in
  ~30-60 seconds (container startup). Run before commit and in CI.

- **Tests are never modified to make them pass.** If a test fails, the production
  code changes. If a test is wrong (testing the wrong behaviour), it is deleted
  and a new correct test is written — not edited to match the implementation.

- **Test data factories** use Pydantic models directly:

```python
# tests/conftest.py

def make_signal(overrides: dict | None = None) -> Signal:
    defaults = {
        "url": "https://example.com/article",
        "domain": "example.com",
        "raw_markdown": "# Test Article\n\nThis is test content.",
        "raw_word_count": 6,
        "raw_token_count": 8,
        "content_fingerprint": "abc123",
        "source_type": "user_submitted",
        "processing_status": "extracted",
    }
    if overrides:
        defaults.update(overrides)
    return Signal(**defaults)


def make_entity(overrides: dict | None = None) -> Entity:
    defaults = {
        "name": "Test Entity",
        "type": "technology",
        "description": "A test entity for unit tests",
        "mention_count": 1,
    }
    if overrides:
        defaults.update(overrides)
    return Entity(**defaults)
```

---

## 6. Configuration

### 6.1 Pydantic Settings

```python
# config/settings.py

from pydantic_settings import BaseSettings

class Neo4jSettings(BaseSettings):
    uri: str = "bolt://localhost:7687"
    user: str = "neo4j"
    password: str = "forage-dev-password"

    model_config = {"env_prefix": "NEO4J_"}

class LLMSettings(BaseSettings):
    default_model: str = "claude-haiku-4-20250414"
    long_context_model: str = "gemini/gemini-2.5-flash"
    verification_model: str = "claude-sonnet-4-20250514"
    implications_model: str = "claude-sonnet-4-20250514"

    anthropic_api_key: str = ""
    openai_api_key: str = ""
    google_api_key: str = ""

    structuring_timeout_seconds: int = 60
    entity_extraction_timeout_seconds: int = 120

    model_config = {"env_prefix": "LLM_"}

class WorkerSettings(BaseSettings):
    poll_interval_seconds: float = 2.0
    max_retries: int = 4
    dlq_sweep_interval_seconds: float = 300.0  # 5 minutes

    model_config = {"env_prefix": "WORKER_"}

class PipelineSettings(BaseSettings):
    verification_threshold_words: int = 100
    global_quality_floor_words: int = 30
    content_dedup_word_count: int = 500
    community_detection_signal_threshold: int = 100
    edge_pruning_signal_count_low: int = 1000
    edge_pruning_signal_count_high: int = 10000
    max_cluster_size: int = 10
    entity_similarity_threshold: float = 0.85

    model_config = {"env_prefix": "PIPELINE_"}

class Settings(BaseSettings):
    neo4j: Neo4jSettings = Neo4jSettings()
    llm: LLMSettings = LLMSettings()
    worker: WorkerSettings = WorkerSettings()
    pipeline: PipelineSettings = PipelineSettings()

    debug: bool = False
    log_level: str = "INFO"
    extracted_content_path: str = "/data/extracted"
```

### 6.2 Environment Variables

```bash
# .env.example

# --- Neo4j ---
NEO4J_URI=bolt://neo4j:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=forage-dev-password

# --- LLM API Keys ---
LLM_ANTHROPIC_API_KEY=sk-ant-...
LLM_OPENAI_API_KEY=sk-...
LLM_GOOGLE_API_KEY=AIza...

# --- Worker ---
WORKER_POLL_INTERVAL_SECONDS=2.0

# --- General ---
LOG_LEVEL=INFO
DEBUG=false
```

---

## 7. Neo4j Schema + Indexes

### 7.1 Constraints and Indexes

Applied on startup via a migration script or application initialization:

```cypher
// Uniqueness constraints
CREATE CONSTRAINT signal_id IF NOT EXISTS FOR (s:Signal) REQUIRE s.id IS UNIQUE;
CREATE CONSTRAINT signal_url IF NOT EXISTS FOR (s:Signal) REQUIRE s.url IS UNIQUE;
CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE;
CREATE CONSTRAINT community_id IF NOT EXISTS FOR (c:Community) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT topic_name IF NOT EXISTS FOR (t:Topic) REQUIRE t.name IS UNIQUE;
CREATE CONSTRAINT dead_letter_id IF NOT EXISTS FOR (d:DeadLetter) REQUIRE d.id IS UNIQUE;

// Performance indexes
CREATE INDEX signal_status IF NOT EXISTS FOR (s:Signal) ON (s.processing_status);
CREATE INDEX signal_fingerprint IF NOT EXISTS FOR (s:Signal) ON (s.content_fingerprint);
CREATE INDEX signal_extracted_at IF NOT EXISTS FOR (s:Signal) ON (s.extracted_at);
CREATE INDEX signal_primary_topic IF NOT EXISTS FOR (s:Signal) ON (s.primary_topic);
CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.name);

// Full-text search index (for search-driven expansion)
CREATE FULLTEXT INDEX signal_text IF NOT EXISTS
  FOR (s:Signal)
  ON EACH [s.title, s.description, s.implications];

// Vector index (replaces FAISS — for entity resolution + similarity search)
CREATE VECTOR INDEX entity_embeddings IF NOT EXISTS
  FOR (e:Entity)
  ON (e.embedding)
  OPTIONS {
    indexConfig: {
      `vector.dimensions`: 384,
      `vector.similarity_function`: 'cosine'
    }
  };
```

### 7.2 Vector Search Query

Replaces FAISS for entity resolution:

```cypher
// Find similar entities by embedding
CALL db.index.vector.queryNodes(
  'entity_embeddings',   // index name
  10,                    // top K results
  $query_embedding       // float[] parameter
)
YIELD node, score
WHERE score >= $threshold
RETURN node.id, node.name, node.type, score
```

---

## 8. Batch Processing Script

```python
# Pseudocode — scripts/batch_process.py

"""
Usage: uv run python -m scripts.batch_process --input urls.csv --mode batch

Reads URLs from CSV/JSON, inserts them as signals with processing_status="extracted",
and optionally submits LLM structuring via batch API.
"""

async def batch_process(input_file: str, mode: str):
    settings = Settings()
    neo4j_driver = create_neo4j_driver(settings.neo4j)
    signal_repo = Neo4jSignalRepository(neo4j_driver)

    urls = load_urls(input_file)

    # Step 1: Dedup against existing signals
    new_urls = []
    for url in urls:
        existing = await signal_repo.get_by_url(url)
        if existing is None:
            new_urls.append(url)

    # Step 2: Run web-extractor on each URL (or read existing markdown files)
    for url in new_urls:
        markdown_path = find_extracted_markdown(url, settings.extracted_content_path)
        if markdown_path is None:
            # URL not yet extracted — skip or run web-extractor
            continue

        raw_content = read_markdown(markdown_path)
        signal = create_signal_from_extraction(url, raw_content)
        await signal_repo.create(signal)
        # Signal is now in "extracted" state — worker will pick it up

    # Step 3 (optional): If using batch LLM API, submit structuring calls
    if mode == "batch":
        extracted_signals = await signal_repo.list_by_status("extracted")
        batch_requests = [
            build_structuring_request(signal)
            for signal in extracted_signals
        ]
        llm_client = LiteLLMClient(settings.llm)
        batch_id = await llm_client.complete_batch(batch_requests)
        print(f"Batch submitted: {batch_id}")
        print(f"Check results with: uv run python -m scripts.batch_process --check {batch_id}")
```

---

## 9. On-Demand Request Flow

End-to-end flow for `POST /signals`:

```
Client                    API                      Neo4j                Worker
  |                        |                         |                    |
  |  POST /signals {url}   |                         |                    |
  |----------------------->|                         |                    |
  |                        |  Check URL duplicate    |                    |
  |                        |------------------------>|                    |
  |                        |  Check fingerprint dup  |                    |
  |                        |------------------------>|                    |
  |                        |                         |                    |
  |                        |  Run web-extractor      |                    |
  |                        |  (inline, <5s)          |                    |
  |                        |                         |                    |
  |                        |  Count tokens (tiktoken)|                    |
  |                        |  Route to model         |                    |
  |                        |  LLM structuring call   |                    |
  |                        |  (sync, <20s)           |                    |
  |                        |                         |                    |
  |                        |  Create :Signal node    |                    |
  |                        |  status="structured"    |                    |
  |                        |------------------------>|                    |
  |                        |                         |                    |
  |  201 {signal_id, card} |                         |                    |
  |<-----------------------|                         |                    |
  |                        |                         |                    |
  |                        |                         |  Poll: find        |
  |                        |                         |  "structured"      |
  |                        |                         |<-------------------|
  |                        |                         |                    |
  |                        |                         |  Claim: set        |
  |                        |                         |  "entity_extracting"|
  |                        |                         |<-------------------|
  |                        |                         |                    |
  |                        |                         |  GLiNER + LLM      |
  |                        |                         |  entity extraction |
  |                        |                         |                    |
  |  GET /signals/{id}     |                         |                    |
  |----------------------->|  Read signal            |                    |
  |                        |------------------------>|                    |
  |  200 {status:          |                         |                    |
  |   "entity_extracting"} |                         |                    |
  |<-----------------------|                         |                    |
  |                        |                         |                    |
  |          ...polling continues...                 |                    |
  |                        |                         |                    |
  |  GET /signals/{id}     |                         |                    |
  |----------------------->|  Read signal            |                    |
  |                        |------------------------>|                    |
  |  200 {status:          |                         |                    |
  |   "implications_       |                         |                    |
  |    enriched",          |                         |                    |
  |   full card + entities |                         |                    |
  |   + foresight + related}                         |                    |
  |<-----------------------|                         |                    |
```

---

## 10. Dependency Summary

### signal-processor

| Dependency | Purpose | Category |
|------------|---------|----------|
| fastapi | REST API framework | Core |
| uvicorn | ASGI server | Core |
| pydantic | Domain models + validation | Core |
| pydantic-settings | Configuration from env | Core |
| neo4j | Async Neo4j driver | Core |
| litellm | Unified LLM client | Core |
| tiktoken | Token counting (cl100k_base) | Core |
| structlog | Structured logging | Core |
| httpx | HTTP client (web-extractor integration) | Core |
| gliner | Zero-shot NER (entity extraction) | Pipeline |
| graspologic | Hierarchical Leiden community detection | Pipeline |
| networkx | Graph construction for community detection | Pipeline |
| numpy | Embedding operations | Pipeline |
| pytest | Test framework | Dev |
| pytest-asyncio | Async test support | Dev |
| pytest-cov | Coverage reporting | Dev |
| testcontainers | Real Neo4j in integration tests | Dev |
| ruff | Linting + formatting | Dev |
| mypy | Type checking | Dev |

### shared

| Dependency | Purpose |
|------------|---------|
| pydantic | Shared types |
| pydantic-settings | Base config patterns |
| structlog | Logging config |

---

## 11. Development Workflow

### 11.1 Local Development (Without Docker)

```bash
# Start Neo4j in Docker (standalone)
docker run -d --name forage-neo4j \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/forage-dev-password \
  neo4j:5.26-community

# Set up signal-processor
cd signal-processor
uv sync

# Run API
uv run uvicorn src.api.app:create_app --factory --reload --port 8000

# Run worker (separate terminal)
uv run python -m src.worker.main

# Run tests
uv run pytest tests/unit -v                     # Fast, no external deps
uv run pytest tests/integration -v              # Needs Docker for testcontainers
uv run pytest --cov=src --cov-report=term       # Coverage report
```

### 11.2 Full Stack (Docker Compose)

```bash
# Start everything
docker compose up --build

# Run tests inside container
docker compose exec api uv run pytest tests/unit -v

# View Neo4j browser
open http://localhost:7474

# Hit the API
curl -X POST http://localhost:8000/signals \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com/article"}'
```

### 11.3 TDD Cycle

Every feature follows Red-Green-Refactor strictly:

1. **Red:** Write a failing test in `tests/unit/` that describes the desired
   behaviour. Run it. Watch it fail. No production code exists yet.

2. **Green:** Write the minimum production code to make the test pass.
   No more, no less.

3. **Refactor:** Assess the code. If it can be improved (clearer names,
   extracted functions, removed duplication of knowledge), refactor while
   keeping tests green. If the code is already clean, move on.

4. **Commit:** Each Red-Green-Refactor cycle produces a commit.

**The test is never modified to make it pass.** If a test is wrong, it is
deleted and replaced with a correct test — not edited to match the current
implementation.

---

## 12. Decision Log

| # | Decision | Choice | Rationale |
|---|----------|--------|-----------|
| 1 | Monorepo structure | `forage/` root with web-extractor + signal-processor + shared | Tight coupling, single developer, atomic commits |
| 2 | web-extractor integration | Physically moved (not submodule) | Submodules add friction for no benefit at this scale |
| 3 | API framework | FastAPI | Async-native, Pydantic integration, industry standard |
| 4 | API surface | REST only, CLI for batch | Canvas UI needs HTTP; batch uses different LLM APIs |
| 5 | Async enrichment | Database-backed queue (processing_status state machine) | Already designed in spec, zero extra dependencies |
| 6 | Queue worker | Separate process | Clean separation, independent scaling |
| 7 | On-demand updates | Polling (GET /signals/{id}) | Simple, sufficient at current scale |
| 8 | Neo4j deployment | Docker container | Full control, no node limits, localhost latency |
| 9 | Vector search | Neo4j native vector index | FAISS dropped; Neo4j handles concurrency, one less component |
| 10 | Configuration | Pydantic Settings | Typed, validated, IDE autocomplete |
| 11 | Logging | structlog | Consistent with web-extractor |
| 12 | LLM client | LiteLLM | Unified interface for all providers |
| 13 | Python version | 3.11+ | Match web-extractor |
| 14 | Package manager | uv | Fast, modern, Rust-based |
| 15 | Linting/formatting | Ruff only | Replaces Ruff + Black, one tool |
| 16 | Type checking | mypy | Match web-extractor, mature |
| 17 | Testing | In-memory fakes (unit) + testcontainers (integration) | Fast TDD loop + real DB verification |
| 18 | Prompt storage | Files in repo, loaded at startup | Simple, version-controlled with code |
| 19 | Docker Compose | 3 services: api, worker, neo4j | API + Neo4j ports exposed for development |
| 20 | Canvas UI | Out of scope | Built separately later |
