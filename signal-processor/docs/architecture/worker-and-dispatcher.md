# Worker & Dispatcher

> **Audience**: Anyone who needs to understand how signals get picked up and processed — the polling loop, claiming mechanism, dispatch routing, error handling, and recovery.

## Overview

The worker is a separate process from the API. It runs continuously, polling Neo4j for signals that need processing, claiming them atomically, and dispatching them through the correct pipeline stage.

```mermaid
graph TD
    subgraph "Worker Process"
        PW["PollingWorker<br/>(src/worker/polling.py)"]
        D["PipelineDispatcher<br/>(src/worker/dispatcher.py)"]
        PW -->|"claimed signal"| D
    end

    subgraph "Pipeline Stages"
        S1["ContentFetchingService"]
        S2["StructuringService"]
        S3["EntityExtractionService"]
        S4["GraphLinkingService"]
        S5["ImplicationsEnrichmentService"]
        S6["ImageGenerationService"]
    end

    Neo4j["Neo4j"] <-->|"claim / read / write"| PW
    Neo4j <-->|"CAS updates"| D
    D -->|"routes to"| S1
    D -->|"routes to"| S2
    D -->|"routes to"| S3
    D -->|"routes to"| S4
    D -->|"routes to"| S5
    D -->|"routes to"| S6
```

## Worker Startup

**Entry point**: `src/worker/main.py`

When the worker starts, it:

1. Loads `Settings` from environment variables
2. Sets up structured logging (structlog)
3. Creates all components:
   - Neo4j async driver
   - LiteLLM client
   - All 5 repositories (Signal, Entity, Relationship, Community, DeadLetter)
   - All 6 pipeline services
   - GLiNER model (loaded once, ~170MB)
   - Embedding service
4. Builds the `PipelineDispatcher` with stage function mappings
5. Creates the `PollingWorker` with the dispatcher
6. Registers signal handlers (SIGINT, SIGTERM → graceful shutdown)
7. Starts the polling loop

Each worker gets a unique ID at startup (e.g., `worker-a1b2c3d4`) for tracking which worker owns which signal.

## The Polling Loop

```mermaid
sequenceDiagram
    participant W as PollingWorker
    participant Neo as Neo4j
    participant D as Dispatcher
    participant Stage as Stage Service

    loop Every iteration
        Note over W: Check if DLQ sweep needed (every 5min)
        Note over W: Check if stuck sweep needed (every 2min)

        W->>Neo: claim_next_actionable(worker_id)
        alt Signal found
            Neo-->>W: Signal (now in IN_PROGRESS status)
            W->>D: dispatch(signal)
            D->>D: Map IN_PROGRESS → stage function
            D->>Stage: Execute stage
            Stage->>Neo: Write results, advance status
            Stage-->>D: Success
            D-->>W: False (no halt needed)
            Note over W: Sleep 0s (yield to event loop)
        else Auth error during stage
            Stage-->>D: LLMAuthError
            D->>D: _classify_error → NON_RETRYABLE
            D->>Neo: CAS → FAILED, create DLQ entry
            D-->>W: True (halt recommended)
            Note over W: request_shutdown()
        else No signal found
            Neo-->>W: None
            Note over W: Sleep 2s (backoff)
        end
    end
```

### Polling Configuration

| Setting | Default | Env Var | Description |
|---------|---------|---------|-------------|
| `poll_interval` | 2.0s | `WORKER_POLL_INTERVAL_SECONDS` | Sleep duration when no work |
| `max_concurrent` | 1 | `WORKER_MAX_CONCURRENT_SIGNALS` | Signals processed in parallel |
| `dlq_sweep_interval` | 300s | `WORKER_DLQ_SWEEP_INTERVAL_SECONDS` | How often to check dead letter queue |
| `stuck_sweep_interval` | 120s | `WORKER_STUCK_SIGNAL_SWEEP_INTERVAL_SECONDS` | How often to recover stuck signals |
| `stuck_signal_ttl` | 30min | `WORKER_STUCK_SIGNAL_TTL_MINUTES` | Max time a signal can be in-progress |

### Batch Mode

When `max_concurrent > 1`, the worker claims multiple signals at once and processes them in parallel using `asyncio.gather()`, bounded by a semaphore.

## The Claiming Mechanism

### Why Atomic Claiming Matters

Without atomic claiming, two workers could:
1. Both read the same `pending` signal
2. Both start processing it
3. Create duplicate entities, duplicate relationships, wasted LLM spend

### How It Works

A single Cypher query atomically **finds** an actionable signal AND **transitions** it to in-progress:

```
MATCH (s:Signal)
WHERE s.processing_status IN ['pending', 'extracted', 'structured', ...]
SET s.processing_status = CASE s.processing_status
    WHEN 'pending' THEN 'extracting'
    WHEN 'extracted' THEN 'structuring'
    WHEN 'structured' THEN 'entity_extracting'
    WHEN 'entities_resolved' THEN 'graph_linking'
    WHEN 'graph_linked' THEN 'implications_enriching'
    WHEN 'implications_enriched' THEN 'image_generating'
    ELSE s.processing_status
END,
    s.claimed_by = $worker_id,
    s.claimed_at = datetime()
RETURN s
LIMIT 1
```

Neo4j takes a **write lock** on the matched node. If two workers race, one gets the signal, the other gets nothing.

The `ELSE s.processing_status` clause prevents NULL corruption if the status changes between the `WHERE` and `SET` evaluation (discovered via E2E testing).

## Dispatcher Routing

The dispatcher receives signals that are **already in IN_PROGRESS status** (claimed by the poller). It maps each in-progress status back to the correct stage function:

| Signal arrives as | Maps to stage | Service called |
|-------------------|--------------|----------------|
| `extracting` | content_fetching | `ContentFetchingService` |
| `structuring` | structuring | `StructuringService` |
| `entity_extracting` | entity_extraction | `EntityExtractionService` |
| `graph_linking` | graph_linking | `GraphLinkingService` |
| `implications_enriching` | implications_enrichment | `ImplicationsEnrichmentService` |
| `image_generating` | image_generation | `ImageGenerationService` |

### Dispatch Sequence

`dispatch()` returns a `bool`: `True` if the worker should halt (auth error), `False` otherwise.

```mermaid
sequenceDiagram
    participant D as Dispatcher
    participant Repo as SignalRepository
    participant Stage as Stage Function
    participant DLQ as DeadLetterRepository

    D->>D: Reverse-map IN_PROGRESS → ACTIONABLE
    D->>D: Look up stage function
    D->>D: Bind signal_id to log context
    D->>Stage: Execute stage function

    alt Success
        Stage-->>D: Return
        D->>D: Log stage_completed with duration_ms
        D-->>D: return False
    else LLMAuthError
        Stage-->>D: LLMAuthError raised
        D->>D: _classify_error → NON_RETRYABLE
        D->>Repo: compare_and_swap(signal_id, current, FAILED)
        D->>Repo: set_failure_info(signal_id, stage, message)
        D->>DLQ: create(dead_letter_entry, error_type=NON_RETRYABLE)
        D-->>D: return True (halt recommended)
    else Other exception
        Stage-->>D: Exception raised
        D->>D: _classify_error → RETRYABLE
        D->>Repo: compare_and_swap(signal_id, current, FAILED)
        alt CAS succeeded
            Repo-->>D: True
            D->>Repo: set_failure_info(signal_id, stage, message)
            D->>DLQ: create(dead_letter_entry, error_type=RETRYABLE)
        else CAS failed (someone else moved it)
            Repo-->>D: False
            D->>D: Skip dead letter creation
        end
        D-->>D: return False
    end
```

## Error Handling

### Compare-and-Swap on Failure

When a stage throws an exception, the dispatcher doesn't blindly set the signal to `failed`. It uses a CAS guard:

```python
swapped = await signal_repo.compare_and_swap_status(
    signal.id, current_status, "failed"
)
if swapped:
    # We own it — record failure info and create DLQ entry
else:
    # Someone else already moved it — skip
```

This prevents race conditions where two workers might both try to mark a signal as failed.

### Dead Letter Queue

Failed signals get a dead letter entry with:
- Stage where it failed
- Error message
- Error type (`RETRYABLE` or `NON_RETRYABLE`)
- Retry count (starts at 0, max 4)
- Next retry time (exponential backoff)

Error classification is handled by `_classify_error()` in `src/worker/dispatcher.py`:
- `LLMAuthError` and `LLMBadRequestError` → `NON_RETRYABLE` (won't succeed on retry)
- All other exceptions → `RETRYABLE` (transient failures worth retrying)

When `dispatch()` encounters an `LLMAuthError`, it returns `True` to signal the worker to halt. This prevents burning through remaining signals with exhausted API credits. `LLMBadRequestError` is also non-retryable but doesn't halt the worker (only the single signal is affected).

### DLQ Sweep (every 5 minutes)

The polling worker periodically checks for retryable dead letter entries:

1. Lists entries where `retry_count < max_retries` and `next_retry_at <= now`
2. Resets the signal back to its actionable status (e.g., `extracting` → `pending`)
3. Increments the retry count on the dead letter entry

### Stuck Signal Recovery (every 2 minutes)

Finds signals stuck in IN_PROGRESS status for longer than the TTL (default 30 minutes):

```mermaid
graph LR
    A["Signal stuck in<br/>ENTITY_EXTRACTING<br/>for 31 minutes"] --> B["Reset to<br/>STRUCTURED"]
    B --> C["Clear claimed_by<br/>and claimed_at"]
    C --> D["Another worker<br/>can now claim it"]
```

This handles the case where a worker crashes after claiming a signal but before completing it.

## Structured Logging

All log events within a pipeline dispatch automatically carry the `signal_id` via structlog context variables:

```python
structlog.contextvars.bind_contextvars(signal_id=signal.id)
# All log events in this scope include signal_id
```

Key log events:
- `stage_completed`: Stage name + `duration_ms`
- `entity_extraction_summary`: Entity counts at each filtering step
- `stage_failed`: Stage name + error details

## Key Code Locations

| Component | File |
|-----------|------|
| Worker entry point | `src/worker/main.py` |
| Polling loop | `src/worker/polling.py` |
| Dispatcher | `src/worker/dispatcher.py` |
| Atomic claiming | `src/repositories/neo4j/signal_repo.py` → `claim_next_actionable()` |
| CAS updates | `src/repositories/neo4j/signal_repo.py` → `compare_and_swap_status()` |
| Stuck recovery | `src/repositories/neo4j/signal_repo.py` → `recover_stuck_signals()` |
| Worker settings | `src/config/settings.py` → `WorkerSettings` |
