# Frontend Implementation Log

Detailed build plan and history for the Forage frontend. For design context, see:
- **[UI Specification](ui-spec.md)** — surfaces, navigation, components, implementation decisions
- **[UI Specification V1 (superseded)](ui-spec-v1-superseded.md)** — design history and rationale archive

---

## Build Plan

The frontend is built in phases, each delivering a usable increment. Every phase follows TDD — tests first, minimal implementation, refactor. Each phase ends with all 4 surfaces in a working state (earlier phases may show empty/placeholder states for surfaces not yet built).

### Phase 0: Foundation

Set up the libraries, schemas, API client, and MSW mocks that every surface depends on.

#### 0.1 Dependencies

Install:
- `@tanstack/react-query` — data fetching, caching, infinite scroll
- `react-masonry-css` — masonry grid layout
- `zod` — schema validation and type derivation
- `msw` — mock API handlers for development and tests

#### 0.2 Zod Schemas

Define frontend schemas in `src/schemas/` matching the backend Pydantic response models. Derive TypeScript types via `z.infer`. Schemas to define:

- `SignalCardSchema` — title, subtitle, source_domain, source_url, date, hero_image, description, implications, author, topics, sentiment, signal_strength, novelty_score, maturity, signal_horizon_type, content_type, related_signals
- `SignalDetailResponseSchema` — signal_id, processing_status, card (SignalCard), entity_ids
- `SearchResultItemSchema` — signal_id, title, description, topics, processing_status
- `SearchResponseSchema` — results, total, limit, offset
- `CreateSignalResponseSchema` — signal_id, processing_status
- `StatusSummaryResponseSchema` — counts, total
- `ErrorResponseSchema` — error.code, error.message, error.existing_signal_id

New schemas (for endpoints that don't exist yet on the backend — shapes defined here, mocked via MSW):

- `ProjectSchema` — id, name, description, signal_count, community_count, created_at, updated_at
- `CommunitySchema` — id, name, level, signal_count, sub_community_count, parent_community_id, member_signal_ids, thumbnail_urls
- `EntitySchema` — id, name, type, description, mention_count
- `RelationshipSchema` — source_entity (id, name, type), target_entity (id, name, type), relationship_type, strength
- `EntityDetailResponseSchema` — entity, connected_entities (grouped by relationship_type), signal_count

#### 0.3 API Client

Create a typed API client in `src/lib/api-client.ts`:
- Base URL from `NEXT_PUBLIC_API_URL` environment variable
- Typed fetch wrapper that parses responses through Zod schemas
- Functions per endpoint (e.g., `fetchProjects()`, `fetchCommunities(projectId)`, `fetchSignal(signalId)`)
- Error handling: parse `ErrorResponseSchema`, throw typed errors

#### 0.4 TanStack Query Setup

Configure the QueryClient in a provider component:
- Default stale time, retry policy, error handling
- Custom hooks in `src/hooks/` wrapping `useQuery` / `useInfiniteQuery` per endpoint
- Hooks: `useProjects()`, `useCommunities(projectId)`, `useSignals(communityId)`, `useSignal(signalId)`, `useEntity(entityId)`, `useEntitySignals(entityId)`, `useSearch(query, scope)`

#### 0.5 MSW Mocks

Set up MSW in `src/mocks/`:
- `handlers.ts` — mock handlers for all endpoints (existing + new)
- `browser.ts` — MSW browser worker for development
- `server.ts` — MSW server for Vitest tests
- `fixtures/` — realistic mock data factories using Zod schemas
- Wire into Vitest setup (`src/test-setup.ts`) and Next.js dev server

Mock data should include:
- 2-3 projects with realistic names
- 10-20 communities per project with hierarchy (parent/child)
- 50-100 signals with full SignalCard data (some with images, some without)
- 20-30 entities across multiple types
- Relationships between entities

---

### Phase 1: Project Feed

The app's entry point. Community cards in a masonry grid with project switching.

#### 1.1 App Shell and Routing

- Next.js App Router layout with TanStack Query provider
- Route structure: `/projects/[projectId]`, `/projects/[projectId]/communities/[communityId]`, `/projects/[projectId]/signals/[signalId]`, `/projects/[projectId]/entities/[entityId]`
- Root `/` redirects to most recent project
- Global error boundary

#### 1.2 TopBar Component

- Project switcher dropdown (left): project name, signal count, "New Project" action
- Search input (center): full-text search with 300ms debounce
- Sort dropdown (right): sort communities by signal count, name, recency
- URL input "+" button (right): opens URL import drawer (Phase 4)
- Breadcrumb variant for non-project-feed surfaces

#### 1.3 MasonryGrid Component

- Wrapper around `react-masonry-css`
- Responsive breakpoints: 1 col mobile, 2 tablet, 3 desktop, 4 wide
- Accepts children (cards) and renders in masonry layout
- Infinite scroll trigger (intersection observer at bottom)
- Skeleton loading variant (renders placeholder cards)

#### 1.4 CommunityCard Component

- Thumbnail grid: 2x2 mosaic of hero images from top 4 signals
- Community name (bold)
- Signal count (e.g., "121 signals")
- Sub-community count (if > 0, e.g., "8 sub-topics")
- Depth indicator (subtle stacked shadow when sub-communities exist)
- Click handler → navigates to community (recursive) or signal masonry (leaf)
- Skeleton variant

#### 1.5 Project Feed Page

- Wires TopBar + MasonryGrid + CommunityCard together
- Fetches communities via `useCommunities(projectId)`
- Handles recursive navigation: click community with children → same layout, breadcrumb extends
- Empty state: "No communities detected yet..."

#### 1.6 New Project Flow

- Inline form in project switcher dropdown: title + description + create button
- Calls `POST /projects` (mocked)
- Navigates to new project on success

---

### Phase 2: Signal Masonry

Browsing individual signals within a leaf community.

#### 2.1 SignalCard Component

- Hero image (full width, variable height from aspect ratio, omitted if none)
- Source favicon + domain (small, top of card)
- Title (bold, 2-line truncation)
- Date (relative or absolute)
- Click handler → opens Signal Panel
- Skeleton variant
- Hover: shadow deepens

#### 2.2 Signal Masonry Page

- Reuses TopBar (with breadcrumb variant) + MasonryGrid
- Fetches signals via `useSignals(communityId)` with infinite scroll
- Sort: recency, signal strength, novelty, publication date
- Search: scoped to current community
- Empty state: "No signals yet..."

---

### Phase 3: Signal Panel + Entity Page

The detail surfaces. Signal Panel is the right overlay; Entity Page is the graph traversal screen.

#### 3.1 Signal Panel Component

- Right panel overlay: ~480px wide, full viewport height, slides from right
- Dimmed backdrop over masonry (click outside closes)
- Independent scroll within panel
- Keyboard: Escape closes, arrow up/down navigates signals
- Sections: hero image, title + source line, description, implications, entity chips, relationships
- Deep-linkable via URL (`/projects/:id/signals/:signalId`)

#### 3.2 EntityChip Component

- Entity name + type abbreviation (e.g., "OpenAI ORG")
- Color-coded by entity type (11 type colors from spec)
- Clickable → navigates to Entity Page
- Used in Signal Panel and Entity Page

#### 3.3 RelationshipList Component

- Rows: `Entity A → TYPE → Entity B` with strength score
- Entity names are clickable EntityChips
- Used in Signal Panel

#### 3.4 Entity Page

- Full page with TopBar (breadcrumb: `Project > Entity`)
- Entity header: name, type badge, description, mention count
- Connected entities: grouped by relationship type, each entity a clickable EntityChip
- Signal masonry below (reuses MasonryGrid + SignalCard)
- Fetches via `useEntity(entityId)` + `useEntitySignals(entityId)`
- Graph traversal: clicking a connected entity chip navigates to that entity page, breadcrumb chains

---

### Phase 4: URL Import + Polish

The last surface, plus loading states, transitions, and refinement.

#### 4.1 URL Import Drawer

- Slides from right (~360px, same panel slot concept)
- URL text input with validation
- Submit button → calls `POST /signals`
- Processing queue: list of recent submissions with status indicators (queued, processing, complete, failed)
- Status polling via `useQuery` with refetchInterval
- Accessible from "+" button on any surface

#### 4.2 Skeleton Loading

- Skeleton variants for: CommunityCard, SignalCard, Signal Panel sections, Entity header, Connected entities
- Rendered while TanStack Query is in loading state

#### 4.3 Error Handling

- Toast notifications for non-blocking errors (network timeout, search failure)
- Modal dialog for blocking errors (project creation failure, signal submission with duplicate URL)
- Error boundary at surface level catches React render errors

#### 4.4 Scroll Restoration

- When closing Signal Panel, masonry scroll position restored
- When navigating back from Entity Page, previous surface scroll position restored
- TanStack Query cache prevents re-fetch on back navigation

#### 4.5 Responsive Behavior

- Mobile (< 640px): single column masonry, Signal Panel becomes full screen, breadcrumb collapses
- Tablet (640-1024px): 2 column masonry, Signal Panel full screen
- Desktop (1024-1440px): 3 column masonry, right panel ~480px
- Wide (> 1440px): 4 column masonry, max content width container

---

## Build Log

Implementation history recorded as work is completed.

### Phase 0: Foundation (completed)

**Dependencies installed**: `@tanstack/react-query` v5.90, `react-masonry-css` v1.0, `zod` v4.3, `msw` v2.12

**Zod schemas** (`src/schemas/`):
- `signals.ts` — ProcessingStatus (15-value enum), Sentiment, RelatedSignalSummary, SignalCard (22 fields matching backend Pydantic model), SignalDetailResponse, SearchResultItem, SearchResponse, CreateSignalResponse, StatusSummaryResponse, ErrorResponse
- `entities.ts` — EntityType (11-value enum matching backend ENTITY_TYPES), Entity, EntityRelationship, ConnectedEntityGroup, EntityDetailResponse
- `projects.ts` — Project, Community (new schemas for endpoints that don't exist on backend yet)
- `index.ts` — barrel export for all schemas and types
- 31 schema tests covering parsing, defaults, range validation, and error cases

**API client** (`src/lib/api-client.ts`):
- Typed fetch wrapper that parses responses through Zod schemas
- `ApiError` class with code, status, message, existingSignalId
- Functions: `fetchSignal`, `fetchSearch`, `fetchSignalsByEntity`, `createSignal`, `fetchStatusSummary`
- Network error handling wraps fetch failures into ApiError
- 8 tests covering success, 404, 409, and network failure cases

**TanStack Query** (`src/hooks/use-signals.ts`, `src/components/providers.tsx`):
- QueryClient provider wired into root layout with 60s stale time, 1 retry, no refetch on window focus
- Custom hooks: `useSignal(id)`, `useSearch(query)`, `useSignalsByEntity(entityId)` — all with conditional fetching via `enabled`
- `createQueryWrapper()` test utility for rendering hooks in tests
- 4 hook tests covering data fetching and disabled states

**MSW mocks** (`src/mocks/`):
- `fixtures/signals.ts` — `getMockSignalCard()`, `getMockSignalDetailResponse()`, `getMockSearchResultItem()`, `MOCK_SIGNALS` (5 diverse signals)
- `fixtures/entities.ts` — `getMockEntity()`, `getMockConnectedEntityGroup()`, `getMockEntityDetailResponse()`, `MOCK_ENTITIES` (7 entities across 4 types)
- `fixtures/projects.ts` — `getMockProject()`, `getMockCommunity()`, `MOCK_PROJECTS` (2), `MOCK_COMMUNITIES` (6), `MOCK_SUB_COMMUNITIES` (3)
- `handlers.ts` — MSW handlers for all 12 endpoints (existing + new). Handlers filter/paginate mock data realistically.
- `server.ts` — MSW node server for Vitest
- 7 integration tests verifying handlers work end-to-end with the API client

**Test totals**: 51 tests across 7 files, all passing. Zero TypeScript errors.

### Phase 1: Project Feed (completed)

**API client extensions** (`src/lib/api-client.ts`):
- Added `fetchProjects()`, `fetchProject(id)`, `fetchCommunities(projectId)`, `fetchCommunity(id)`, `fetchCommunitySignals(options)`
- Added `CommunityDetailResponseSchema` (extends CommunitySchema with `sub_communities` array)
- 6 integration tests covering all new endpoints

**TanStack Query hooks** (`src/hooks/use-projects.ts`):
- `useProjects()`, `useCommunities(projectId)`, `useCommunity(communityId)` — all with conditional fetching
- 4 hook tests

**Components**:
- `MasonryGrid` (`src/components/masonry-grid.tsx`) — wraps react-masonry-css with responsive breakpoints (1-8 columns scaling to screen width). 3 tests.
- `TopBar` (`src/components/top-bar.tsx`) — two variants: project-feed (project name + search + add URL) and breadcrumb (linked path segments + search + add URL). 7 tests.
- `CommunityCard` (`src/components/community-card.tsx`) — thumbnail grid (2x2 via next/image), name, signal count, sub-topic count, depth indicator shadow. 9 tests.
- `ProjectFeed` (`src/components/project-feed.tsx`) — wires TopBar + MasonryGrid + CommunityCards with community data fetching, client-side search filtering, empty state. 6 tests.

**Route pages**:
- `src/app/page.tsx` — root redirects to first project via `useProjects()` + `router.replace()`
- `src/app/projects/[projectId]/page.tsx` — renders ProjectFeed, navigates to community on click

**Infrastructure fixes**:
- Added global RTL cleanup to `src/test-setup.ts` (auto-cleanup was not firing without it)
- Installed shadcn components: dropdown-menu, input, select

**Test totals**: 86 tests across 13 files, all passing. Zero TypeScript errors.

### Phase 2: Signal Masonry (completed)

**Schema extensions** (`src/schemas/signals.ts`):
- Extended `SearchResultItemSchema` with 4 new nullable fields for card display: `source_domain`, `source_url`, `date`, `hero_image`

**TanStack Query hooks** (`src/hooks/use-projects.ts`):
- Added `useCommunitySignals(communityId)` — fetches paginated signals for a community

**MSW handler improvements** (`src/mocks/handlers.ts`):
- Extracted `toSearchResultItem` helper to centralize signal-to-search-result mapping with new display fields
- Updated community signals handler to return empty results for unknown community IDs

**Components**:
- `SignalCard` (`src/components/signal-card.tsx`) — hero image (plain `<img>`, omitted if none), title (bold, 2-line truncation), source domain, date formatting (e.g., "Mar 1, 2024"), click handler. 7 tests.
- `SignalMasonry` (`src/components/signal-masonry.tsx`) — wires TopBar (breadcrumb variant) + MasonryGrid + SignalCards with community signal fetching, empty state. 6 tests.

**TopBar improvements**:
- Made `href` optional on breadcrumbs — items without `href` render as non-link text (for current-page breadcrumbs)

**Route pages**:
- `src/app/projects/[projectId]/communities/[communityId]/page.tsx` — fetches project name and community name, renders SignalMasonry. 2 tests.

**Test totals**: 101 tests across 16 files, all passing. Zero TypeScript errors.

### Phase 3: Signal Panel + Entity Page (completed)

**API client extensions** (`src/lib/api-client.ts`):
- Added `fetchEntity(entityId)` — fetches `EntityDetailResponse` with entity metadata, connected entities, signal count

**TanStack Query hooks** (`src/hooks/use-signals.ts`):
- Added `useEntity(entityId)` — fetches entity detail with conditional fetching

**Components**:
- `EntityChip` (`src/components/entity-chip.tsx`) — color-coded pill badge with entity name and type abbreviation (11 type→color mappings, 11 abbreviations). Clickable. 8 tests.
- `SignalPanel` (`src/components/signal-panel.tsx`) — right-side overlay (480px) with backdrop. Shows signal detail: hero image, title, source line (domain + date + author), description, implications, entity chips. Fetches signal detail and entity data for each entity_id. Escape key and backdrop click close. 10 tests.
- `EntityPage` (`src/components/entity-page.tsx`) — full page with entity header (name, type badge, mention count, description), connected entities grouped by relationship type (each entity as clickable EntityChip), signal masonry below via `useSignalsByEntity`. 7 tests.

**Route pages**:
- `src/app/projects/[projectId]/entities/[entityId]/page.tsx` — renders EntityPage with project name lookup, entity click navigates to new entity page. 2 tests.
- Updated `src/app/projects/[projectId]/communities/[communityId]/page.tsx` — added SignalPanel overlay with signal selection state, entity click navigates to entity page.

**TopBar fix**: breadcrumb key uses `href ?? index` to avoid duplicate key warnings during loading.

**Test totals**: 130 tests across 21 files, all passing. Zero TypeScript errors.

### Phase 4: URL Import + Polish (in progress)

#### 4.1 URL Import Drawer (completed)

**Components**:
- `UrlImportDrawer` (`src/components/url-import-drawer.tsx`) — right-side drawer (360px) with URL text input, client-side validation (must start with http), `useMutation` calling `createSignal` API, success message, input cleared after submission. Close button. 7 tests.

**TopBar wiring**:
- Added `onAddUrl` optional callback to `TopBar` props (both variants), wired to "+" button click. 1 new test.
- Threaded `onAddUrl` prop through `ProjectFeed`, `SignalMasonry`, `EntityPage` components.
- All 3 route pages (`projects/[projectId]`, `communities/[communityId]`, `entities/[entityId]`) now manage drawer open/close state and render `UrlImportDrawer`.

**Test totals**: 138 tests across 22 files, all passing. Zero TypeScript errors.

#### 4.2 Skeleton Loading (completed)

**Dependencies**: installed shadcn `skeleton` component (`src/components/ui/skeleton.tsx`)

**Components**:
- `skeletons.tsx` — four skeleton variants: `CommunityCardSkeleton`, `SignalCardSkeleton`, `SignalPanelSkeleton`, `EntityPageSkeleton`. All use shadcn `Skeleton` (animated pulse). 8 tests.

**Integration**:
- `ProjectFeed` — renders 6 `CommunityCardSkeleton` cards in masonry grid while `isLoading`. 1 new test.
- `SignalMasonry` — renders 8 `SignalCardSkeleton` cards in masonry grid while `isLoading`. 1 new test.
- `SignalPanel` — renders `SignalPanelSkeleton` when signal data hasn't loaded yet. 1 new test.
- `EntityPage` — renders `EntityPageSkeleton` when entity data hasn't loaded yet. 1 new test.

**Test totals**: 150 tests across 23 files, all passing. Zero TypeScript errors.

#### 4.3 Error Handling (completed)

**Dependencies**: installed shadcn `sonner` (toast notifications) and `alert-dialog` components

**Components**:
- `ErrorBoundary` (`src/components/error-boundary.tsx`) — React class component using `getDerivedStateFromError`. Catches render crashes, shows "Something went wrong" fallback with "Try again" button that resets error state. 3 tests.
- `ErrorDialog` (`src/components/error-dialog.tsx`) — blocking modal dialog with title, message, dismiss button. Conditionally rendered via `isOpen` prop. 4 tests.

**Integration**:
- `providers.tsx` — added Sonner `<Toaster />` for non-blocking toast notifications
- `url-import-drawer.tsx` — mutation `onError` handler now catches API errors. `ApiError` messages shown inline (e.g., "This URL has already been submitted" for 409), generic fallback "Something went wrong" for unknown errors. 2 new tests.

**Test totals**: 159 tests across 25 files, all passing. Zero TypeScript errors.

### Phase 5: Spec Gap Closure (in progress)

#### 5.1 Card Redesign (completed)

**SignalCard** (`src/components/signal-card.tsx`):
- Golden ratio aspect (`aspect-[5/8]`) for consistent card proportions
- Added description paragraph with `line-clamp-3`, conditionally rendered when `description` is non-null
- Larger title (`font-bold`)
- Rearranged footer: favicon + source name on left (TLD stripped, e.g. "techcrunch.com" → "techcrunch"), date on right (`ml-auto`), signal type icon at far right
- Active press state (`active:scale-[0.98]`)
- 12 tests total.

**CommunityCard** (`src/components/community-card.tsx`):
- Golden ratio aspect (`aspect-[5/8]`) matching SignalCard proportions
- Title at top (`text-lg font-bold`), description below (`line-clamp-5`)
- Hero image as full-width header when present
- Thumbnail grid driven by `sub_community_count`: one slot per sub-community (up to 8). Slots show sub-community hero images where available, grey `bg-muted` placeholders where missing. When >8 sub-communities, 8th slot shows "+N" overflow count.
- Leaf communities (no sub-communities) show no thumbnail section
- Stacked depth indicators (two `data-depth-indicator` divs) for communities with sub-communities
- Sub-topics on left / signal count on right in footer
- Active press state (`active:scale-[0.98]`), collection type icon (Layers)
- 15 tests total.

**MasonryGrid** (`src/components/masonry-grid.tsx`):
- Responsive column counts scaling to fill screen: 8 at default (>2560px), 7 at 2560px, 6 at 1920px, 5 at 1536px, 4 at 1280px, 3 at 1024px, 2 at 768px, 1 at 640px

**Cross-level search** (prior sub-phase):
- `TopBar` search input wired to `onSearchChange` callback in `project-feed` variant
- `ProjectFeed` filters communities by name match

#### 5.2 Card Delete Functionality (completed)

**Backend — DELETE endpoints**:
- `signal_repo.py` — added `delete_by_id(signal_id)` using `DETACH DELETE` (removes node and all relationships)
- `community_repo.py` — added `delete_by_id(community_id)` using `DETACH DELETE`
- `signals.py` — added `DELETE /signals/{signal_id}` route returning 204 on success, 404 if not found
- `communities.py` — added `DELETE /communities/{community_id}` route returning 204 on success, 404 if not found

**API client** (`src/lib/api-client.ts`):
- Added `deleteApi` helper function for DELETE requests (handles 204 empty body)
- Added `deleteSignal(signalId)` and `deleteCommunity(communityId)` exports

**Mutation hooks**:
- `use-signals.ts` — added `useDeleteSignal()` mutation with cache invalidation (search, signals-by-entity, project-signals, community-signals)
- `use-projects.ts` — added `useDeleteCommunity()` mutation with cache invalidation (communities, community)

**Components**:
- `ConfirmDeleteDialog` (`src/components/confirm-delete-dialog.tsx`) — reusable confirmation dialog using AlertDialog. Props: `open`, `onConfirm`, `onCancel`, `title`, `description`. Action button uses `variant="destructive"`. 4 tests.
- `SignalCard` — increased more menu icon from `h-3.5 w-3.5` to `h-4 w-4`, made persistently visible (removed hover-only opacity). Added `onDelete` prop. 18 tests total.
- `CommunityCard` — added `DropdownMenu` with delete option at bottom-right (same pattern as SignalCard). Added `onDelete` prop. 19 tests total.

**Page wiring**:
- `ProjectFeed` — added `deleteTarget` state tracking type (signal/community), id, and name. Wired `onDelete` to all cards. Renders `ConfirmDeleteDialog` with dynamic title ("Delete collection?" vs "Delete signal?").
- `SignalMasonry` — same pattern with `deleteTarget` state, `onDelete` prop, `ConfirmDeleteDialog`.

**MSW handlers** (`src/mocks/handlers.ts`):
- Added DELETE handlers for both signals and communities that mutate mock arrays (splice) so test-time deletions persist across refetches.

**Test totals**: 251 tests across 30 files, all passing. Zero TypeScript errors.

#### 5.3 Community Object Model Expansion & Enrichment (completed)

Multi-phase backend and frontend expansion of the Community object model with analytical fields, LLM-powered enrichment, and responsive UI improvements.

**Backend — Community model expansion** (`signal-processor/src/models/community.py`):
- Renamed `Community.report` → `Community.description` across model, repository, and tests
- Added Tier 1 fields: `description_generated_at` (datetime, nullable), `hero_image` (str, nullable), `hero_image_prompt` (str, nullable)
- Added Tier 2 analytical fields: `entity_count` (int), `dominant_topics` (list[str]), `dominant_entity_types` (list[str]), `dominant_relationship_types` (list[str]), `source_domains` (list[str]), `source_diversity` (float)

**Backend — Repository** (`signal-processor/src/repositories/neo4j/community_repo.py`):
- `upsert` persists all Tier 1 and Tier 2 fields to Neo4j
- `get_by_id`, `get_by_project_id`, `get_sub_communities` read Tier 2 fields with sensible defaults
- Protocol updated with `get_member_signals` method signature

**Backend — Community enrichment service** (`signal-processor/src/pipeline/community/enrichment_service.py`):
- New service generates LLM-powered thematic titles and descriptions from community signal content
- Runs post-detection in the batch community detection worker
- Prompt-driven via `signal-processor/prompts/community_descriptions/`

**Backend — Batch community detection** (`signal-processor/src/batch/community_detection.py`):
- Orchestrates detection → enrichment pipeline
- Configurable via settings (`community_enrichment_enabled`)

**Backend — API routes** (`signal-processor/src/api/routes/communities.py`, `projects.py`):
- All community response dicts include Tier 2 fields
- Thumbnail URL generation uses `_resolve_hero_image()` for proper URL normalization
- Hero image serving through API static file mount + Next.js proxy

**Frontend — Schema** (`src/schemas/projects.ts`):
- Added `description` (string, nullable), `hero_image` (string, nullable), and Tier 2 fields to `CommunitySchema`

**Frontend — CommunityCard** (`src/components/community-card.tsx`):
- Hero image as full-width header when present
- Description wired into card body with `line-clamp-5`
- Thumbnail grid uses plain `<img>` tags (replaced `next/image` to avoid URL validation issues with user-provided external URLs)
- `break-words` on title for long scientific terms (e.g., "Magnetohydrodynamics")
- Large-screen text scaling at `min-[2560px]`: title `text-2xl` → `text-3xl`, description/metadata `text-sm` → `text-base`, icons `h-3.5` → `h-4`

**Frontend — SignalCard** (`src/components/signal-card.tsx`):
- Large-screen text scaling at `min-[2560px]`: title → `text-lg`, description `text-sm` → `text-base`, metadata `text-xs` → `text-sm`, icons `h-3.5` → `h-4`

**Frontend — MasonryGrid** (`src/components/masonry-grid.tsx`):
- Extended breakpoints for natural screen-filling: 1 (640px) → 2 (768px) → 3 (1024px) → 4 (1280px) → 5 (1536px) → 6 (1920px) → 7 (2560px) → 8 (default)
- Removed `max-w-screen-2xl` cap — grid fills available viewport width
- Margin/padding gutter pattern: container uses `-ml-4` (negative margin) and columns use `pl-4` (padding) instead of CSS `gap`. This fixes two issues:
  - **Column width equality**: `react-masonry-css` sets inline `width: XX%` on columns, which conflicts with CSS `gap` (percentages don't account for gap space, causing uneven column widths). The padding approach includes the gutter in the percentage width.
  - **Cross-view card consistency**: `react-masonry-css` creates only as many column divs as there are items. With `flex-1`, fewer items meant wider columns (e.g., 3 items in a 7-column grid → each card takes 1/3 width instead of 1/7). Without `flex-1`, columns use their natural percentage widths, ensuring cards are the same size whether on the main feed or inside a community with few signals.

**Frontend — next.config.ts**:
- Added wildcard `images.remotePatterns` for external image domains

**Backend test totals**: 1184 unit tests passing.
**Frontend test totals**: 267 tests across 30 files, all passing. Zero TypeScript errors.

#### 5.4 Infinite Scroll Pagination (completed)

**TanStack Query hooks** (`src/hooks/use-projects.ts`):
- `useProjectSignals` and `useCommunitySignals` migrated from `useQuery` to `useInfiniteQuery` — paginated fetching with `getNextPageParam` based on `offset + limit < total`
- `initialPageParam: 0`, offset passed as `pageParam`

**Components**:
- `ProjectFeed` — signals rendered from `pages.flatMap(p => p.results)`, "Load more" button at bottom when `hasNextPage`, disabled while `isFetchingNextPage`. 3 new tests.
- `SignalMasonry` — same infinite scroll pattern with "Load more" button. 2 new tests.

#### 5.5 On-Demand Community Detection (completed)

**Schema** (`src/schemas/projects.ts`):
- Added `DetectCommunitiesResponseSchema` (`communities_created: number`, `status: string`)

**API client** (`src/lib/api-client.ts`):
- Added `detectCommunities(projectId)` — `POST /projects/{project_id}/detect-communities`

**Mutation hooks** (`src/hooks/use-projects.ts`):
- Added `useDetectCommunities(projectId)` — mutation with cache invalidation (communities, project-signals)

**Components**:
- `TopBar` — added "Detect communities" button (Network icon) with loading spinner (Loader2). Props: `onDetectCommunities`, `isDetecting`. 2 new tests.
- `ProjectFeed` — wires detect communities mutation to TopBar button

#### 5.6 Signal Page (completed)

Replaced the right-panel `SignalPanel` overlay with a full-page `SignalPage` component. The signal detail view is now a dedicated route page with two-column layout, matching the overall app pattern of full-page detail views.

**Components**:
- `SignalPage` (`src/components/signal-page.tsx`) — full-page signal detail with TopBar breadcrumb navigation (`Project > Community > Signal Title`), back button, two-column responsive layout (left: hero image, topics, description, implications; right: entity chips, relationship groups). Relationships grouped by source entity with typed relationship badges and target entity chips. 12 tests.
- Removed `SignalPanel` component (right overlay pattern replaced with full-page routing)

**Route pages**:
- `src/app/projects/[projectId]/signals/[signalId]/page.tsx` — renders `SignalPage`, passes community context for breadcrumb, wires entity navigation and back button.
- `src/app/projects/[projectId]/communities/[communityId]/page.tsx` — updated signal click to navigate to signal route instead of opening overlay panel.

**API client** (`src/lib/api-client.ts`):
- Added `fetchRelatedSignals(signalId)` — fetches related signals for the signal detail page

**TanStack Query hooks** (`src/hooks/use-signals.ts`):
- Added `useRelatedSignals(signalId)` — fetches related signals with conditional fetching

**Components**:
- `SignalPage` renders related signals in a `MasonryGrid` below the two-column detail section

**Skeleton**:
- Added `SignalPageSkeleton` to `skeletons.tsx` — two-column skeleton matching the real layout

**TopBar improvements**:
- Breadcrumb truncation for long signal titles — middle text truncated with ellipsis via `max-w-[200px] truncate`

#### 5.7 Community Detail Page (completed)

New full-page community detail view. Previously, community routes only showed a bare `SignalMasonry` with no community metadata. Now shows a rich detail page with all community fields.

**Schema**:
- `CommunityDetailResponseSchema` already defined (extends `CommunitySchema` with `sub_communities` array)
- Added `getMockCommunityDetailResponse` factory in `src/mocks/fixtures/projects.ts`

**Components**:
- `CommunityPage` (`src/components/community-page.tsx`) — full-page community detail with TopBar breadcrumb (`Project > Community`), back button, two-column responsive layout:
  - **Left column** (`flex-[3]`): hero image, description, findings (color-coded callout borders cycling through `var(--chart-1)` through `var(--chart-5)`), dominant topics
  - **Right column** (`flex-[2]`): community health scores (cohesion, modularity, stability progress bars), activity trend (with trend icons), relevance rank, entity types, relationship types, source domains
  - **Sub-communities**: `MasonryGrid` of `CommunityCard` components with click-through navigation
  - **Signals**: inline `MasonryGrid` of `SignalCard` components with "Load more" pagination via `useCommunitySignals`
  - 20 tests.

**Skeleton**:
- Added `CommunityPageSkeleton` to `skeletons.tsx` — two-column skeleton matching the real layout

**Route pages**:
- `src/app/projects/[projectId]/communities/[communityId]/page.tsx` — replaced `SignalMasonry` with `CommunityPage`, added sub-community click navigation and back button

#### 5.8 Detail Page Responsive Text Scaling (completed)

Extended the `min-[2560px]` large-screen text scaling pattern (already used on `SignalCard` and `CommunityCard`) to the two detail page components.

**Pattern applied** (matching card components):
- Page titles (`text-2xl` → `min-[2560px]:text-3xl`)
- Section headings (`text-lg` → `min-[2560px]:text-xl`)
- Body text, descriptions, findings (`text-sm` → `min-[2560px]:text-base`)
- Section headers, badges, metadata labels (`text-xs` → `min-[2560px]:text-sm`)

**Files updated**:
- `SignalPage` (`src/components/signal-page.tsx`) — 10 responsive text size additions
- `CommunityPage` (`src/components/community-page.tsx`) — 14 responsive text size additions

**Test totals**: 281 tests across 31 files, all passing. Zero TypeScript errors.
