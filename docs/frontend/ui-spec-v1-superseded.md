# Frontend UI Specification (V1 — Superseded)

> **SUPERSEDED**: This document has been replaced by [ui-spec.md](ui-spec.md). It is retained as historical reference for the design discussion and rationale that led to the current spec. Do not build from this document.

> **Audience**: Anyone building, designing, or reviewing the Forage frontend — the web-based interface for browsing, discovering, and navigating the signal intelligence knowledge graph.

> **Status**: Superseded. See [ui-spec.md](ui-spec.md) for the current MVP specification.

## Table of Contents

- [Product Context](#product-context)
- [Design Philosophy](#design-philosophy)
- [Design History and Rationale](#design-history-and-rationale)
- [Information Architecture](#information-architecture)
- [Screen Specifications](#screen-specifications)
  - [1. Projects Home](#1-projects-home)
  - [2. Project View (Community Grid)](#2-project-view-community-grid)
  - [3. Signal Masonry](#3-signal-masonry)
  - [4. Signal Detail Sheet](#4-signal-detail-sheet)
  - [5. Entity Detail Page](#5-entity-detail-page)
  - [6. Settings](#6-settings)
- [Navigation Model](#navigation-model)
- [URL Structure](#url-structure)
- [Component Architecture](#component-architecture)
- [Data Model Mapping](#data-model-mapping)
- [Interaction Patterns](#interaction-patterns)
- [Visual Design](#visual-design)
- [Responsive Behavior](#responsive-behavior)
- [V2 Roadmap](#v2-roadmap)
- [Design References](#design-references)

---

## Product Context

### What Forage Is

Forage is a **signal intelligence platform** that takes URLs, extracts web content, structures it with LLMs, resolves entities, builds a knowledge graph of entities and relationships, and surfaces strategic implications. It's an automated intelligence analyst that builds a structured knowledge base from raw web content.

### The MVP User

Single user. Pre-populated with existing links collected over years (10K+ URLs, ingested incrementally). No search yet, no collaboration, no real-time collection. The user experience is:

> "I've fed thousands of links into this system. Now help me browse, discover, and navigate the connections it found."

### Primary Job-to-be-Done

**"Show me what my signal intelligence system discovered in my collected links."**

This means the MVP is a **personal knowledge base viewer** with intelligent organization (communities from Leiden clustering), rich signal detail (LLM-generated analysis), and graph-powered navigation (entity traversal across signals).

### What the Pipeline Produces

Each URL submitted to Forage goes through a 6-stage pipeline:

1. **Content Fetching** — extracts article text, images, metadata
2. **Structuring** — LLM generates title, description, topics, sentiment, strength, maturity
3. **Entity Extraction** — hybrid GLiNER + LLM identifies 11 entity types
4. **Graph Linking** — LLM discovers ~37 relationship types between entities
5. **Implications** — LLM generates strategic analysis grounded in entities and relationships
6. **Image Generation** — AI generates hero image when no OG image exists

The result is a rich SignalCard with structured metadata, plus a knowledge graph of entities and relationships that spans across signals. Communities are detected via Leiden clustering on the entity graph.

---

## Design Philosophy

### Masonry-First, Canvas-Later

The primary browsing experience is a **Pinterest-style masonry grid**. This decision was made after evaluating the tension between two interaction models:

- **Canvas/Board** (FigJam, Muse): User positions items spatially, infinite pan/zoom, freeform. Great for sense-making with small sets. Breaks at scale.
- **Masonry/Tiled** (Pinterest, Are.na): Auto-laid out, scrollable. Great for discovery and browsing at scale. Low friction.

With 5000+ signals across 200+ communities, manual spatial arrangement becomes a chore. No canvas app successfully handles thousands of freely-positioned items with full detail — they all partition into nested views (Muse), switch to grids (Raindrop.io), or lag (FigJam at 200+ stickies).

**Decision**: Masonry grid is the primary view. Canvas/board mode is V2 — a curated workspace where users drag a subset of signals for active sense-making and storytelling.

### Content Is the Navigation

No sidebar, no tree view. The cluster/community cards themselves are the navigation. Click a card to drill deeper. Breadcrumb to go back up. This follows the Pinterest pattern: no persistent navigation chrome, the grid is the navigation.

Previous Forage designs tested both a full sidebar tree (showing the entire taxonomy) and a breadcrumb-only approach. The sidebar tree doesn't scale to 200+ communities at 3+ nesting levels — it becomes unwieldy. The breadcrumb-only approach was cleaner and let the content take center stage.

### Entity Navigation Is the Differentiator

The knowledge graph — entities with typed relationships spanning across signals — is what makes Forage different from every bookmark manager, note app, and research tool. Entity chips on signal cards link to dedicated Entity Detail pages where users can traverse the graph: entity → related signals → related entities → more signals.

This "bridge navigation" is first-class UI, not a footnote in a detail sheet. It's the Pinterest "More like this" pattern applied to a knowledge graph instead of visual similarity.

### System-Generated vs. User-Created Separation

Communities (system-generated via Leiden clustering) and Collections (user-created groupings) are kept separate, like Pinterest's distinction between algorithmic topic suggestions and user-created boards. This prevents confusion about what's "real" (discovered by the algorithm) vs. what's manually curated.

**MVP**: Communities only. Collections are V2, arriving alongside the canvas/board mode.

---

## Design History and Rationale

Forage has been through at least 4 major design iterations. This section documents the evolution and what was learned from each, to inform and justify the current architecture.

### Era 1: iPad "Humanistic" App (2018-2019)

**What it was**: iPad-native app for team research workflows at forageapp.io. Left sidebar with cascading hierarchy: Sources (1952) > Findings (371) > Insights (99) > Themes (20) > Pillars (6). Multiple roles (Admin, Editor, Viewer). Integrations (Forager bot, Slack, Salesforce, VisionCritical).

**Key patterns introduced**:
- List view as primary (source rows with thumbnail, title, description, tags)
- Split-pane preview (click source, article opens on right)
- New Source modal with URL auto-population
- Project creation wizard (title > description > keywords)
- Role-based access with project membership
- Dark mode variant
- Swipe actions on list rows

**What carried forward**: Signal card structure (thumbnail + title + description + metadata), project as top-level container, multi-format content support (URLs, PDFs, images, text).

**What was dropped**: Complex sidebar hierarchy (Sources/Findings/Insights/Themes/Pillars refinement funnel), team collaboration features (deferred to V2+), iPad-first design (now desktop web-first).

**Design references**: `admin - sources.png`, `admin - sources preview website.png`, `editor - new source.png`, `viewer - findings.png`, `viewer - insights.png`, `side bar - large.png`, `forage - new project - *.png`, `admin - profile.png`, `admin - project *.png`, `admin - settings members.png`

### Era 2: Desktop "Search the Curated Web" (2019-2020)

**What it was**: Pivot to a search-engine experience. Renaissance painting landing page with centered "Forage — Search the curated web" search bar. A query (e.g., "How do I renovate my backyard?") generates a project with an AI summary and a grid of cluster cards.

**Key patterns introduced**:
- Search-driven project creation (query → structure)
- AI-generated summaries at every cluster level with "Is this helpful?" feedback
- Cluster cards as primary navigation unit (title, description, hero image, thumbnail strip, signal count)
- Recursive drill-down (same layout at every depth, breadcrumb navigation)
- Two sidebar approaches tested: full tree vs. breadcrumb-only
- "Today" feed (cross-project chronological view)
- "Keep" / "Filter" / "Share" action buttons
- Light and dark mode variants
- "Today / Library / Canvas" view toggle conceptualized

**What carried forward**: Cluster cards as navigation units, recursive same-layout-at-every-depth, AI summaries, breadcrumb navigation, masonry grid for signals.

**What was dropped**: Search-as-entry-point (deferred — future agent-driven search), sidebar tree (doesn't scale), "Is this helpful?" feedback loop (MVP doesn't need training).

**Key design tension resolved**: The sidebar tree (MacBook Pro 14" - 9) vs. no-sidebar (MacBook Pro 14" - 8, 10) was tested in parallel designs. The no-sidebar approach won — it's cleaner, scales better, and lets content be the navigation.

**Design references**: `MacBook Pro 14_ - 6.png` (landing), `MacBook Pro 14_ - 7.png` (project view, minimal), `MacBook Pro 14_ - 8.png` (cluster drill-down, no sidebar), `MacBook Pro 14_ - 9.png` (with sidebar tree), `MacBook Pro 14_ - 10.png` (project view, masonry), `MacBook Pro 14_ - 11.png` (Today feed), `MacBook Pro 14_ - 2.png` (light mode), `MacBook Pro 14_ - 3.png` (dark mode)

### Era 3: iPad "Signals" Grid (2019)

**What it was**: iPad signal-level browsing with horizontal topic filter tabs (AR/VR, Blockchain/Crypto, Computing/Software, Futures, Machine Intelligence, Media).

**Key patterns introduced**:
- Signal cards in true masonry grid
- Topic filter pills for horizontal navigation
- Signal detail as full reading experience (hero, title, source, date, author, full text, implications)
- Sentiment chips (Positive 95%, Confident 78%)

**What carried forward**: Masonry signal cards, topic filtering, rich signal detail with sentiment/metrics display.

**Design references**: `iPad Pro 12.9_ - 3.png` (signal grid with topic tabs), `iPad Pro 12.9_ - 4.png` (signal detail sheet)

### Era 4: Canvas/Board Concept (2020+)

**What it was**: Spatial canvas experiments inspired by Muse, FigJam, and Confluence boards.

**Key patterns introduced**:
- Freeform canvas with signal cards freely positioned
- Floating bottom toolbar (pointer, filter, clipboard, pin, chat, text, pencil)
- Cluster card stacking/grouping on the board
- Filter tags with Input/Terms/Output toggles
- "Node Exploration" page — Pinterest-style entity detail (Tim Cook > Operations) with AI summary, hero image, "Following" badge, related topic pills, signal masonry
- "Today / Library / Canvas" toggle realized

**What carried forward**: The Node Exploration design is the direct ancestor of the Entity Detail Page. The canvas concept is deferred to V2 as a workspace mode.

**What was dropped for MVP**: Freeform spatial arrangement (doesn't scale to 5000+ signals), floating annotation toolbar (V2 with canvas), stickies and manual annotations.

**Critical insight**: The Node Exploration design (entity-centric page with summary, connected content, signal masonry) was the most forward-looking design in the archive and the closest to what the current data model enables. It directly informs the Entity Detail Page specification.

**Design references**: `forage - canvas.png` (iPad canvas), `newest canvas.png` (desktop board with clusters), `Node Exploration.png` (entity detail page — key reference), `IMG_0024.jpg` / `IMG_0025.jpg` / `IMG_0026.jpg` (Muse app inspiration)

### Era 5: App Map

A comprehensive 38-page sitemap was designed showing the full application architecture: Landing > Login > Admin Root > {Org management, User Settings, Projects} > Project Details with Signals Tab + Insights Tab, each with Grid/List/Filter/Search views. Signal and Trend CRUD operations.

**What carried forward**: The hierarchical navigation structure (projects contain views, views contain signals). The concept of multiple view types (grid, list, filtered) within a project.

**What was simplified for MVP**: The 38-page architecture is reduced to 6 screens. No org management, user settings, authentication, billing, or role-based views. Single user, single view type (masonry) per screen.

**Design reference**: `app map.png`

### Through-Lines Across Every Era

Some patterns have been consistent across every generation of Forage design:

1. **Signals are the atomic unit** — whether called "sources", "findings", or "signals"
2. **Hierarchical clustering** — sources group into higher-order structures
3. **AI-generated summaries** at every organizational level
4. **Image-forward cards** — hero images have been prominent in every design
5. **The masonry grid** — appears in every era for browsing at the leaf level
6. **Search + Browse as dual modes** — search to find, browse to discover
7. **The canvas dream** — spatial arrangement has been aspirational since Era 4, always alongside (never replacing) the structured grid

### What's New in This Version

The current data model is significantly richer than what any previous design surfaced:

- **Entities** (11 types) with embeddings and graph relationships — no previous UI had entity navigation
- **Typed relationships** (~37 canonical types with confidence scores) — the knowledge graph is new
- **Community detection** (Leiden clustering) — algorithmic grouping replaces manual hierarchy
- **Rich signal metrics** (strength, novelty, sentiment, maturity, horizon type) — more metadata than "Positive 95%"
- **AI-generated hero images** (Gemini) — when no OG image exists from the source
- **Implications** — grounded strategic analysis referencing specific entities and relationships

---

## Information Architecture

### Hierarchy

```
Projects Home
  └─ Project
       └─ Community (recursive — can contain sub-communities)
            └─ Signals (leaf level)
                 └─ Signal Detail (overlay)
                      └─ Entity Detail (full page, graph traversal)
```

### Content Types

| Content Type | Description | UI Representation |
|-------------|-------------|-------------------|
| **Project** | Top-level container for a collection of signals | Card on Projects Home |
| **Community** | System-generated thematic cluster (Leiden algorithm) | Card in community grid |
| **Signal** | A processed URL with LLM-generated analysis | Card in masonry grid, detail sheet |
| **Entity** | A named thing found across signals (11 types) | Chip in signal detail, dedicated page |
| **Relationship** | Typed connection between entities with confidence | Row in signal detail, edge in entity page |

### Organizational Model

```
┌─────────────────────────────────────────────┐
│  SYSTEM-GENERATED (algorithmic)             │
│                                             │
│  Project                                    │
│    └─ Communities (Leiden clustering)        │
│         └─ Sub-communities (hierarchical)   │
│              └─ Signals (via entity membership) │
│                   └─ Entities (MENTIONS edges) │
│                        └─ Relationships (RELATES_TO edges) │
└─────────────────────────────────────────────┘

┌─────────────────────────────────────────────┐
│  USER-CREATED (manual curation) — V2        │
│                                             │
│  Collections / Boards                       │
│    └─ Curated subsets of signals            │
│    └─ Stickies, annotations, images         │
│    └─ Spatial arrangement (canvas)          │
└─────────────────────────────────────────────┘
```

System-generated communities and user-created collections are separate concepts, following Pinterest's model: boards (user-created) coexist with algorithmic topic clusters (system-generated) but are distinct UI surfaces.

---

## Screen Specifications

### 1. Projects Home

**Purpose**: Entry point to the application. Browse and manage projects.

**URL**: `/projects`

**Layout**: Responsive card grid (2-4 columns depending on viewport).

#### Content

**Page header**:
- Forage logo/wordmark (top left)
- "New Project" button (top right)
- Settings gear icon (top right)

**Project cards** (one per project):

| Element | Source | Notes |
|---------|--------|-------|
| Title | Project name | Bold, primary text |
| Description | Project description | 2-line truncation |
| Signal count | Count of signals in project | e.g., "1,247 signals" |
| Community count | Count of top-level communities | e.g., "24 communities" |
| Thumbnail mosaic | Hero images from top 4 signals | 2x2 grid of cropped thumbnails |
| Last updated | Most recent signal completion date | Relative time ("3 hours ago") |

**Empty state**: When no projects exist, show a centered prompt: "Create your first project to get started" with a prominent "New Project" button.

**New Project flow**: Modal dialog with:
- Title field (required)
- Description field (optional, 140 character limit — following the pattern from previous designs)
- Create button

Projects are lightweight containers at this stage — no keywords, no search configuration (those come with agent-driven search in future versions).

#### Interactions

- Click project card → navigate to Project View (`/projects/:id`)
- Click "New Project" → open New Project modal
- Project card more menu (three dots) → Edit, Delete

#### Design Reference

`forage - projects.png` — the project grid with Space Exploration, Future of Food, etc. This design is almost exactly what's needed. Evolve with the Olive/Emerald theme and current card style.

---

### 2. Project View (Community Grid)

**Purpose**: Browse the thematic communities discovered within a project's signals.

**URL**: `/projects/:projectId`
**Recursive sub-community URL**: `/projects/:projectId/communities/:communityId`

**Layout**: Masonry grid of community cards with top navigation bar.

#### Top Bar

| Element | Position | Notes |
|---------|----------|-------|
| Breadcrumb | Left | `Projects > Project Name > Community > Sub-community` |
| Search input | Center | Full-text search within project (uses Neo4j fulltext index) |
| Filter button | Right | Opens filter panel (by entity type, date range, signal count) |
| Sort dropdown | Right | Sort communities by: signal count, name, recency |

The breadcrumb is the primary navigation mechanism. Click any crumb to jump back to that level. The first crumb ("Projects") always returns to Projects Home.

#### AI Summary (collapsible)

At the top of the community grid, below the top bar:

| Element | Source | Notes |
|---------|--------|-------|
| Summary text | `community.report` field | LLM-generated summary of the community/project. Collapsible — expanded on first visit, collapsed on return visits. |
| Hero image | Best signal hero image in the community | Large image to the right of summary text |
| "Is this helpful?" | Feedback mechanism | V2 — placeholder for training feedback loop |

**Note**: Community reports (`community.report`) are not yet implemented in the pipeline. For MVP, this section can be omitted or show a placeholder. When community reports are built, this section activates automatically.

#### Community Cards

Each community is represented as a card in the masonry grid:

| Element | Source | Notes |
|---------|--------|-------|
| Name | `community.name` | Bold title |
| Summary snippet | First 2 lines of `community.report` | Truncated with ellipsis. Placeholder text if report not yet generated. |
| Signal count | `len(community.member_signal_ids)` | e.g., "121 signals" |
| Sub-community count | Count of child communities | Only shown if > 0, e.g., "8 sub-topics" |
| Thumbnail grid | Hero images from top 4 member signals | 2x2 mosaic, cropped to fill |
| Visual depth indicator | Presence of sub-communities | Subtle stacking/layered shadow effect on the card to convey "there's stuff inside here" |

**Community card sizing**: Cards should have uniform width within the masonry column but can vary in height based on content. The thumbnail grid is always square (fixed aspect ratio). Description text truncates to 2 lines.

#### Recursive Behavior

Communities can contain sub-communities (via `community.level` and `community.parent_community_id`). When a user clicks a community card:

- **If it has sub-communities**: Navigate to the same Community Grid layout, showing sub-community cards. Breadcrumb extends: `Projects > Human AI > Ethics & Regulation`.
- **If it's a leaf community** (no sub-communities, only signals): Navigate to Signal Masonry view.
- **If it has both sub-communities AND direct signals**: Show sub-community cards at the top, with a "Signals" section below (or a toggle). Prefer showing sub-communities as the primary content.

The same page layout is used at every depth level. Only the breadcrumb and content change.

#### Interactions

- Click community card → drill into community (recursive) or signal masonry (leaf)
- Click breadcrumb crumb → jump to that level
- Search → filters communities and signals matching the query
- Filter/Sort → modify the community grid display

#### Design Reference

`MacBook Pro 14_ - 8.png` (cluster drill-down with hero image, no sidebar), `MacBook Pro 14_ - 10.png` (project view with masonry cluster cards). The cluster card pattern (title, description, image, thumbnail strip, count) is the same component used here, evolved with the current data model and theme.

---

### 3. Signal Masonry

**Purpose**: Browse individual signals within a leaf community, search results, or entity context.

**URL**: `/projects/:projectId/communities/:communityId` (when community is a leaf)

**Layout**: Pinterest-style masonry grid with variable-height cards.

#### Top Bar

Same structure as Project View:

| Element | Position | Notes |
|---------|----------|-------|
| Breadcrumb | Left | Full path including community hierarchy |
| Search input | Center | Full-text search within current scope |
| Filter button | Right | Filter panel |
| Sort dropdown | Right | Sort by: date, signal strength, novelty, recency |

#### Topic Pills

Horizontal scrollable row of filter pills below the top bar:

| Element | Source | Notes |
|---------|--------|-------|
| Topic pills | `signal_card.topics` aggregated across all signals in view | e.g., [AI], [Ethics], [Regulation], [OpenAI], [Policy] |

Clicking a pill filters the masonry to show only signals with that topic. Multiple pills can be active (AND filter). Active pills are visually highlighted. "Clear all" option when any pill is active.

#### Signal Cards

Each signal is a masonry card:

| Element | Source | Notes |
|---------|--------|-------|
| Hero image | `signal_card.hero_image` | Full-width at top of card. Variable height based on image aspect ratio. If no image, card starts with title. |
| Source favicon | Derived from `signal_card.source_domain` | Small icon, 16x16 |
| Source domain | `signal_card.source_domain` | Small text next to favicon |
| Title | `signal_card.title` | Bold, 2-line max truncation |
| Subtitle | `signal_card.subtitle` | Regular weight, 1-line truncation. Omitted if null. |
| Date | `signal_card.date` | Formatted relative or absolute depending on recency |
| More menu | Three dots icon | Overflow menu (see below) |

**Signal card sizing**: Cards have uniform width within masonry columns. Height varies based on: image aspect ratio + title length + presence of subtitle. This creates the characteristic Pinterest waterfall effect.

**More menu options** (three dots):
- Open source URL (external link)
- Copy link
- (V2: Add to collection, More like this, Less like this)

**What is NOT on the signal card**: Description, implications, entities, relationships, sentiment, metrics. These are reserved for the Signal Detail Sheet. The card is intentionally minimal — image, title, source, date — to keep the masonry scannable.

#### Empty State

When a community has no signals (or all are still processing): "No signals yet. Signals will appear here as they're processed."

#### Interactions

- Click signal card → open Signal Detail Sheet (overlay)
- Click topic pill → toggle filter
- Scroll → infinite scroll / pagination (load more signals)
- Search → full-text search within scope
- Sort → reorder masonry grid

#### Design Reference

`viewer - findings.png` (masonry grid of signal cards), `iPad Pro 12.9_ - 3.png` (signal grid with topic tabs). The card treatment follows the pattern from Era 2/3 designs: source favicon + domain at top, hero image, title, date.

---

### 4. Signal Detail Sheet

**Purpose**: Display complete signal data and enable entity/relationship navigation.

**URL**: `/projects/:projectId/signals/:signalId` (deep-linkable, but renders as overlay when navigated from masonry)

**Layout**: Half-sheet overlay on desktop (slides up from bottom, masonry dimmed behind). Full-screen on mobile. Does not navigate away from the masonry view — the user never loses their place.

#### Sheet Header

| Element | Notes |
|---------|-------|
| Back arrow | Returns to previous signal (if navigating via related signals) or closes sheet |
| Close button (X) | Closes the sheet, returns to masonry |
| Open in new tab icon | Opens the source URL in a new browser tab |

#### Content Sections (top to bottom)

**1. Hero Image**

| Element | Source | Notes |
|---------|--------|-------|
| Hero image | `signal_card.hero_image` | Full-width, max height ~300px, object-fit cover |

**2. Header**

| Element | Source | Notes |
|---------|--------|-------|
| Title | `signal_card.title` | Large, bold |
| Subtitle | `signal_card.subtitle` | Regular weight, below title. Omitted if null. |
| Source line | `signal_card.source_domain`, `signal_card.date`, `signal_card.author` | Favicon + "source.com  ·  Sep 4, 2022  ·  by Author Name" |
| Source URL | `signal_card.source_url` | Small, truncated, clickable → opens in new tab |

**3. Description**

| Element | Source | Notes |
|---------|--------|-------|
| Description | `signal_card.description` | Full 2-3 sentence LLM-generated summary. No truncation. |

**4. Implications**

| Element | Source | Notes |
|---------|--------|-------|
| Section header | "Implications" | |
| Implications text | `signal_card.implications` | Full strategic analysis paragraph. References specific entities. No truncation. |

**5. Entities**

| Element | Source | Notes |
|---------|--------|-------|
| Section header | "Entities" | |
| Entity chips | Entities from MENTIONS edges | Chip per entity: `[OpenAI ORG]` `[GPT-4 PRODUCT]` `[Sam Altman PERSON]`. Type shown as small badge/suffix. **Chips are clickable → navigate to Entity Detail Page.** |

Entity chips are color-coded or badged by type:
- PERSON, ORGANIZATION, PRODUCT, TECHNOLOGY, CONCEPT, LOCATION, EVENT, PUBLICATION, ORGANISM, DISEASE, MATERIAL

Each chip shows: entity name + type abbreviation (e.g., "OpenAI ORG", "GPT-4 PROD", "Ethics CONCEPT").

**6. Relationships**

| Element | Source | Notes |
|---------|--------|-------|
| Section header | "Relationships" | |
| Relationship rows | From RELATES_TO edges for entities in this signal | Each row: `Entity A → RELATIONSHIP_TYPE → Entity B` with confidence score (e.g., 0.95). Entity names are clickable → Entity Detail Page. |

Example rows:
```
OpenAI  →  CREATED  →  GPT-4         (0.95)
Sam Altman  →  LEADS  →  OpenAI      (0.92)
OpenAI  →  COMPETES_WITH  →  Google  (0.78)
```

**7. Related Signals**

| Element | Source | Notes |
|---------|--------|-------|
| Section header | "Related Signals" | |
| Signal cards | From API: `/signals/:id/related` | Horizontal scrollable row of mini signal cards (compact version: small thumbnail, title, source domain). Click → the detail sheet updates in place (content transitions to the new signal, back button retraces). |

The related signals section enables the "link-hopping" pattern: users can follow connections between signals without ever closing the sheet or losing context. A back/forward button in the sheet header lets users retrace their path.

**8. Metrics**

| Element | Source | Notes |
|---------|--------|-------|
| Section header | "Metrics" | |
| Signal strength | `signal_card.signal_strength` | Visual bar (e.g., ████░░ 0.72) |
| Novelty score | `signal_card.novelty_score` | Visual bar |
| Sentiment | `signal_card.sentiment.polarity` + `signal_card.sentiment.confidence` | Polarity as +/- value, confidence as bar |
| Maturity | `signal_card.maturity` | Badge: nascent / emerging / growth / mature / declining |
| Horizon type | `signal_card.signal_horizon_type` | Badge: weak_signal / emerging_pattern / trend / established / megatrend |
| Content type | `signal_card.content_type` | Text label |

#### Interactions

- Click entity chip → navigate to Entity Detail Page (sheet closes, full page navigation)
- Click entity name in relationship row → navigate to Entity Detail Page
- Click related signal card → sheet content updates in place (animated transition)
- Back button (in sheet header) → return to previous signal in the traversal stack
- Close button (X) → close sheet, return to masonry
- Click source URL → open in new browser tab
- Scroll within sheet → all content is scrollable within the sheet

#### Navigation Stack

The sheet maintains a navigation stack. As users click through related signals, each signal is pushed onto the stack. The back button pops the stack. When the stack is empty, back closes the sheet.

This creates a browsing experience similar to Wikipedia link-hopping or Pinterest pin-to-pin navigation, but within the overlay sheet.

#### Design Reference

`iPad Pro 12.9_ - 4.png` (signal detail with full content, sentiment chips), `Node Exploration.png` (entity-centric detail page — for the relationship/entity display patterns). The detail sheet combines the full-text reading experience from Era 1/3 with the entity navigation from Era 4.

---

### 5. Entity Detail Page

**Purpose**: Display entity information and enable graph traversal — browse all signals mentioning an entity, see connected entities, and hop to related entities.

**URL**: `/projects/:projectId/entities/:entityId`

**Layout**: Full page (not an overlay). This is a navigation destination that replaces the current view.

This is the most unique screen in Forage — the direct descendant of the "Node Exploration" design from Era 4. It's what makes Forage a knowledge graph browser, not just a bookmark manager.

#### Top Bar

| Element | Position | Notes |
|---------|----------|-------|
| Breadcrumb | Left | `Projects > Human AI > Ethics & Regulation > OpenAI` |
| Search input | Center | Search within signals mentioning this entity |
| Filter button | Right | Filter by date, signal strength, etc. |

#### Entity Header

| Element | Source | Notes |
|---------|--------|-------|
| Entity name | `entity.name` | Large, bold title (e.g., "OpenAI") |
| Type badge | `entity.type` | Colored badge: "ORGANIZATION" |
| Mention count | `entity.mention_count` | e.g., "Mentioned in 47 signals" |
| Description | `entity.description` | Brief description from entity extraction |

#### Connected Entities

Section showing other entities this one has relationships with:

| Element | Source | Notes |
|---------|--------|-------|
| Section header | "Connected Entities" | |
| Relationship groups | Grouped by `relationship_type` from RELATES_TO edges | Each group: relationship type as header, then entity chips below |

Example layout:
```
CREATED
  [GPT-4 PRODUCT]  [DALL-E PRODUCT]  [ChatGPT PRODUCT]

COMPETES WITH
  [Google ORGANIZATION]  [Meta ORGANIZATION]  [Anthropic ORGANIZATION]

LED BY
  [Sam Altman PERSON]  [Mira Murati PERSON]
```

Each entity chip is clickable → navigates to that entity's detail page. This is the graph traversal loop.

#### Related Topic Pills

| Element | Source | Notes |
|---------|--------|-------|
| Topic pills | Aggregated topics from all signals mentioning this entity | Horizontal scrollable row, same behavior as Signal Masonry |

#### Signal Masonry

Below the entity header and connected entities, a full masonry grid of all signals that mention this entity. Same layout and card design as Screen 3 (Signal Masonry).

This reuses the Signal Masonry component entirely — same cards, same interactions, same detail sheet behavior. The only difference is the data source (signals filtered by entity rather than by community).

#### Interactions

- Click connected entity chip → navigate to that entity's detail page (breadcrumb extends)
- Click signal card → open Signal Detail Sheet (same overlay behavior as Screen 3)
- Back / breadcrumb → return to previous entity or community view
- Topic pills → filter signals within this entity's scope
- Search → search within signals mentioning this entity

#### Design Reference

`Node Exploration.png` — this is the primary reference. The "Tim Cook > Operations" page with AI summary, hero image, "Following" badge, related topic pills, and signal masonry grid. Adapt the visual structure but replace the "Following" concept with entity metadata (type badge, mention count, description).

---

### 6. Settings

**Purpose**: Application configuration and project management.

**URL**: `/settings`

**Layout**: Simple form page with sections.

#### Sections

**Project Management**:
- List of projects with edit/delete actions
- Same project list as Projects Home but in a settings context

**Display Preferences**:
- Theme toggle (light/dark — building on the existing Olive/Emerald shadcn theme)
- Card density (compact/comfortable/spacious)
- Default sort order

**Processing Configuration** (future):
- API key management
- Extraction preferences
- Pipeline stage toggles

Settings is intentionally minimal for MVP. It's a necessary screen but not a focus area.

---

## Navigation Model

### Primary Navigation Flow

```
Projects Home ──────────────────────────────────────────────────────┐
  │                                                                 │
  │ click project card                                              │
  ▼                                                                 │
Project View (community grid) ────────────────────────────────────┐ │
  │                                                                │ │
  │ click community card (has sub-communities)                     │ │
  ▼                                                                │ │
Community View (sub-community grid) ──── [recursive, same layout] │ │
  │                                                                │ │
  │ click community card (leaf community)                          │ │
  ▼                                                                │ │
Signal Masonry ────────────────────────────────────────────────┐   │ │
  │                                                             │   │ │
  │ click signal card                                           │   │ │
  ▼                                                             │   │ │
Signal Detail Sheet (overlay) ─────────────────────────────┐   │   │ │
  │                              │                          │   │   │ │
  │ click related signal         │ click entity chip        │   │   │ │
  │ (sheet updates in place)     │                          │   │   │ │
  ▼                              ▼                          │   │   │ │
Signal Detail Sheet ◄───    Entity Detail Page              │   │   │ │
  (new signal, same sheet)    │                             │   │   │ │
                              │ click connected entity      │   │   │ │
                              ▼                             │   │   │ │
                         Entity Detail Page                 │   │   │ │
                           (graph traversal loop)           │   │   │ │
                                                            │   │   │ │
  ◄── breadcrumb / back button returns up the hierarchy ────┘   │   │ │
  ◄─────────────────────────────────────────────────────────────┘   │ │
  ◄─────────────────────────────────────────────────────────────────┘ │
  ◄───────────────────────────────────────────────────────────────────┘
```

### Breadcrumb

The breadcrumb is the sole persistent navigation element. It appears in the top bar of every screen (except the Signal Detail Sheet, which is an overlay).

Format: `Projects > Project Name > Community > Sub-community > Entity Name`

Each crumb is clickable and navigates directly to that level. The breadcrumb always starts with "Projects" (links to Projects Home).

### Browser Navigation

All navigation is URL-driven. Browser back/forward buttons work correctly at every level. Deep-linking to any URL renders the correct view with full breadcrumb context.

---

## URL Structure

| Screen | URL Pattern | Example |
|--------|-------------|---------|
| Projects Home | `/projects` | `/projects` |
| Project View | `/projects/:projectId` | `/projects/abc-123` |
| Community View | `/projects/:projectId/communities/:communityId` | `/projects/abc-123/communities/def-456` |
| Nested Community | `/projects/:projectId/communities/:communityId` | Same pattern, different community ID |
| Signal Detail | `/projects/:projectId/signals/:signalId` | `/projects/abc-123/signals/ghi-789` |
| Entity Detail | `/projects/:projectId/entities/:entityId` | `/projects/abc-123/entities/jkl-012` |
| Settings | `/settings` | `/settings` |

**Notes**:
- Community URLs don't encode the full nesting path. The community ID is sufficient to resolve its position in the hierarchy (via `parent_community_id`). The breadcrumb is reconstructed from the community's ancestry chain.
- Signal detail URLs include the project ID for context (breadcrumb rendering, related signals scope) but the signal ID is globally unique.
- Entity detail URLs include the project ID to scope the signal masonry to signals within that project.

---

## Component Architecture

### Shared Components

These components are reused across multiple screens:

| Component | Used In | Description |
|-----------|---------|-------------|
| `TopBar` | All screens except sheet | Breadcrumb + search + filter/sort controls |
| `Breadcrumb` | Inside TopBar | Clickable path navigation |
| `MasonryGrid` | Project View, Signal Masonry, Entity Detail | Responsive masonry layout container |
| `CommunityCard` | Project View, Community View | Community preview with thumbnail grid |
| `SignalCard` | Signal Masonry, Entity Detail, Related Signals | Signal preview with hero image |
| `SignalDetailSheet` | Overlay on any masonry view | Full signal data with entity/relationship navigation |
| `EntityChip` | Signal Detail, Entity Detail | Clickable entity badge with type indicator |
| `TopicPill` | Signal Masonry, Entity Detail | Filterable topic tag |
| `SearchInput` | TopBar | Full-text search with debounce |
| `FilterPanel` | TopBar (expandable) | Faceted filter controls |

### Component Hierarchy

```
App
├── ProjectsHome
│   └── MasonryGrid
│       └── ProjectCard (variant of CommunityCard)
├── ProjectView
│   ├── TopBar (breadcrumb, search, filter)
│   ├── AISummary (collapsible)
│   └── MasonryGrid
│       └── CommunityCard
├── SignalMasonry
│   ├── TopBar
│   ├── TopicPills
│   ├── MasonryGrid
│   │   └── SignalCard
│   └── SignalDetailSheet (overlay)
│       ├── SignalHeader
│       ├── SignalDescription
│       ├── SignalImplications
│       ├── EntityChipList
│       ├── RelationshipList
│       ├── RelatedSignals (horizontal scroll of mini SignalCards)
│       └── SignalMetrics
├── EntityDetail
│   ├── TopBar
│   ├── EntityHeader (name, type, count, description)
│   ├── ConnectedEntities (grouped EntityChips)
│   ├── TopicPills
│   └── MasonryGrid
│       └── SignalCard
└── Settings
    └── SettingsForm
```

---

## Data Model Mapping

### How Neo4j Data Maps to UI

| Neo4j Node/Edge | UI Component | Key Fields Used |
|----------------|--------------|-----------------|
| Signal (card JSON) | SignalCard, SignalDetailSheet | title, subtitle, hero_image, source_domain, date, description, implications, topics, sentiment, signal_strength, novelty_score, maturity, signal_horizon_type |
| Entity | EntityChip, EntityDetail header | name, type, description, mention_count |
| Community | CommunityCard | name, level, member_signal_ids (count), member_entity_ids, report, parent_community_id |
| MENTIONS (Signal → Entity) | EntityChipList in SignalDetail | Populates entity chips for a signal |
| RELATES_TO (Entity → Entity) | RelationshipList in SignalDetail, ConnectedEntities in EntityDetail | relationship_type, strength, reasoning |
| Signal fulltext index | SearchInput results | card_title, card_description, card_implications, card_topics, card_entity_names, card_relationships |

### API Endpoints Needed

Based on the existing API (`src/api/routes/`) and the screens above:

| Endpoint | Screen | Purpose |
|----------|--------|---------|
| `GET /projects` | Projects Home | List all projects with counts |
| `POST /projects` | Projects Home (New Project modal) | Create a new project |
| `GET /projects/:id` | Project View | Project details with community tree |
| `GET /projects/:id/communities` | Project View | Top-level communities for a project |
| `GET /communities/:id` | Community View | Community details with sub-communities and signals |
| `GET /communities/:id/signals` | Signal Masonry | Paginated signals within a community |
| `GET /signals/:id` | Signal Detail Sheet | Full signal data |
| `GET /signals/:id/related` | Signal Detail Sheet | Related signals (already exists) |
| `GET /signals/search` | Search | Full-text search (already exists) |
| `GET /entities/:id` | Entity Detail Page | Entity details with connected entities |
| `GET /signals/by-entity/:id` | Entity Detail Page | Signals mentioning entity (already exists) |
| `GET /entities/:id/relationships` | Entity Detail Page | Relationships for an entity |

**Note**: The existing API has `GET /signals/search`, `GET /signals/by-entity/:id`, and `GET /signals/:id/related`. The Project and Community endpoints will need to be added. The Project concept doesn't currently exist in the data model — it will need a new Neo4j node type or a lightweight wrapper.

### Data Model Gap: Projects

The current Neo4j schema has no Project node. Projects are needed as user-created containers that group signals. Options:

1. **Add a Project node to Neo4j** with `HAS_SIGNAL` edges to Signal nodes. Communities are scoped to a project via the signals they contain.
2. **Lightweight project metadata in a separate store** (SQLite, JSON file) that maps project IDs to lists of signal IDs. Communities are computed per-project.

For MVP, option 1 is simpler — a single datastore. The Project node would have: `id`, `name`, `description`, `created_at`, `updated_at`. Signals are linked via `BELONGS_TO_PROJECT` edges.

---

## Interaction Patterns

### Masonry Grid Behavior

- **Columns**: Responsive — 2 columns on small screens, 3 on medium, 4 on large
- **Card sizing**: Uniform width, variable height (determined by image aspect ratio + content)
- **Loading**: Initial page load shows first ~30 cards. Infinite scroll loads more.
- **Scroll restoration**: When returning from a signal detail or entity page, scroll position is restored

### Signal Detail Sheet

- **Trigger**: Click any signal card
- **Appearance**: Slides up from bottom of viewport. Desktop: covers right ~60% of viewport width, full height. Mobile: full screen.
- **Background**: Masonry grid is dimmed but visible. Clicking outside the sheet closes it.
- **Scroll**: Independent scroll within the sheet. Masonry scroll is locked while sheet is open.
- **In-place navigation**: Clicking "Related Signals" updates sheet content with animation (slide left/right). Back button retraces.
- **Deep link**: Navigating directly to `/projects/:id/signals/:signalId` opens the sheet over the appropriate masonry context.

### Entity Navigation

- **Entry point**: Click an entity chip in the Signal Detail Sheet
- **Transition**: Sheet closes, full page navigation to Entity Detail Page
- **Graph traversal**: On the Entity Detail Page, connected entity chips link to other entity pages. Each navigation extends the breadcrumb.
- **Return path**: Breadcrumb and browser back button. Users can jump directly to any ancestor level via breadcrumb.
- **Cross-signal discovery**: The Entity Detail Page's signal masonry shows signals from across the entire project that mention this entity — revealing connections the user may not have known about.

### Search

- **Scope**: Search is always scoped to the current context (project, community, or entity)
- **Implementation**: Uses the existing Neo4j fulltext index on 6 denormalized signal fields
- **Results**: Displayed in the same masonry layout as signal cards. Mixed results (communities and signals) are possible at the project level.
- **Debounce**: 300ms debounce on keystroke to avoid excessive queries
- **Clear**: "X" button in search input clears the query and returns to the unfiltered view

### Filtering

- **Filter panel**: Expandable panel below the top bar (not a sidebar)
- **Filter facets for MVP**:
  - Date range (from/to date picker)
  - Signal strength range (slider, 0.0 - 1.0)
  - Maturity (multi-select: nascent, emerging, growth, mature, declining)
  - Entity type (multi-select: PERSON, ORGANIZATION, TECHNOLOGY, etc.)
  - Horizon type (multi-select: weak_signal, emerging_pattern, trend, established, megatrend)
- **Active filters**: Shown as removable pills below the filter panel
- **Filter persistence**: Filters are URL-encoded as query parameters for shareability

### Sorting

- **Default sort**: Recency (most recently processed first)
- **Sort options**: Recency, signal strength (desc), novelty (desc), alphabetical (title), date (publication date)
- **Sort persistence**: Encoded in URL query parameter

---

## Visual Design

### Theme

The frontend uses the **shadcn Olive/Emerald Vega theme** (already applied in the latest commit). This provides:

- Color tokens for background, foreground, card, popover, primary, secondary, muted, accent, destructive
- Dark mode support via CSS variables
- Consistent typography and spacing through Tailwind CSS 4

### Typography

- **Headings**: System font stack (Inter or similar sans-serif if available)
- **Body**: Same system font stack
- **Monospace**: For technical content (entity IDs, URLs) if needed

### Card Styling

All cards (project, community, signal) share a base card component from shadcn/ui:

- Rounded corners (border-radius from theme)
- Subtle border or shadow
- Hover: slight elevation increase (shadow deepens)
- Active/pressed: slight scale reduction

### Entity Type Colors

Each entity type gets a consistent color for its badge/chip:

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

Exact color values should be derived from the Olive/Emerald theme's color scale to maintain visual harmony.

### Metric Visualizations

- **Signal strength**: Horizontal bar, filled proportionally (0.0-1.0), theme primary color
- **Novelty score**: Same bar treatment
- **Sentiment polarity**: Colored indicator — green for positive, red for negative, gray for neutral. Confidence shown as a smaller secondary bar.
- **Maturity badge**: Pill/tag with text, color varies by stage
- **Horizon type badge**: Pill/tag with text, color varies by type

---

## Responsive Behavior

### Breakpoints

| Breakpoint | Width | Masonry Columns | Signal Detail | Notes |
|-----------|-------|-----------------|---------------|-------|
| Mobile | < 640px | 1 | Full screen | Single column, simplified top bar |
| Tablet | 640-1024px | 2 | Full screen | Breadcrumb may truncate middle crumbs |
| Desktop | 1024-1440px | 3 | Half-sheet (right 60%) | Primary target |
| Wide | > 1440px | 4 | Half-sheet (right 50%) | Max content width container |

### Mobile Adaptations

- Breadcrumb collapses to show only current + parent (with "..." for ancestors)
- Search input collapses to icon, expands on tap
- Filter panel becomes a bottom sheet
- Signal detail is full-screen (not overlay)
- Entity detail page stacks sections vertically (connected entities above signal masonry)
- Topic pills scroll horizontally with momentum

---

## V2 Roadmap

Features explicitly deferred from MVP, with design notes for future implementation:

### User-Created Collections

- Separate from system-generated communities
- Appears as a "Collections" tab or section alongside communities in the Project View
- Users can create collections, add signals from any community, arrange order
- Collections can be shared (when multi-user arrives)
- Design follows Pinterest board model: user-created, manually curated, distinct from algorithmic organization

### Canvas / Board Mode

- Freeform spatial workspace using React Flow
- Users drag signals/communities from the masonry view onto a canvas
- Add stickies, text annotations, images (FigJam-inspired floating toolbar)
- Manual arrangement for storytelling, presentations, and sense-making
- Canvas never tries to hold all signals — it's a curated workspace
- "Today / Library / Canvas" toggle from Era 2 designs

### Multi-User Collaboration

- Organizations with members
- Project sharing with roles (Admin, Editor, Viewer — from Era 1 designs)
- Member avatars on project cards
- Real-time collaboration on canvas boards
- Comment threads on signals

### Agent-Driven Search

- Complex search domain construction (keywords, sources, constraints)
- AI agents explore search domains and bring back relevant URLs
- Ingested URLs processed through the pipeline automatically
- Search history and refinement

### Curation Feedback Loop

- "More like this" / "Less like this" on signal cards (from Era 2 designs)
- Feedback trains future clustering and relevance
- "Keep" action to mark signals as high-value
- "Is this helpful?" on AI summaries (from Era 2 designs)

### Community Reports

- LLM-generated summaries for each community
- Activates the AI Summary section at the top of Project View / Community View
- Report includes: key themes, notable entities, emerging trends, cross-community connections

### Enhanced Entity Features

- Entity embedding visualization (2D projection of the vector space)
- Entity timeline (signals mentioning entity over time)
- Entity comparison (side-by-side entity detail pages)
- Relationship graph mini-visualization (small React Flow graph on Entity Detail Page)

### Batch Import

- Bulk URL import from CSV, browser bookmarks, Slack export
- Processing queue visualization
- Progress tracking for large batches (14K+ URL backlog)

---

## Design References

All historical design files are stored in `/docs/designs/`. This section maps each file to its era and what it demonstrates.

### Era 1: iPad "Humanistic" App

| File | Shows |
|------|-------|
| `admin - sources.png` | iPad source list view with sidebar (Admin role) |
| `admin - sources preview website.png` | Split-pane article preview |
| `admin - sources preview website highlight.png` | Article preview (smaller) |
| `admin - sources swipe actions.png` | Swipe-to-delete on source rows |
| `admin - profile.png` | User profile modal |
| `admin - project dropdown.png` | Project switcher with more menu |
| `admin - project members.png` | Project member management with roles |
| `admin - project switcher.png` | Project list in switcher modal |
| `admin - settings members.png` | Organization member management |
| `editor - sources.png` | Source list (Editor role, simplified sidebar) |
| `editor - new source.png` | New Source modal (empty) |
| `editor - new source filled out.png` | New Source modal (URL auto-populated) |
| `editor - sources preview fullscreen image.png` | Fullscreen image preview |
| `editor - sources preview pdf.png` | PDF preview in split-pane |
| `editor - sources preview text doc.png` | Text document preview |
| `viewer - sources.png` | Source list (Viewer role, dark mode) |
| `viewer - sources-1.png` | Source list (Viewer role, dark mode variant) |
| `viewer - findings.png` | Findings masonry grid |
| `viewer - insights.png` | Insights 3-column grid |
| `side bar - large.png` | Full sidebar (Admin) |
| `side bar - large-1.png` | Simplified sidebar (Viewer, hierarchy shown) |
| `side bar - large-2.png` | Sidebar with integrations and counts |
| `forage - projects.png` | Project grid (Space Exploration, Future of Food, etc.) |
| `forage - new project - title.png` | New Project wizard: title step |
| `forage - new project - add keywords.png` | New Project wizard: description + keywords step |
| `forage - new project - add keywords-1.png` | New Project wizard: description step (empty keywords) |
| `forage - new project - keywords added.png` | New Project wizard: keywords populated |

### Era 2: Desktop "Search the Curated Web"

| File | Shows |
|------|-------|
| `MacBook Pro 14_ - 6.png` | Landing page: Renaissance painting, search bar, Popular Forages |
| `MacBook Pro 14_ - 7.png` | Project view: minimal, query as title, AI summary, cluster grid |
| `MacBook Pro 14_ - 8.png` | Cluster drill-down: "Inspiration" with sub-clusters, hero image, no sidebar |
| `MacBook Pro 14_ - 9.png` | Cluster drill-down with sidebar tree: full taxonomy visible |
| `MacBook Pro 14_ - 10.png` | Project view: "How do I renovate my backyard?" with cluster masonry |
| `MacBook Pro 14_ - 11.png` | "Today" feed: cross-project cluster cards, chronological |
| `MacBook Pro 14_ - 2.png` | Project view: light mode variant |
| `MacBook Pro 14_ - 3.png` | Project view: dark mode variant |

### Era 3: iPad "Signals" Grid

| File | Shows |
|------|-------|
| `iPad Pro 12.9_ - 3.png` | Signal grid with topic filter tabs, 2-column masonry |
| `iPad Pro 12.9_ - 4.png` | Signal detail: full reading view with sentiment chips |

### Era 4: Canvas/Board Concept

| File | Shows |
|------|-------|
| `forage - canvas.png` | iPad canvas: signal cards on freeform board, floating toolbar |
| `newest canvas.png` | Desktop board: clustered card groups, breadcrumb |
| `Node Exploration.png` | Entity detail page: Tim Cook/Operations, AI summary, signal masonry |

### Inspiration References

| File | Shows |
|------|-------|
| `IMG_0024.jpg` | Muse app: freeform canvas with notes, stickies, images, folders |
| `IMG_0025.jpg` | Muse app: panned view showing folder card and image content |
| `IMG_0026.jpg` | Muse app: document detail view with Back navigation |

### Architecture

| File | Shows |
|------|-------|
| `app map.png` | Full 38-page application sitemap |
| `Frame 17.png` | Sidebar tree taxonomy exploration / breadcrumb drill-down |
