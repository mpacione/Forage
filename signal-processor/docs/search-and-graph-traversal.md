# Full-Text Search & Graph Traversal

## Overview

Signals are processed through a 6-stage pipeline and stored in Neo4j with their `SignalCard` (title, description, implications, topics) serialized as a JSON string in a single `card` property. This feature adds keyword search across signal content, entity names, and relationship descriptions, plus graph traversal queries for "related signals" and "signals mentioning entity X".

These capabilities are prerequisites for the upcoming frontend (roadmap #7) — robust search enables keyword discovery, and graph traversal enables relationship-based navigation.

## Architecture

### Problem

Neo4j cannot create a full-text index on fields stored inside a JSON string property. The `card` property contains the searchable content (title, description, implications, topics), but Lucene indexing requires top-level node properties. Similarly, entity links exist only as a JSON array `entity_ids` property on Signal nodes — there are no edges to traverse for "related signals" or "signals by entity" queries.

### Solution

**Denormalization**: Six top-level properties on Signal nodes mirror content from the card, entity names, and relationship descriptions. A Lucene-backed full-text index covers all six fields.

**MENTIONS edges**: New `(Signal)-[:MENTIONS]->(Entity)` edges enable efficient Cypher graph traversal. The existing `entity_ids` JSON string is retained for backwards compatibility.

### Data Flow

```
Pipeline Stage              Write Point                Denormalized Fields
─────────────              ───────────                ──────────────────
Structuring       →  save_card()              →  card_title, card_description,
                                                  card_implications, card_topics
Entity Extraction →  save_entity_ids()        →  card_entity_names + MENTIONS edges
Graph Linking     →  save_relationship_text() →  card_relationships
```

Each field is populated at its natural pipeline write point — no cross-stage coupling.

## Schema

### Full-Text Index

```cypher
CREATE FULLTEXT INDEX signal_fulltext IF NOT EXISTS
FOR (s:Signal)
ON EACH [
  s.card_title,
  s.card_description,
  s.card_implications,
  s.card_topics,
  s.card_entity_names,
  s.card_relationships
]
```

This is a Lucene-backed index that supports per-field boosting, tokenized keyword matching, and relevance scoring. Defined in `src/repositories/neo4j/schema.py`.

### MENTIONS Edges

```
(Signal)-[:MENTIONS]->(Entity)
```

Created inside `save_entity_ids()` when `entity_names` is provided. Old MENTIONS edges are deleted first to stay idempotent on re-processing.

### Denormalized Properties

| Property | Type | Source | Write Point |
|----------|------|--------|-------------|
| `card_title` | `string` | `SignalCard.title` | `save_card()` |
| `card_description` | `string \| null` | `SignalCard.description` | `save_card()` |
| `card_implications` | `string \| null` | `SignalCard.implications` | `save_card()` |
| `card_topics` | `string` | Space-joined `SignalCard.topics` | `save_card()` |
| `card_entity_names` | `string` | Space-joined entity names | `save_entity_ids()` |
| `card_relationships` | `string` | Comma-joined "Source TYPE Target" | `save_relationship_text()` |

## API Endpoints

### `GET /signals/search`

Keyword search across all indexed signal content.

**Parameters:**

| Param | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `q` | `string` | Yes | — | Search query (Lucene syntax supported in Neo4j) |
| `limit` | `int` | No | 20 | Max results per page |
| `offset` | `int` | No | 0 | Pagination offset |

**Response:**

```json
{
  "results": [
    {
      "signal_id": "abc-123",
      "title": "AI in Healthcare",
      "description": "How artificial intelligence transforms medical diagnostics",
      "topics": ["ai", "healthcare"],
      "processing_status": "completed"
    }
  ],
  "total": 42,
  "limit": 20,
  "offset": 0
}
```

**Examples:**

```bash
curl "localhost:8000/signals/search?q=artificial+intelligence"
curl "localhost:8000/signals/search?q=blockchain&limit=5&offset=10"
```

### `GET /signals/{signal_id}/related`

Find signals that share entities with the given signal. Results are ranked by the number of shared entities.

**Parameters:**

| Param | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `signal_id` | `string` | Yes (path) | — | Source signal ID |
| `limit` | `int` | No | 10 | Max related signals |

**Response:**

```json
{
  "results": [
    {
      "signal_id": "def-456",
      "title": "OpenAI Launches New Model",
      "description": "...",
      "topics": ["ai", "llm"],
      "processing_status": "completed"
    }
  ]
}
```

**Neo4j query pattern:**
```cypher
MATCH (s:Signal {id: $signal_id})-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(related:Signal)
WHERE related.id <> $signal_id
RETURN related, count(e) AS shared_count
ORDER BY shared_count DESC
LIMIT $limit
```

### `GET /signals/by-entity/{entity_id}`

Find all signals that mention a specific entity.

**Parameters:**

| Param | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `entity_id` | `string` | Yes (path) | — | Entity ID |
| `limit` | `int` | No | 20 | Max results per page |
| `offset` | `int` | No | 0 | Pagination offset |

**Response:** Same schema as `SearchResponse`.

## Repository Layer

### Protocol Methods

Added to `SignalRepository` in `src/repositories/protocols.py`:

```python
async def search(
    self, query: str, limit: int = 20, offset: int = 0
) -> PaginatedResult: ...

async def find_related_signals(
    self, signal_id: str, limit: int = 10,
) -> list[Signal]: ...

async def find_signals_by_entity(
    self, entity_id: str, limit: int = 20, offset: int = 0,
) -> PaginatedResult: ...

async def save_relationship_text(
    self, signal_id: str, text: str,
) -> None: ...
```

Updated signature on existing method:

```python
async def save_entity_ids(
    self, signal_id: str, entity_ids: list[str],
    entity_names: list[str] | None = None,  # NEW — backwards-compatible
) -> None: ...
```

### Neo4j Implementation

- **`search()`**: Uses `db.index.fulltext.queryNodes('signal_fulltext', $query)` with relevance-based ordering
- **`find_related_signals()`**: Traverses `(Signal)-[:MENTIONS]->(Entity)<-[:MENTIONS]-(Signal)` edges, ranked by shared entity count
- **`find_signals_by_entity()`**: Traverses `(Signal)-[:MENTIONS]->(Entity {id: $entity_id})` edges
- **`save_card()`**: Sets 4 denormalized fields alongside the JSON card
- **`save_entity_ids()`**: Two-branch implementation — with entity names (sets `card_entity_names` + creates MENTIONS edges) or without (backwards-compatible)
- **`save_relationship_text()`**: Sets `card_relationships` on the Signal node

### In-Memory Fake

The `InMemorySignalRepository` (in `tests/conftest.py`) implements the behavioral contract with:
- Substring matching across all searchable parts for `search()`
- Set intersection on `entity_ids` lists for `find_related_signals()`
- List membership check for `find_signals_by_entity()`
- Internal dictionaries `_entity_names_for_search` and `_relationship_text_for_search` for search text

## Pipeline Integration

### Entity Extraction Service (`src/pipeline/entities/service.py`)

After entity resolution, passes entity names alongside IDs:

```python
entity_names = [e.name for e in final]
await self._signal_repo.save_entity_ids(
    signal.id, entity_ids, entity_names=entity_names
)
```

### Graph Linking Service (`src/pipeline/graph/service.py`)

At the end of `_store_relationships()`, builds human-readable relationship text and saves it:

```python
relationship_descriptions.append(
    f"{rel.source_entity_name} {normalized_type} {rel.target_entity_name}"
)
# After loop:
if relationship_descriptions:
    await self._signal_repo.save_relationship_text(
        signal_id, ", ".join(relationship_descriptions)
    )
```

## Backfill

For existing signals that were processed before this feature, run the backfill script:

```bash
uv run python -m scripts.backfill_search_fields
```

Three steps per signal:
1. Re-saves card through `save_card()` → populates `card_title`, `card_description`, `card_implications`, `card_topics`
2. For signals with entities, resolves names and calls `save_entity_ids()` with names → populates `card_entity_names` + creates MENTIONS edges
3. For signals with entities, finds relationships, resolves entity names, and calls `save_relationship_text()` → populates `card_relationships`

Processes in batches of 50. Safe to re-run (idempotent).

## Testing Strategy

### Unit Tests (972 tests)

| Test Class | File | What it verifies |
|------------|------|-----------------|
| `TestNeo4jSignalRepositorySaveCardDenormalization` | `test_signal_repo.py` | Cypher sets denormalized card fields |
| `TestNeo4jSignalRepositorySaveEntityIds` | `test_signal_repo.py` | Entity names denormalized + MENTIONS edges created |
| `TestNeo4jSignalRepositorySaveRelationshipText` | `test_signal_repo.py` | Cypher sets `card_relationships` |
| `TestSignalSearch` | `test_signal_repo.py` | In-memory search across 6 fields, pagination, case-insensitivity |
| `TestFindRelatedSignals` | `test_signal_repo.py` | Shared entity logic, ordering, exclusion |
| `TestFindSignalsByEntity` | `test_signal_repo.py` | Entity membership, pagination |
| `TestNeo4jSignalRepositorySearch` | `test_signal_repo.py` | Neo4j fulltext query Cypher |
| `TestNeo4jSignalRepositoryFindRelatedSignals` | `test_signal_repo.py` | Neo4j MENTIONS traversal Cypher |
| `TestNeo4jSignalRepositoryFindSignalsByEntity` | `test_signal_repo.py` | Neo4j MENTIONS traversal Cypher |
| `TestSearchSignals` | `test_signals.py` | `/signals/search` endpoint behavior |
| `TestRelatedSignals` | `test_signals.py` | `/signals/{id}/related` endpoint behavior |
| `TestSignalsByEntity` | `test_signals.py` | `/signals/by-entity/{id}` endpoint behavior |
| `TestGraphLinkingSuccess` (2 new) | `test_graph_linking.py` | Relationship text saved during pipeline |

### Integration Tests

Verify against a real Neo4j instance:
- Full-text index creation and querying
- MENTIONS edge creation and traversal
- Denormalized field persistence across pipeline stages
- Search returns results after full pipeline processing

### E2E Tests

Verify the complete flow: URL → pipeline → search/traversal:
- Processed signal is discoverable via keyword search
- Related signals found after processing multiple signals with shared entities
- Entity-to-signal lookup works after pipeline completion

## Files Modified

| File | Change |
|------|--------|
| `src/repositories/neo4j/schema.py` | Added `CREATE FULLTEXT INDEX` |
| `src/repositories/neo4j/signal_repo.py` | Modified `save_card()` + `save_entity_ids()`, added `save_relationship_text()`, `search()`, `find_related_signals()`, `find_signals_by_entity()` |
| `src/repositories/protocols.py` | Added `search()`, `save_relationship_text()`, `find_related_signals()`, `find_signals_by_entity()`, updated `save_entity_ids` |
| `src/pipeline/entities/service.py` | Passes entity names to `save_entity_ids` |
| `src/pipeline/graph/service.py` | Saves relationship text at end of `_store_relationships()` |
| `src/api/routes/signals.py` | Added 3 endpoints |
| `src/api/schemas/responses.py` | Added `SearchResultItem`, `SearchResponse`, `RelatedSignalsResponse` |
| `tests/conftest.py` | Added methods + search dictionaries to `InMemorySignalRepository` |
| `scripts/backfill_search_fields.py` | New — backfill script for existing data |
