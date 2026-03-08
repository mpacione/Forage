# ProcessingStatus State Machine

> **Audience**: Anyone who needs to understand the lifecycle of a signal — what statuses it can be in, how it transitions between them, and what happens when things go wrong.

## Overview

Every signal has a `processing_status` field that tracks where it is in the pipeline. There are **15 statuses** organized into three groups:

| Group | Count | Purpose |
|-------|-------|---------|
| **Actionable** | 6 | Waiting for a worker to pick up |
| **In-Progress** | 6 | Currently being processed by a worker |
| **Terminal** | 3 | Processing is done (success, failure, or duplicate) |

## Status Reference

### Actionable Statuses (ready for claiming)

| Status | Meaning | Next Stage |
|--------|---------|------------|
| `pending` | Just created, waiting for content extraction | Content Fetching |
| `extracted` | Content fetched, waiting for structuring | Structuring |
| `structured` | Card created, waiting for entity extraction | Entity Extraction |
| `entities_resolved` | Entities found, waiting for graph linking | Graph Linking |
| `graph_linked` | Relationships mapped, waiting for implications | Implications |
| `implications_enriched` | Analysis done, waiting for image generation | Image Generation |

### In-Progress Statuses (currently being worked on)

| Status | Meaning | Worker is running… |
|--------|---------|-------------------|
| `extracting` | Content fetch in progress | `ContentFetchingService` |
| `structuring` | LLM structuring in progress | `StructuringService` |
| `entity_extracting` | Entity extraction in progress | `EntityExtractionService` |
| `graph_linking` | Relationship extraction in progress | `GraphLinkingService` |
| `implications_enriching` | Strategic analysis in progress | `ImplicationsEnrichmentService` |
| `image_generating` | Hero image generation in progress | `ImageGenerationService` |

### Terminal Statuses (no further processing)

| Status | Meaning |
|--------|---------|
| `completed` | All 6 stages finished successfully |
| `failed` | Processing failed (check `failure_stage` and `failure_message`) |
| `deduplicated` | URL already exists in the system |

## State Diagram

```mermaid
stateDiagram-v2
    [*] --> pending: POST /signals

    pending --> extracting: Worker claims
    pending --> deduplicated: Duplicate URL
    pending --> failed: Error

    extracting --> extracted: Content fetched
    extracting --> failed: Error
    extracting --> pending: Stuck recovery (TTL)

    extracted --> structuring: Worker claims
    extracted --> deduplicated: Duplicate content
    extracted --> failed: Error

    structuring --> structured: Card created
    structuring --> failed: Error
    structuring --> extracted: Stuck recovery (TTL)

    structured --> entity_extracting: Worker claims
    structured --> failed: Error

    entity_extracting --> entities_resolved: Entities found
    entity_extracting --> failed: Error
    entity_extracting --> structured: Stuck recovery (TTL)

    entities_resolved --> graph_linking: Worker claims
    entities_resolved --> failed: Error

    graph_linking --> graph_linked: Relationships mapped
    graph_linking --> failed: Error
    graph_linking --> entities_resolved: Stuck recovery (TTL)

    graph_linked --> implications_enriching: Worker claims
    graph_linked --> failed: Error

    implications_enriching --> implications_enriched: Analysis done
    implications_enriching --> failed: Error
    implications_enriching --> graph_linked: Stuck recovery (TTL)

    implications_enriched --> image_generating: Worker claims
    implications_enriched --> failed: Error

    image_generating --> completed: Image generated
    image_generating --> failed: Error
    image_generating --> implications_enriched: Stuck recovery (TTL)

    completed --> [*]
    failed --> [*]
    deduplicated --> [*]
```

## Transition Rules

### Happy Path (linear pipeline)

```
pending → extracting → extracted → structuring → structured →
entity_extracting → entities_resolved → graph_linking → graph_linked →
implications_enriching → implications_enriched → image_generating → completed
```

Each transition has two steps:
1. **Claim**: Worker atomically transitions from **actionable → in-progress** (e.g., `pending → extracting`)
2. **Complete**: Stage function transitions from **in-progress → next actionable** (e.g., `extracting → extracted`)

### Failure Path

Any non-terminal status can transition to `failed`. When a stage function throws an exception:

1. Dispatcher uses **compare-and-swap** to set status to `failed`
2. `failure_stage` and `failure_message` are recorded on the signal
3. A dead letter entry is created for potential retry

### Deduplication Path

Signals can be marked `deduplicated` at two points:
- **At creation** (`pending → deduplicated`): URL already exists
- **After extraction** (`extracted → deduplicated`): Content fingerprint matches existing signal

### Stuck Signal Recovery

If a worker crashes or times out while processing a signal, the signal gets stuck in an in-progress status. A periodic sweep (every 2 minutes) checks for signals stuck longer than 30 minutes and resets them:

| Stuck In | Resets To |
|----------|-----------|
| `extracting` | `pending` |
| `structuring` | `extracted` |
| `entity_extracting` | `structured` |
| `graph_linking` | `entities_resolved` |
| `implications_enriching` | `graph_linked` |
| `image_generating` | `implications_enriched` |

Recovery also clears `claimed_by` and `claimed_at` so another worker can pick up the signal.

## Race Condition Prevention

Three mechanisms work together to prevent duplicate processing:

### 1. Atomic Claiming

A single Cypher query finds an actionable signal AND transitions it to in-progress in one operation. Neo4j's write lock ensures only one worker can claim a given signal.

```
MATCH (s:Signal) WHERE s.processing_status IN [actionable_statuses]
SET s.processing_status = CASE s.processing_status
    WHEN 'pending' THEN 'extracting'
    WHEN 'extracted' THEN 'structuring'
    ...
    ELSE s.processing_status  ← prevents NULL if status changed mid-query
END
```

### 2. Compare-and-Swap Dispatch

When the dispatcher needs to update a signal's status (e.g., on failure), it uses a CAS guard:

```
MATCH (s:Signal {id: $id}) WHERE s.processing_status = $expected
SET s.processing_status = $new_status
```

If another worker already changed the status, the CAS returns false and the update is skipped.

### 3. TTL-Based Recovery

Described above — resets signals stuck in in-progress statuses after a configurable timeout (default 30 minutes).

## Key Code Locations

| Concept | File | What to look at |
|---------|------|----------------|
| Status enum and sets | `src/models/signal.py` | `ProcessingStatus`, `ACTIONABLE_STATUSES`, `IN_PROGRESS_STATUSES` |
| Status transitions | `src/models/signal.py` | `STATUS_TRANSITIONS`, `STATUS_TO_IN_PROGRESS`, `IN_PROGRESS_TO_ACTIONABLE` |
| Atomic claiming | `src/repositories/neo4j/signal_repo.py` | `claim_next_actionable()`, `claim_by_id()` |
| Compare-and-swap | `src/repositories/neo4j/signal_repo.py` | `compare_and_swap_status()` |
| Stuck recovery | `src/repositories/neo4j/signal_repo.py` | `recover_stuck_signals()` |
| Dispatcher routing | `src/worker/dispatcher.py` | `dispatch()` method |
| Polling loop | `src/worker/polling.py` | `run()`, `poll_once()` |
