# Frontend UI Specification

> **Audience**: Anyone building, designing, or reviewing the Forage frontend.

> **Status**: MVP specification (v2). Supersedes [ui-spec-v1-superseded.md](ui-spec-v1-superseded.md).

## Table of Contents

- [Product Context](#product-context)
- [Design Philosophy](#design-philosophy)
- [Information Architecture](#information-architecture)
- [Surfaces](#surfaces)
  - [1. Project Feed](#1-project-feed)
  - [2. Signal Masonry](#2-signal-masonry)
  - [3. Signal Panel](#3-signal-panel)
  - [4. Entity Page](#4-entity-page)
- [Navigation Model](#navigation-model)
- [URL Structure](#url-structure)
- [Component Architecture](#component-architecture)
- [Implementation Decisions](#implementation-decisions)
- [Data Model Mapping](#data-model-mapping)
- [Interaction Patterns](#interaction-patterns)
- [Visual Design](#visual-design)
- [Responsive Behavior](#responsive-behavior)
- [V2 Roadmap](#v2-roadmap)
- [Design History](#design-history)
- [Design References](#design-references)

---

## Product Context

### What Forage Is

Forage is a **signal intelligence platform**. It takes URLs, extracts web content, structures it with LLMs, resolves entities, builds a knowledge graph, and surfaces strategic implications. The result is a structured knowledge base with rich metadata, entity relationships, and community clustering — built automatically from raw web content.

### The MVP User

Single user. Pre-populated with existing links collected over years (10K+ URLs, ingested incrementally). No collaborative features, no real-time collection, no agent-driven search yet.

> "I've fed thousands of links into this system. Now help me browse, discover, and navigate the connections it found."

### What the Pipeline Produces

Each URL goes through a 6-stage pipeline:

1. **Content Fetching** — extracts article text, images, metadata
2. **Structuring** — LLM generates title, description, topics, sentiment, strength, maturity
3. **Entity Extraction** — hybrid GLiNER + LLM identifies 11 entity types
4. **Graph Linking** — LLM discovers ~37 relationship types between entities
5. **Implications** — LLM generates strategic analysis grounded in entities and relationships
6. **Image Generation** — AI generates hero image when no OG image exists

The output: a SignalCard with structured metadata, a knowledge graph of entities and typed relationships spanning across signals, and communities detected via Leiden clustering on the entity graph.

---

## Design Philosophy

### The Shape of This App

Forage is a **knowledge graph browser that looks like a magazine**. Two navigation axes define the experience:

- **Vertical (browse-to-discover)**: Scroll through themed signal groups organized by community. Masonry grids, image-forward cards, visual scanning.
- **Horizontal (connect-and-traverse)**: Hop across entities. Click an entity chip on a signal → see every signal that mentions it, plus every entity connected to it. This is the knowledge graph made navigable.

The vertical axis is familiar (Pinterest, Are.na). The horizontal axis is the differentiator — no other research tool lets you traverse a knowledge graph this way.

### Masonry-First

The primary browsing experience is a Pinterest-style masonry grid. This decision was made after evaluating the tension between canvas (FigJam, Muse) and masonry (Pinterest, Are.na) interaction models across 5 years of Forage design iterations.

With 5000+ signals across 200+ communities, manual spatial arrangement becomes a chore. No canvas app successfully handles thousands of freely-positioned items. Masonry scales; canvas doesn't. Canvas is deferred to V2 as a curated workspace for smaller signal subsets.

### Content Is the Navigation

No sidebar. No tree view. Community cards are the navigation at the project level. Signal cards are the navigation at the community level. Entity chips are the navigation at the signal level. Breadcrumb to go back up. The content itself is always the primary interaction surface.

### Entity Navigation Is the Differentiator

Entity chips on signal cards link to dedicated Entity Pages where users traverse the graph: entity → related signals → connected entities → more signals. This "bridge navigation" is first-class UI. It's the Pinterest "More like this" pattern applied to a knowledge graph instead of visual similarity.

---

## Information Architecture

### Hierarchy

```
Project (dropdown switcher)
  └─ Communities (masonry grid of community cards)
       └─ Sub-communities (recursive, same layout)
            └─ Signals (masonry grid of signal cards)
                 └─ Signal Panel (right overlay)
                      └─ Entity Page (full page, graph traversal)
```

### Content Types

| Content Type | Description | UI Representation |
|-------------|-------------|-------------------|
| **Project** | Top-level container | Dropdown in top bar |
| **Community** | System-generated thematic cluster (Leiden) | Card in community masonry |
| **Signal** | A processed URL with LLM analysis | Card in signal masonry, panel detail |
| **Entity** | A named thing across signals (11 types) | Chip in signal panel, dedicated page |
| **Relationship** | Typed connection between entities | Row in signal panel, grouped chips in entity page |

### Organizational Model

System-generated communities (Leiden clustering) are the sole organizational layer for MVP. User-created collections arrive in V2 alongside the canvas workspace.

---

## Surfaces

Four surfaces total. No settings page. No dedicated projects page.

### 1. Project Feed

**Purpose**: Entry point. Browse the thematic communities discovered within a project's signals.

**URL**: `/projects/:projectId`
**Recursive sub-community URL**: `/projects/:projectId/communities/:communityId`

**Layout**: Masonry grid of community cards with a top bar.

#### Top Bar

| Element | Position | Notes |
|---------|----------|-------|
| Project switcher | Left | Dropdown showing project name. Click to switch projects. If only one project exists, just shows the name (no dropdown affordance). |
| Search input | Center | Full-text search within project scope (Neo4j fulltext index) |
| Sort dropdown | Right | Sort communities by: signal count, name, recency |
| URL input button | Right | "+" icon. Opens URL import drawer. |

#### Project Switcher

The project switcher replaces a dedicated Projects Home page. For a single user with 1-3 projects, a dropdown is sufficient. The dropdown shows:

- Project name (bold)
- Signal count (muted, e.g., "1,247 signals")
- Divider
- "New Project" action

New project creation: inline form within the dropdown — title field (required), description field (optional), create button. Lightweight. No wizard, no modal.

When the app loads with no project selected, it auto-navigates to the most recently updated project. When no projects exist, the dropdown opens automatically with a prompt to create one.

#### Community Cards

Each community is a card in the masonry grid:

| Element | Source | Notes |
|---------|--------|-------|
| Hero image | `community.hero_image` | Full-width at top. Only rendered when present. |
| Name | `community.name` | Bold title |
| Description | `community.description` | Up to 5 lines (`line-clamp-5`). Only rendered when non-null. |
| Signal count | `community.signal_count` | e.g., "121 Signals" |
| Sub-community count | `community.sub_community_count` | Only shown if > 0, e.g., "11 sub-topics" |
| Thumbnail grid | Sub-community hero images | One slot per sub-community (max 8). Shows hero image where available, grey placeholder where missing. If >8 sub-communities, 8th slot shows "+N" overflow count. Not rendered for leaf communities. |
| Depth indicator | Presence of sub-communities | Two stacked divs behind card for depth effect |

Cards use a golden ratio aspect (`aspect-[5/8]`) for consistent proportions within masonry columns.

#### Recursive Behavior

Communities can contain sub-communities (via `community.level` and `community.parent_community_id`). Clicking a community card:

- **Has sub-communities**: Navigate to the same layout showing sub-community cards. Breadcrumb extends.
- **Leaf community** (no sub-communities): Navigate to Signal Masonry.
- **Both sub-communities and direct signals**: Show sub-community cards as primary content.

Same layout at every depth. Only the breadcrumb and data change.

#### Empty State

No communities yet: "No communities detected yet. Communities will appear as signals are processed and clustered."

#### Design Reference

`MacBook Pro 14_ - 8.png` (cluster drill-down, no sidebar), `MacBook Pro 14_ - 10.png` (project view with masonry cluster cards).

---

### 2. Signal Masonry

**Purpose**: Browse individual signals within a leaf community.

**URL**: `/projects/:projectId/communities/:communityId` (when community is a leaf)

**Layout**: Pinterest-style masonry grid with variable-height cards.

#### Top Bar

| Element | Position | Notes |
|---------|----------|-------|
| Breadcrumb | Left | Full path: `Project Name > Community > Sub-community` |
| Search input | Center | Full-text search within current scope |
| Sort dropdown | Right | Sort by: recency, signal strength, novelty, publication date |
| URL input button | Right | "+" icon |

The breadcrumb is the primary navigation. Click any crumb to jump to that level. First crumb is always the project name (returns to Project Feed).

#### Signal Cards

Each signal is a masonry card:

| Element | Source | Notes |
|---------|--------|-------|
| Hero image | `signal_card.hero_image` | Full-width at top. Card starts with title if no image. |
| Title | `signal_card.title` | Bold, 2-line max truncation |
| Description | `signal_card.description` | Up to 3 lines (`line-clamp-3`). Only rendered when non-null. |
| Source favicon | Derived from `signal_card.source_domain` | 16x16 Google favicon |
| Source name | `signal_card.source_domain` | TLD stripped (e.g. "techcrunch.com" → "techcrunch") |
| Date | `signal_card.date` | Formatted as "Mon D, YYYY". Only rendered when non-null. |

Cards use a golden ratio aspect (`aspect-[5/8]`) for consistent proportions. Footer pins to bottom via flexbox `mt-auto`.

**What is NOT on the signal card**: implications, entities, relationships, sentiment, metrics. These live in the Signal Panel.

#### Empty State

"No signals yet. Signals will appear here as they're processed."

#### Interactions

- Click signal card → open Signal Panel (right overlay)
- Scroll → infinite scroll / load more
- Search → full-text search within scope
- Sort → reorder grid

#### Design Reference

`viewer - findings.png` (masonry grid), `iPad Pro 12.9_ - 3.png` (signal grid with topic tabs).

---

### 3. Signal Panel

**Purpose**: Display signal detail and enable entity navigation. The primary read surface.

**URL**: `/projects/:projectId/signals/:signalId` (deep-linkable; renders as overlay when navigated from masonry)

**Layout**: Right panel overlay. ~480px wide, full viewport height. Slides in from the right edge. The masonry grid remains visible and dimmed on the left. Clicking outside the panel or pressing Escape closes it.

This replaces the "bottom sheet" from the v1 spec. Bottom sheets are a mobile pattern. On desktop, a right panel keeps the feed visible and matches the interaction model of Gmail, Linear, Notion, and Superhuman.

#### Panel Header

| Element | Notes |
|---------|-------|
| Close button (X) | Top right. Closes panel, returns to masonry. |
| Open source link | Icon button. Opens source URL in new browser tab. |

#### Content Sections (top to bottom)

**1. Hero Image**

Full-width, max height ~240px, object-fit cover. Omitted if no image.

**2. Header**

| Element | Source | Notes |
|---------|--------|-------|
| Title | `signal_card.title` | Large, bold |
| Source line | domain, date, author | Favicon + "source.com · Sep 4, 2022 · by Author Name" |

**3. Description**

| Element | Source | Notes |
|---------|--------|-------|
| Description | `signal_card.description` | Full 2-3 sentence LLM summary. No truncation. |

**4. Implications**

| Element | Source | Notes |
|---------|--------|-------|
| Section label | "Implications" | Small, muted |
| Implications text | `signal_card.implications` | Full strategic analysis. References specific entities. No truncation. |

**5. Entities**

| Element | Source | Notes |
|---------|--------|-------|
| Section label | "Entities" | Small, muted |
| Entity chips | Entities via MENTIONS edges | Chip per entity: `[OpenAI ORG]` `[GPT-4 PROD]`. Type shown as small suffix. **Clickable → navigates to Entity Page.** |

Entity chips are the primary navigation mechanism out of this panel. They should be visually prominent — not buried at the bottom. Consider placing them immediately after the description, before implications, if testing reveals users miss them.

**6. Relationships**

| Element | Source | Notes |
|---------|--------|-------|
| Section label | "Relationships" | Small, muted |
| Relationship rows | RELATES_TO edges for entities in this signal | Each row: `Entity A → TYPE → Entity B` with strength. Entity names are clickable → Entity Page. |

Example:
```
OpenAI  →  CREATED  →  GPT-4         0.95
Sam Altman  →  LEADS  →  OpenAI      0.92
OpenAI  →  COMPETES_WITH  →  Google  0.78
```

#### What's Not Here

- **Metrics** (signal_strength, novelty_score, sentiment bars, maturity/horizon badges): These are pipeline internals. They don't help the user understand the signal. Defer to V2 when they can be contextualized (e.g., "stronger than 80% of signals in this community").
- **Related Signals horizontal scroll**: Entity chips do this job better. Click an entity → see all signals mentioning it. That's "related signals" powered by the knowledge graph instead of a simple similarity query.
- **Topic pills**: The community structure already organizes by theme. Adding topic pills inside a community is redundant.

#### Interactions

- Click entity chip → close panel, navigate to Entity Page (full page)
- Click entity name in relationship row → same behavior
- Click source URL → open in new browser tab
- Escape / click outside → close panel
- Scroll within panel → independent scroll, masonry scroll locked

#### Design Reference

`iPad Pro 12.9_ - 4.png` (signal detail with full content), `Node Exploration.png` (entity/relationship display patterns).

---

### 4. Entity Page

**Purpose**: Graph traversal. Browse all signals mentioning an entity, see connected entities, and hop to related entities. This is the most unique screen in Forage — the direct descendant of the "Node Exploration" design from Era 4.

**URL**: `/projects/:projectId/entities/:entityId`

**Layout**: Full page. This is a navigation destination that replaces the current view.

#### Top Bar

| Element | Position | Notes |
|---------|----------|-------|
| Breadcrumb | Left | `Project Name > Entity Name` (chains: `Project > OpenAI > Sam Altman > ...`) |
| Search input | Center | Search within signals mentioning this entity |
| Sort dropdown | Right | Sort signals by recency, strength, date |

#### Entity Header

| Element | Source | Notes |
|---------|--------|-------|
| Entity name | `entity.name` | Large, bold (e.g., "OpenAI") |
| Type badge | `entity.type` | Colored badge: "ORGANIZATION" |
| Mention count | `entity.mention_count` | e.g., "Mentioned in 47 signals" |
| Description | `entity.description` | Brief description from entity extraction |

#### Connected Entities

The heart of the graph browser. Other entities this one has relationships with, grouped by relationship type:

```
CREATED
  [GPT-4 PRODUCT]  [DALL-E PRODUCT]  [ChatGPT PRODUCT]

COMPETES WITH
  [Google ORGANIZATION]  [Meta ORGANIZATION]  [Anthropic ORGANIZATION]

LED BY
  [Sam Altman PERSON]  [Mira Murati PERSON]
```

Each entity chip is clickable → navigates to that entity's page. Breadcrumb extends. This is the graph traversal loop — the core interaction that makes Forage a knowledge graph browser.

Relationship groups are sorted by count (most connections first). Groups with only 1 relationship can be collapsed into an "Other" section if there are many sparse groups.

#### Signal Masonry

Below the entity header and connected entities: a full masonry grid of all signals that mention this entity. Reuses the same Signal Card component and Signal Panel overlay from Surface 2/3. The only difference is the data source — signals filtered by entity instead of by community.

#### Interactions

- Click connected entity chip → navigate to that entity's page (breadcrumb extends)
- Click signal card → open Signal Panel (same overlay behavior)
- Back / breadcrumb → return to previous entity or community view
- Search → search within signals mentioning this entity

#### Design Reference

`Node Exploration.png` — primary reference. The Tim Cook > Operations page with related content and signal masonry. Adapt the structure but replace "Following" with entity metadata (type badge, mention count, description).

---

### URL Import Drawer

**Purpose**: Add content to the system. Accessible from the "+" button in any top bar.

**Layout**: Drawer that slides in from the right (same panel slot as Signal Panel, but narrower — ~360px).

#### Content

| Element | Notes |
|---------|-------|
| URL input field | Text input with placeholder "Paste a URL..." Auto-validates URL format. |
| Submit button | Submits URL for processing |
| Processing queue | List of recently submitted URLs with status indicators |

#### Processing Status Indicators

| Status | Visual |
|--------|--------|
| Queued | Muted text, waiting icon |
| Processing | Animated spinner, current stage name (e.g., "Extracting...") |
| Complete | Green check. Card appears in relevant community. |
| Failed | Red indicator with error summary |

This is intentionally minimal. Bulk import (CSV, bookmarks) is V2.

---

## Navigation Model

### Flow

```
App Launch
  │
  │ auto-navigate to most recent project (or prompt to create one)
  ▼
Project Feed (community masonry) ◄──── project switcher dropdown
  │
  │ click community card
  ▼
Community View (sub-community masonry, recursive) ─── or ──┐
  │                                                          │
  │ click leaf community                                     │
  ▼                                                          │
Signal Masonry ◄─────────────────────────────────────────────┘
  │
  │ click signal card
  ▼
Signal Panel (right overlay) ───────────────────────────┐
  │                                                      │
  │ click entity chip                                    │
  ▼                                                      │
Entity Page (full page) ◄───┐                            │
  │                          │                            │
  │ click connected entity   │                            │
  └──────────────────────────┘ (graph traversal loop)     │
                                                          │
  ◄── breadcrumb / back button returns up hierarchy ──────┘
```

### Breadcrumb

The breadcrumb is the sole persistent navigation element. It appears in the top bar of every surface (except the Signal Panel, which is an overlay).

Format: `Project Name > Community > Sub-community > Entity Name`

Each crumb is clickable. The first crumb (project name) returns to the Project Feed.

### Browser Navigation

All navigation is URL-driven. Browser back/forward work correctly. Deep-linking to any URL renders the correct view with full breadcrumb context.

---

## URL Structure

| Surface | URL Pattern | Example |
|---------|-------------|---------|
| Project Feed | `/projects/:projectId` | `/projects/abc-123` |
| Community View | `/projects/:projectId/communities/:communityId` | `/projects/abc-123/communities/def-456` |
| Signal Detail | `/projects/:projectId/signals/:signalId` | `/projects/abc-123/signals/ghi-789` |
| Entity Detail | `/projects/:projectId/entities/:entityId` | `/projects/abc-123/entities/jkl-012` |

**Notes**:
- Community URLs don't encode nesting depth. The community ID resolves its ancestry via `parent_community_id`. Breadcrumb is reconstructed from the chain.
- Signal detail URLs include project ID for breadcrumb context. Signal IDs are globally unique.
- Entity detail URLs include project ID to scope the signal masonry to that project's signals.
- No `/projects` list URL. The app redirects `/` to the most recent project.

---

## Component Architecture

### Shared Components

| Component | Used In | Description |
|-----------|---------|-------------|
| `TopBar` | All surfaces except panel | Breadcrumb/switcher + search + sort + URL input button |
| `Breadcrumb` | Inside TopBar | Clickable path navigation |
| `ProjectSwitcher` | Inside TopBar (Project Feed) | Dropdown with project list + create |
| `MasonryGrid` | Project Feed, Signal Masonry, Entity Page | Responsive masonry layout container. Uses margin/padding gutter pattern for consistent column widths across all views. |
| `CommunityCard` | Project Feed, Community View | Community preview with thumbnail grid |
| `SignalCard` | Signal Masonry, Entity Page | Signal preview with hero image |
| `SignalPanel` | Overlay on any masonry view | Right panel with signal detail |
| `EntityChip` | Signal Panel, Entity Page | Clickable entity badge with type |
| `SearchInput` | TopBar | Full-text search with debounce |
| `URLImportDrawer` | Overlay from "+" button | URL input with processing queue |

### Component Hierarchy

```
App
├── ProjectFeed
│   ├── TopBar (ProjectSwitcher, SearchInput, sort, "+" button)
│   └── MasonryGrid
│       └── CommunityCard
├── SignalMasonry
│   ├── TopBar (Breadcrumb, SearchInput, sort, "+" button)
│   ├── MasonryGrid
│   │   └── SignalCard
│   └── SignalPanel (right overlay)
│       ├── PanelHeader (close, open source)
│       ├── HeroImage
│       ├── SignalHeader (title, source line)
│       ├── Description
│       ├── Implications
│       ├── EntityChipList
│       └── RelationshipList
├── EntityPage
│   ├── TopBar (Breadcrumb, SearchInput, sort)
│   ├── EntityHeader (name, type, count, description)
│   ├── ConnectedEntities (grouped EntityChips)
│   └── MasonryGrid
│       └── SignalCard
└── URLImportDrawer (overlay from any surface)
    ├── URLInput
    └── ProcessingQueue
```

---

## Implementation Decisions

Technical choices for the MVP frontend build.

### Masonry Layout

**`react-masonry-css`**. CSS Grid masonry is still a Working Draft with no stable browser support (earliest realistic production adoption: late 2026). `react-masonry-css` is lightweight, uses CSS columns under the hood with JS breakpoint management, and can be swapped for native CSS Grid masonry when browsers ship it.

### Data Fetching

**TanStack Query (React Query)**. The app is heavily interactive — panels, graph traversal, scroll restoration, navigation state. Server Components aren't the right fit. TanStack Query provides:

- Client-side caching (navigating back doesn't re-fetch)
- Infinite scroll pagination
- Background refetching
- Deployment-agnostic (works the same on Vercel, AWS, or local Docker)

The API is a separate FastAPI service (`NEXT_PUBLIC_API_URL`), so all data fetching is client-side.

### Schema Validation

**Zod**. Frontend schemas mirror the backend Pydantic response models. Schemas are defined once in a shared `/src/schemas/` directory, and types are derived via `z.infer`. Schemas validate at the API boundary (response parsing) and in test factories.

### Mock Strategy

**MSW (Mock Service Worker)**. The backend lacks most endpoints needed for the UI (projects, communities, entity detail, relationships). MSW handlers return realistic mock data matching the real API response shapes. This allows:

- Full frontend development without waiting for backend endpoints
- Tests use the same MSW mocks (no live backend dependency)
- When backend endpoints ship, remove mocks — the frontend doesn't change

### Loading States

**Skeleton loading**. Each card and panel section has a skeleton variant that matches its layout dimensions. Skeletons render while TanStack Query fetches.

### Error Handling

**shadcn toast and dialog**. Network errors and API failures surface as toasts (non-blocking) or modals (blocking, when user action is needed). Error boundaries catch React rendering errors at the surface level.

### Community Scoping

Communities are globally computed via Leiden clustering on the full entity graph. For per-project scoping, the backend will run clustering on the subgraph of entities from a project's signals. **For the frontend MVP, this is mocked** — MSW returns communities pre-scoped to a project. When the backend adds per-project clustering, the frontend works without changes.

---

## Data Model Mapping

### Neo4j → UI

| Neo4j Node/Edge | UI Component | Key Fields |
|----------------|--------------|------------|
| Signal (card JSON) | SignalCard, SignalPanel | title, hero_image, source_domain, date, description, implications |
| Entity | EntityChip, EntityPage header | name, type, description, mention_count |
| Community | CommunityCard | name, level, member_signal_ids (count), parent_community_id |
| MENTIONS (Signal → Entity) | EntityChipList in SignalPanel | Populates entity chips |
| RELATES_TO (Entity → Entity) | RelationshipList in SignalPanel, ConnectedEntities in EntityPage | relationship_type, strength |
| Signal fulltext index | SearchInput results | card_title, card_description, card_implications, card_topics, card_entity_names |

### API Endpoints Needed

| Endpoint | Surface | Purpose | Status |
|----------|---------|---------|--------|
| `GET /projects` | ProjectSwitcher | List projects with counts | New |
| `POST /projects` | ProjectSwitcher | Create project | New |
| `GET /projects/:id/communities` | Project Feed | Top-level communities | New |
| `GET /communities/:id` | Community View | Community with sub-communities | New |
| `GET /communities/:id/signals` | Signal Masonry | Paginated signals in community | New |
| `GET /signals/:id` | Signal Panel | Full signal data | Exists |
| `GET /signals/search` | Search | Full-text search | Exists |
| `GET /entities/:id` | Entity Page | Entity with connected entities | New |
| `GET /signals/by-entity/:id` | Entity Page | Signals mentioning entity | Exists |
| `GET /entities/:id/relationships` | Entity Page | Relationships for entity | New |
| `POST /signals` | URL Import | Submit URL for processing | Exists |

### Data Model Gap: Projects

The current Neo4j schema has no Project node. For MVP, add a Project node with `id`, `name`, `description`, `created_at`, `updated_at`. Link signals via `BELONGS_TO_PROJECT` edges. Communities are scoped to a project via their member signals.

---

## Interaction Patterns

### Masonry Grid

- **Columns**: Responsive — 1 on mobile, 2 on tablet, 3 on desktop, 4-5 on wide, 6-8 on ultra-wide (scales naturally to fill screen)
- **Card sizing**: Uniform width, variable height (image aspect ratio + content)
- **Loading**: First ~30 cards, then infinite scroll
- **Scroll restoration**: When returning from entity page or closing panel, scroll position restored

### Signal Panel (Right Overlay)

- **Trigger**: Click any signal card
- **Appearance**: Slides in from right edge, ~480px wide, full viewport height
- **Background**: Masonry grid dimmed but visible. Click outside closes panel.
- **Scroll**: Independent scroll within panel. Masonry scroll locked while panel open.
- **Deep link**: Navigating to `/projects/:id/signals/:signalId` opens panel over the appropriate masonry context.
- **Keyboard**: Escape closes. Arrow up/down navigates to prev/next signal in the masonry (panel content swaps).

### Entity Navigation

- **Entry**: Click entity chip in Signal Panel
- **Transition**: Panel closes, full page navigation to Entity Page
- **Graph traversal**: Connected entity chips on Entity Page link to other entity pages. Each hop extends the breadcrumb.
- **Return**: Breadcrumb and browser back button. Jump directly to any ancestor via breadcrumb click.
- **Cross-signal discovery**: Entity Page's signal masonry shows signals from across the entire project — revealing connections the user didn't know about.

### Search

- **Scope**: Always scoped to current context (project, community, or entity)
- **Implementation**: Neo4j fulltext index on 6 denormalized signal fields
- **Results**: Same masonry layout
- **Debounce**: 300ms on keystroke
- **Clear**: "X" button returns to unfiltered view

### Sorting

- **Default**: Recency (most recently processed first)
- **Options**: Recency, signal strength, novelty, publication date, alphabetical
- **Persistence**: Encoded in URL query parameter

---

## Visual Design

### Theme

**shadcn Olive/Emerald Vega theme** (already applied). Provides color tokens for background, foreground, card, primary, secondary, muted, accent, destructive. Dark mode via CSS variables. Tailwind CSS 4.

### Card Styling

All cards share the shadcn/ui base card:
- Rounded corners (theme border-radius)
- Subtle border or shadow
- Hover: shadow deepens
- Active: slight scale reduction

### Entity Type Colors

| Type | Color Intent |
|------|-------------|
| PERSON | Blue |
| ORGANIZATION | Purple |
| PRODUCT | Green |
| TECHNOLOGY | Teal |
| CONCEPT | Orange |
| LOCATION | Red |
| EVENT | Yellow |
| PUBLICATION | Indigo |
| ORGANISM | Lime |
| DISEASE | Rose |
| MATERIAL | Slate |

Colors derived from the Olive/Emerald theme's color scale.

### Typography

System font stack (Inter or similar sans-serif). No custom fonts for MVP.

---

## Responsive Behavior

| Breakpoint | Width | Masonry Columns | Signal Panel | Notes |
|-----------|-------|-----------------|--------------|-------|
| Mobile | < 640px | 1 | Full screen | Breadcrumb collapses |
| Small tablet | 640-768px | 1 | Full screen | |
| Tablet | 768-1024px | 2 | Full screen | Breadcrumb truncates middle |
| Desktop | 1024-1280px | 3 | Right panel ~480px | |
| Wide | 1280-1536px | 4 | Right panel ~480px | Primary target |
| Extra wide | 1536-1920px | 5 | Right panel ~480px | |
| Ultra wide | 1920-2560px | 6 | Right panel ~480px | |
| QHD+ | 2560px+ | 7-8 | Right panel ~480px | Text and icons scale up one tier for readability |

### Mobile Adaptations

- Breadcrumb: current + parent only, "..." for ancestors
- Search: collapses to icon, expands on tap
- Signal Panel: full screen (not side panel)
- Entity Page: sections stack vertically
- Project switcher: full-width dropdown

---

## V2 Roadmap

Features explicitly deferred from MVP:

### User-Created Collections
Separate from system communities. Pinterest board model — user-created, manually curated. Appears alongside communities in Project Feed.

### Canvas / Board Mode
Freeform spatial workspace (React Flow). Drag signals from masonry onto a canvas. Stickies, annotations, images. For storytelling and sense-making with smaller signal subsets.

### Multi-User Collaboration
Organizations, project sharing with roles (Admin/Editor/Viewer), real-time canvas collaboration, comment threads.

### Agent-Driven Search
Complex search domain construction. AI agents explore and bring back relevant URLs. Auto-ingestion through pipeline.

### Signal Metrics Display
Contextualized metrics (e.g., "stronger than 80% of signals in this community") rather than raw numbers. Requires enough signals to make relative comparisons meaningful.

### ~~Community Descriptions & Images~~ (Done)
Implemented: LLM-generated thematic titles and descriptions via community enrichment service. Hero images and thumbnail URLs served through API. Tier 2 analytical fields (entity_count, dominant_topics, dominant_entity_types, dominant_relationship_types, source_domains, source_diversity) computed and stored.

### Curation Feedback
"More like this" / "Less like this" on cards. Feedback trains clustering and relevance.

### Batch Import
Bulk URL import from CSV, browser bookmarks, Slack export. Processing queue visualization.

### Enhanced Entity Features
Embedding visualization (2D projection), entity timeline, entity comparison, relationship graph mini-visualization.

### Filter Panel
Faceted filtering by date range, signal strength, maturity, entity type, horizon type. Deferred because search + sort covers MVP needs.

### Topic Pills
Horizontal filter pills derived from signal topics. Deferred because community structure provides thematic organization.

### Settings Page
Theme toggle, card density, default sort, API keys. For MVP, light/dark toggle can be a button in the top bar if needed.

---

## Design History

Forage has been through 5 major design eras. The full design history with detailed analysis of each era is preserved in [ui-spec-v1-superseded.md](ui-spec-v1-superseded.md#design-history-and-rationale). Key through-lines across every era:

1. **Signals are the atomic unit** — whether called "sources", "findings", or "signals"
2. **Hierarchical clustering** — content groups into higher-order structures
3. **Image-forward cards** — hero images prominent in every design
4. **The masonry grid** — appears in every era for browsing at leaf level
5. **Entity navigation** — the Era 4 "Node Exploration" design is the direct ancestor of the Entity Page

### What This Version Changes from V1 Spec

| V1 Spec | V2 Spec | Rationale |
|---------|---------|-----------|
| 6 screens | 4 surfaces | Fewer layers, faster to signals |
| Projects Home page | Project dropdown switcher | Single user with 1-3 projects doesn't need a page |
| Bottom sheet for signal detail | Right panel overlay | Desktop-native pattern, keeps feed visible |
| 8 sections in signal detail | 6 sections | Removed metrics, related signals, topic pills |
| Settings page | Deferred to V2 | Not needed for MVP |
| Filter panel | Deferred to V2 | Search + sort covers MVP |
| Topic pills | Deferred to V2 | Community structure provides thematic organization |
| AI Summary section | Description on CommunityCard | community.description now in schema; generation pipeline pending |
| No URL input mechanism | URL Import Drawer | Essential — no way to add content otherwise |
| No processing visibility | Processing queue in drawer | User needs to see pipeline status |

---

## Design References

All historical design files: `/docs/designs/`. Full file-by-file mapping in [ui-spec-v1-superseded.md](ui-spec-v1-superseded.md#design-references).

Key references for current spec:

| Reference | Used For |
|-----------|----------|
| `MacBook Pro 14_ - 8.png` | Project Feed — cluster drill-down without sidebar |
| `MacBook Pro 14_ - 10.png` | Project Feed — masonry community cards |
| `viewer - findings.png` | Signal Masonry — masonry grid of signal cards |
| `iPad Pro 12.9_ - 4.png` | Signal Panel — signal detail content layout |
| `Node Exploration.png` | Entity Page — entity-centric layout with connected content |
| `forage - projects.png` | Project switcher — project card reference |
