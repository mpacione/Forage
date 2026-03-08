# Prompt Inventory

> **Audience**: Anyone who needs to understand what LLM prompts the system uses, which models they target, and what variables they expect.

## Overview

All prompts are stored as text files in the `prompts/` directory and loaded at runtime by `src/prompts/loader.py`. Variables are injected using Python string formatting (`{variable_name}`).

## Prompt Map

| Stage | Prompt Files | Model | Service |
|-------|-------------|-------|---------|
| Structuring | `structuring/system.txt` + `structuring/user.txt` | Haiku 4.5 (short) / Gemini 2.5 Flash (long) | `StructuringService` |
| Entity Extraction | `entity_extraction/user.txt` | Haiku 4.5 | `LLMEntityExtractor` |
| Graph Linking | `graph_linking/user.txt` | Sonnet 4.6 | `LLMRelationshipExtractor` |
| Graph Critic | `graph_critic/user.txt` | Haiku 4.5 | `RelationshipCritic` |
| Implications | `implications/system.txt` + `implications/user.txt` | Sonnet 4.6 | `ImplicationsEnrichmentService` |
| Image Generation | `image_generation/system.txt` | Gemini 2.5 Flash Image | `ImageGenerationService` |

## Model Routing Strategy

| Model | LiteLLM identifier | Used for | Why |
|-------|-------------------|----------|-----|
| Claude Haiku 4.5 | `anthropic/claude-haiku-4-5-20251001` | Structuring, entity extraction, critic | Fast, cheap, good at mechanical/structured tasks |
| Claude Sonnet 4.6 | `anthropic/claude-sonnet-4-6` | Graph linking, implications | Better at semantic reasoning and nuance |
| Gemini 2.5 Flash | `gemini/gemini-2.5-flash` | Structuring (long documents) | 1M token context window for long articles |
| Gemini 2.5 Flash Image | `gemini-2.5-flash-image` | Hero image generation | Native image generation (via google-genai SDK) |
| text-embedding-3-small | (via OpenAI) | Entity deduplication | 1536-dim embeddings, fast and affordable |

---

## Prompt Details

### 1. Structuring

**Files**: `prompts/structuring/system.txt` + `prompts/structuring/user.txt`

**Purpose**: Convert raw article text into a structured SignalCard with metadata.

**Input Variables**:
| Variable | Source |
|----------|--------|
| `{url}` | Signal URL |
| `{domain}` | Signal domain |
| `{raw_markdown}` | Extracted article content |

**Expected Output**: JSON object with fields:
- `title`, `subtitle`, `description`, `implications`
- `topics` (list of canonical tags)
- `sentiment` (polarity + confidence)
- `signal_strength`, `maturity`, `signal_horizon_type`
- `content_type`, `date`, `author`

**Model Selection**: Token count of input determines model:
- Short/medium text → Haiku 4.5
- Long text (exceeds Haiku context) → Gemini 2.5 Flash

**Calibration Notes**:
- Horizon type prompt includes guidance to distinguish `weak_signal` (single data point) from `emerging_pattern` (2+ data points)
- Sentiment calibration directs scoring based on article framing, not technology nature (for military/defense content)

---

### 2. Entity Extraction

**File**: `prompts/entity_extraction/user.txt`

**Purpose**: Extract named entities from article text.

**Input Variables**:
| Variable | Source |
|----------|--------|
| `{text}` | Article text |
| `{entity_types}` | Comma-separated list of 11 entity types |

**Expected Output**: JSON with `entities` array:
```json
{
  "entities": [
    {"name": "OpenAI", "type": "ORGANIZATION", "confidence": 0.95},
    {"name": "GPT-4", "type": "PRODUCT", "confidence": 0.9}
  ]
}
```

**Key Design Choices**:
- **Positive-framed prompt**: Says "Extract ONLY proper nouns with Wikipedia articles" instead of "Do NOT extract generic terms" (avoids Pink Elephant Problem)
- **Contrastive few-shot examples**: Two examples showing include/exclude decisions with reasoning
- **XML structure with article-first ordering**: Article text placed first, rules last (leverages recency bias in transformer attention)
- **Max 25 entities** with minimum confidence 0.7

---

### 3. Graph Linking

**File**: `prompts/graph_linking/user.txt`

**Purpose**: Extract relationships between entities found in the article.

**Input Variables**:
| Variable | Source |
|----------|--------|
| `{entity_list}` | Comma-separated entities with types (e.g., "OpenAI [ORGANIZATION], GPT-4 [PRODUCT]") |
| `{canonical_types}` | All canonical relationship types, dynamically injected |
| `{text}` | Article text |

**Expected Output**: JSON with `relationships` array:
```json
{
  "relationships": [
    {
      "source_entity_name": "OpenAI",
      "target_entity_name": "GPT-4",
      "relationship_type": "CREATED",
      "strength": 0.95,
      "reasoning": "OpenAI developed and launched GPT-4"
    }
  ]
}
```

**Key Design Choice**: Schema-constrained — the `{canonical_types}` variable dynamically injects the full list of valid relationship types into the prompt.

---

### 4. Graph Critic

**File**: `prompts/graph_critic/user.txt`

**Purpose**: Review and correct relationships extracted in Stage 4. Runs as a second LLM pass (Haiku) after the initial extraction (Sonnet).

**Input Variables**:
| Variable | Source |
|----------|--------|
| `{entity_list}` | Same as graph linking |
| `{relationship_json}` | JSON array of extracted relationships |
| `{text}` | First 2000 characters of article text |

**Corrections Applied**:
1. Fix reversed directions (e.g., "LLM IS_A GPT-4" → "GPT-4 IS_A LLM")
2. Upgrade generic `AFFILIATED_WITH` to specific types (PORTFOLIO_OF, INVESTED_IN, etc.)
3. Remove unsupported relationships
4. Reject IS_A abbreviation expansions (e.g., "DARPA IS_A Defense Advanced Research Projects Agency")
5. Reverse CREATED if AI model listed as creator of company

**Cost**: ~$0.002 per card. Fail-safe: returns original relationships if parsing fails.

---

### 5. Implications Enrichment

**Files**: `prompts/implications/system.txt` + `prompts/implications/user.txt`

**Purpose**: Generate strategic analysis enriched with entity and relationship context.

**Input Variables**:
| Variable | Source |
|----------|--------|
| `{card_context}` | Title, description, topics from SignalCard |
| `{entities}` | Formatted entity list |
| `{relationships}` | Formatted relationship list |
| `{url}` | Signal URL |
| `{domain}` | Signal domain |

**Expected Output**: 2-4 sentences covering:
- Broader landscape implications
- Competitive dynamics
- Downstream effects
- Affected parties and stakeholders

---

### 6. Image Generation

**File**: `prompts/image_generation/system.txt`

**Purpose**: Generate a hero image for the signal card.

**Input Variables**:
| Variable | Source |
|----------|--------|
| `{title}` | Signal card title |
| `{description}` | Signal card description |
| `{topics}` | Comma-separated topic tags |
| `{content_type}` | Article type classification |
| `{sentiment}` | Mood descriptor (see below) |
| `{maturity}` | Maturity level |

**Sentiment Mapping**:
| Polarity Range | Descriptor |
|---------------|------------|
| > 0.3 | "positive, optimistic" |
| < -0.3 | "concerning, cautionary" |
| else | "neutral, analytical" |

**Image Guidelines**: Abstract/conceptual, modern editorial aesthetic, dark-themed, no text or logos. Uses `google-genai` SDK directly (LiteLLM doesn't support image generation).

## Key Code Locations

| Component | File |
|-----------|------|
| Prompt loader | `src/prompts/loader.py` |
| Prompt templates | `prompts/` directory |
| LLM client | `src/llm/client.py` |
| Model routing config | `src/config/settings.py` → `LLMSettings` |
