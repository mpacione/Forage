# API Endpoints

> **Audience**: Anyone who needs to interact with the Signal Processor API — submitting URLs, querying signals, or searching the knowledge graph.

## Base URL

```
http://localhost:8000
```

## Endpoints at a Glance

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/signals` | Submit a URL for processing |
| `GET` | `/signals/status-summary` | Counts of signals by status |
| `GET` | `/signals/search` | Full-text search across signals |
| `GET` | `/signals/by-entity/{entity_id}` | Signals mentioning a specific entity |
| `GET` | `/signals/{signal_id}` | Full signal detail |
| `GET` | `/signals/{signal_id}/related` | Signals related via shared entities |
| `DELETE` | `/signals/{signal_id}` | Delete a signal and all its relationships |
| `GET` | `/projects` | List all projects |
| `GET` | `/projects/{project_id}` | Get project detail |
| `GET` | `/projects/{project_id}/communities` | Top-level communities for a project |
| `GET` | `/projects/{project_id}/signals` | Paginated signals for a project |
| `GET` | `/communities/{community_id}` | Community detail with sub-communities |
| `GET` | `/communities/{community_id}/signals` | Paginated signals for a community |
| `POST` | `/projects/{project_id}/detect-communities` | Trigger community detection for a project |
| `DELETE` | `/communities/{community_id}` | Delete a community and all its relationships |
| `GET` | `/entities/{entity_id}` | Entity detail with connected entities |
| `GET` | `/entities/{entity_id}/relationships` | Relationships for an entity |

---

## GET /health

Check if the API is running.

**Response** `200 OK`:
```json
{
  "status": "healthy"
}
```

---

## POST /signals

Submit a URL for processing. The signal enters the pipeline at `pending` status and the worker picks it up automatically.

**Request**:
```json
{
  "url": "https://example.com/article-about-ai"
}
```

**Response** `201 Created`:
```json
{
  "signal_id": "a1b2c3d4-...",
  "processing_status": "pending"
}
```

**Error** `400 Bad Request` — Invalid URL:
```json
{
  "error": {
    "code": "INVALID_URL",
    "message": "URL must start with http:// or https:// and have a valid domain",
    "existing_signal_id": null
  }
}
```

**Error** `409 Conflict` — Duplicate URL:
```json
{
  "error": {
    "code": "DUPLICATE_URL",
    "message": "This URL has already been processed",
    "existing_signal_id": "existing-signal-uuid"
  }
}
```

---

## GET /signals/status-summary

Get aggregated counts of signals by processing status.

**Response** `200 OK`:
```json
{
  "counts": {
    "pending": 5,
    "extracting": 2,
    "extracted": 10,
    "structuring": 3,
    "structured": 8,
    "entity_extracting": 1,
    "entities_resolved": 4,
    "graph_linking": 2,
    "graph_linked": 6,
    "implications_enriching": 1,
    "implications_enriched": 3,
    "image_generating": 1,
    "completed": 25,
    "failed": 2,
    "deduplicated": 1
  },
  "total": 74
}
```

---

## GET /signals/search

Full-text search across all signal fields. Uses Neo4j's Lucene-backed full-text index across 6 denormalized fields (title, description, implications, topics, entity names, relationships).

**Query Parameters**:

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `q` | string | (required) | Search query |
| `limit` | int | 20 | Max results |
| `offset` | int | 0 | Pagination offset |

**Example**: `GET /signals/search?q=artificial+intelligence&limit=10`

**Response** `200 OK`:
```json
{
  "results": [
    {
      "signal_id": "a1b2c3d4-...",
      "title": "Machine Learning Breakthroughs in 2024",
      "description": "Recent advances in AI and ML technologies",
      "topics": ["artificial_intelligence", "machine_learning"],
      "processing_status": "completed"
    }
  ],
  "total": 1,
  "limit": 10,
  "offset": 0
}
```

---

## GET /signals/by-entity/{entity_id}

Find all signals that mention a specific entity. Uses MENTIONS edges in the graph for efficient traversal.

**Path Parameters**:

| Param | Type | Description |
|-------|------|-------------|
| `entity_id` | string | Entity UUID |

**Query Parameters**:

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `limit` | int | 20 | Max results |
| `offset` | int | 0 | Pagination offset |

**Response** `200 OK`:
```json
{
  "results": [
    {
      "signal_id": "a1b2c3d4-...",
      "title": "OpenAI Launches New Model",
      "description": "Announcement details...",
      "topics": ["artificial_intelligence"],
      "processing_status": "completed"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

---

## GET /signals/{signal_id}

Get the full detail of a specific signal, including its SignalCard and entity IDs.

**Path Parameters**:

| Param | Type | Description |
|-------|------|-------------|
| `signal_id` | string | Signal UUID |

**Response** `200 OK`:
```json
{
  "signal_id": "a1b2c3d4-...",
  "processing_status": "completed",
  "card": {
    "title": "AI Breakthrough Article",
    "subtitle": "How transformers changed everything",
    "source_domain": "example.com",
    "source_url": "https://example.com/article",
    "date": "2024-01-15",
    "hero_image": "data/hero-images/a1b2c3d4.png",
    "topics": ["artificial_intelligence", "transformers"],
    "sentiment": {
      "polarity": 0.8,
      "confidence": 0.95
    },
    "signal_strength": 0.85,
    "maturity": "emerging",
    "signal_horizon_type": "emerging_pattern",
    "effective_freshness": 0.9,
    "description": "A comprehensive analysis of transformer models...",
    "implications": "This development signals a shift in how...",
    "author": "Jane Doe",
    "content_type": "research_paper",
    "novelty_score": 0.88,
    "source_diversity_score": 0.7
  },
  "entity_ids": ["entity-uuid-1", "entity-uuid-2", "entity-uuid-3"]
}
```

**Error** `404 Not Found`:
```json
{
  "error": {
    "code": "SIGNAL_NOT_FOUND",
    "message": "No signal found with ID 'invalid-id'",
    "existing_signal_id": null
  }
}
```

---

## GET /signals/{signal_id}/related

Find signals related to a given signal. Traverses the graph via shared entities: `(this_signal)-[:MENTIONS]->(entity)<-[:MENTIONS]-(related_signal)`.

**Path Parameters**:

| Param | Type | Description |
|-------|------|-------------|
| `signal_id` | string | Signal UUID |

**Query Parameters**:

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `limit` | int | 10 | Max related signals |

**Response** `200 OK`:
```json
{
  "results": [
    {
      "signal_id": "x1y2z3-...",
      "title": "Related Article on AI Ethics",
      "description": "Explores ethical implications...",
      "topics": ["artificial_intelligence", "ethics_ai"],
      "processing_status": "completed"
    }
  ]
}
```

**Error** `404 Not Found`:
```json
{
  "error": {
    "code": "SIGNAL_NOT_FOUND",
    "message": "No signal found with ID 'invalid-id'",
    "existing_signal_id": null
  }
}
```

---

## DELETE /signals/{signal_id}

Delete a signal and all its relationships (MENTIONS, BELONGS_TO, etc.) from the graph.

**Path Parameters**:

| Param | Type | Description |
|-------|------|-------------|
| `signal_id` | string | Signal UUID |

**Response** `204 No Content`: Signal deleted successfully (empty body).

**Error** `404 Not Found`:
```json
{
  "error": {
    "code": "SIGNAL_NOT_FOUND",
    "message": "No signal found with ID 'invalid-id'",
    "existing_signal_id": null
  }
}
```

---

## POST /projects/{project_id}/detect-communities

Trigger community detection for a project. Runs Leiden clustering on the entity graph, matches new communities against existing ones (Jaccard similarity ≥ 0.5 preserves community IDs), and updates entity/signal memberships.

**Path Parameters**:

| Param | Type | Description |
|-------|------|-------------|
| `project_id` | string | Project UUID |

**Response** `200 OK`:
```json
{
  "communities_created": 24,
  "status": "completed"
}
```

**Response** `200 OK` (skipped — below signal threshold):
```json
{
  "communities_created": 0,
  "status": "skipped"
}
```

**Error** `503 Service Unavailable` — GDS not configured:
```json
{
  "error": {
    "code": "SERVICE_UNAVAILABLE",
    "message": "Community detection service is not configured"
  }
}
```

---

## DELETE /communities/{community_id}

Delete a community and all its relationships from the graph.

**Path Parameters**:

| Param | Type | Description |
|-------|------|-------------|
| `community_id` | string | Community UUID |

**Response** `204 No Content`: Community deleted successfully (empty body).

**Error** `404 Not Found`:
```json
{
  "error": {
    "code": "COMMUNITY_NOT_FOUND",
    "message": "No community found with ID 'invalid-id'",
    "existing_signal_id": null
  }
}
```

---

## Error Response Format

All errors follow a consistent structure:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable description",
    "existing_signal_id": null
  }
}
```

| Code | HTTP Status | When |
|------|-------------|------|
| `INVALID_URL` | 400 | URL doesn't start with http/https or has invalid domain |
| `DUPLICATE_URL` | 409 | URL already exists (includes `existing_signal_id`) |
| `SIGNAL_NOT_FOUND` | 404 | No signal with the given ID |
| `COMMUNITY_NOT_FOUND` | 404 | No community with the given ID |

## Key Code Locations

| File | What |
|------|------|
| `src/api/app.py` | FastAPI app factory |
| `src/api/routes/health.py` | Health endpoint |
| `src/api/routes/signals.py` | Signal endpoints (GET, POST, DELETE) |
| `src/api/routes/communities.py` | Community endpoints (GET, DELETE) |
| `src/api/schemas/requests.py` | Request models (`CreateSignalRequest`) |
| `src/api/schemas/responses.py` | Response models (`SearchResponse`, `StatusSummaryResponse`, etc.) |
| `src/repositories/neo4j/signal_repo.py` | Signal repository (includes `delete_by_id`) |
| `src/repositories/neo4j/community_repo.py` | Community repository (includes `delete_by_id`) |
