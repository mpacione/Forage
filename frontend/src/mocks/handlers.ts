import { http, HttpResponse } from "msw";
import {
  MOCK_SIGNALS,
  MOCK_PROJECTS,
  MOCK_COMMUNITIES,
  MOCK_SUB_COMMUNITIES,
  getMockSearchResultItem,
  getMockEntityDetailResponse,
  getMockEntity,
} from "./fixtures";

import type { SignalDetailResponse, Entity } from "@/schemas";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const toSearchResultItem = (s: SignalDetailResponse) =>
  getMockSearchResultItem({
    signal_id: s.signal_id,
    title: s.card?.title ?? "",
    description: s.card?.description,
    topics: s.card?.topics ?? [],
    processing_status: s.processing_status,
    source_domain: s.card?.source_domain ?? null,
    source_url: s.card?.source_url ?? null,
    date: s.card?.date ?? null,
    hero_image: s.card?.hero_image ?? null,
  });

export const handlers = [
  http.get(`${API_BASE}/health`, () => {
    return HttpResponse.json({ status: "ok" });
  }),

  http.get(`${API_BASE}/signals/status-summary`, () => {
    return HttpResponse.json({
      counts: { pending: 3, completed: MOCK_SIGNALS.length, failed: 1 },
      total: MOCK_SIGNALS.length + 4,
    });
  }),

  http.get(`${API_BASE}/signals/search`, ({ request }) => {
    const url = new URL(request.url);
    const query = url.searchParams.get("q") ?? "";
    const limit = Number(url.searchParams.get("limit") ?? "20");
    const offset = Number(url.searchParams.get("offset") ?? "0");

    const matchingSignals = MOCK_SIGNALS.filter(
      (s) =>
        s.card?.title.toLowerCase().includes(query.toLowerCase()) ||
        s.card?.description?.toLowerCase().includes(query.toLowerCase())
    );

    const results = matchingSignals
      .slice(offset, offset + limit)
      .map(toSearchResultItem);

    return HttpResponse.json({
      results,
      total: matchingSignals.length,
      limit,
      offset,
    });
  }),

  http.get(`${API_BASE}/signals/by-entity/:entityId`, ({ request, params }) => {
    const url = new URL(request.url);
    const limit = Number(url.searchParams.get("limit") ?? "20");
    const offset = Number(url.searchParams.get("offset") ?? "0");
    const entityId = params.entityId as string;

    const matchingSignals = MOCK_SIGNALS.filter((s) =>
      s.entity_ids?.includes(entityId)
    );

    const results = matchingSignals
      .slice(offset, offset + limit)
      .map(toSearchResultItem);

    return HttpResponse.json({
      results,
      total: matchingSignals.length,
      limit,
      offset,
    });
  }),

  http.get(`${API_BASE}/signals/:signalId/related`, ({ params }) => {
    const signalId = params.signalId as string;
    const signal = MOCK_SIGNALS.find((s) => s.signal_id === signalId);

    if (!signal) {
      return HttpResponse.json(
        {
          error: {
            code: "SIGNAL_NOT_FOUND",
            message: `No signal with ID ${signalId}`,
          },
        },
        { status: 404 }
      );
    }

    const otherSignals = MOCK_SIGNALS.filter((s) => s.signal_id !== signalId);
    const results = otherSignals.slice(0, 2).map(toSearchResultItem);
    return HttpResponse.json({ results });
  }),

  http.get(`${API_BASE}/signals/:signalId`, ({ params }) => {
    const signalId = params.signalId as string;
    const signal = MOCK_SIGNALS.find((s) => s.signal_id === signalId);

    if (!signal) {
      return HttpResponse.json(
        {
          error: {
            code: "SIGNAL_NOT_FOUND",
            message: `No signal with ID ${signalId}`,
          },
        },
        { status: 404 }
      );
    }

    return HttpResponse.json(signal);
  }),

  http.post(`${API_BASE}/signals`, async ({ request }) => {
    const body = (await request.json()) as { url: string };

    if (!body.url || !body.url.startsWith("http")) {
      return HttpResponse.json(
        {
          error: {
            code: "INVALID_URL",
            message: "URL must start with http:// or https://",
          },
        },
        { status: 400 }
      );
    }

    return HttpResponse.json(
      {
        signal_id: `sig-${Date.now()}`,
        processing_status: "pending",
      },
      { status: 201 }
    );
  }),

  http.get(`${API_BASE}/projects`, () => {
    return HttpResponse.json(MOCK_PROJECTS);
  }),

  http.get(`${API_BASE}/projects/:projectId`, ({ params }) => {
    const project = MOCK_PROJECTS.find((p) => p.id === params.projectId);

    if (!project) {
      return HttpResponse.json(
        { error: { code: "NOT_FOUND", message: "Project not found" } },
        { status: 404 }
      );
    }

    return HttpResponse.json(project);
  }),

  http.get(`${API_BASE}/projects/:projectId/communities`, ({ params }) => {
    const projectId = params.projectId as string;
    const project = MOCK_PROJECTS.find((p) => p.id === projectId);

    if (!project) {
      return HttpResponse.json([]);
    }

    return HttpResponse.json(MOCK_COMMUNITIES);
  }),

  http.post(`${API_BASE}/projects/:projectId/detect-communities`, () => {
    return HttpResponse.json({
      communities_created: 3,
      status: "completed",
    });
  }),

  http.get(`${API_BASE}/projects/:projectId/signals`, ({ request, params }) => {
    const url = new URL(request.url);
    const projectId = params.projectId as string;
    const limit = Number(url.searchParams.get("limit") ?? "30");
    const offset = Number(url.searchParams.get("offset") ?? "0");

    const project = MOCK_PROJECTS.find((p) => p.id === projectId);
    if (!project) {
      return HttpResponse.json(
        { error: { code: "PROJECT_NOT_FOUND", message: "Project not found" } },
        { status: 404 }
      );
    }

    const results = MOCK_SIGNALS.slice(offset, offset + limit).map(toSearchResultItem);
    return HttpResponse.json({
      results,
      total: MOCK_SIGNALS.length,
      limit,
      offset,
    });
  }),

  http.get(`${API_BASE}/communities/:communityId`, ({ params }) => {
    const communityId = params.communityId as string;
    const allCommunities = [...MOCK_COMMUNITIES, ...MOCK_SUB_COMMUNITIES];
    const community = allCommunities.find((c) => c.id === communityId);

    if (!community) {
      return HttpResponse.json(
        { error: { code: "NOT_FOUND", message: "Community not found" } },
        { status: 404 }
      );
    }

    const subCommunities = MOCK_SUB_COMMUNITIES.filter(
      (c) => c.parent_community_id === communityId
    );

    return HttpResponse.json({
      ...community,
      sub_communities: subCommunities,
    });
  }),

  http.get(`${API_BASE}/communities/:communityId/signals`, ({ request, params }) => {
    const url = new URL(request.url);
    const communityId = params.communityId as string;
    const limit = Number(url.searchParams.get("limit") ?? "30");
    const offset = Number(url.searchParams.get("offset") ?? "0");

    const allCommunityIds = [...MOCK_COMMUNITIES, ...MOCK_SUB_COMMUNITIES].map(
      (c) => c.id
    );
    const isKnown = allCommunityIds.includes(communityId);

    const signals = isKnown
      ? MOCK_SIGNALS.slice(offset, offset + limit).map(toSearchResultItem)
      : [];

    return HttpResponse.json({
      results: signals,
      total: isKnown ? MOCK_SIGNALS.length : 0,
      limit,
      offset,
    });
  }),

  http.delete(`${API_BASE}/signals/:signalId`, ({ params }) => {
    const signalId = params.signalId as string;
    const index = MOCK_SIGNALS.findIndex((s) => s.signal_id === signalId);

    if (index === -1) {
      return HttpResponse.json(
        {
          error: {
            code: "SIGNAL_NOT_FOUND",
            message: `No signal with ID ${signalId}`,
          },
        },
        { status: 404 }
      );
    }

    MOCK_SIGNALS.splice(index, 1);
    return new HttpResponse(null, { status: 204 });
  }),

  http.delete(`${API_BASE}/communities/:communityId`, ({ params }) => {
    const communityId = params.communityId as string;

    const communityIndex = MOCK_COMMUNITIES.findIndex((c) => c.id === communityId);
    if (communityIndex !== -1) {
      MOCK_COMMUNITIES.splice(communityIndex, 1);
      return new HttpResponse(null, { status: 204 });
    }

    const subIndex = MOCK_SUB_COMMUNITIES.findIndex((c) => c.id === communityId);
    if (subIndex !== -1) {
      MOCK_SUB_COMMUNITIES.splice(subIndex, 1);
      return new HttpResponse(null, { status: 204 });
    }

    return HttpResponse.json(
      {
        error: {
          code: "COMMUNITY_NOT_FOUND",
          message: `No community with ID ${communityId}`,
        },
      },
      { status: 404 }
    );
  }),

  http.get(`${API_BASE}/entities/:entityId`, ({ params }) => {
    const entityId = params.entityId as string;

    const ENTITY_NAMES: Record<string, { name: string; type: Entity["type"] }> = {
      "ent-openai": { name: "OpenAI", type: "ORGANIZATION" },
      "ent-google": { name: "Google", type: "ORGANIZATION" },
      "ent-anthropic": { name: "Anthropic", type: "ORGANIZATION" },
      "ent-gpt4": { name: "GPT-4", type: "PRODUCT" },
      "ent-dalle": { name: "DALL-E", type: "PRODUCT" },
      "ent-chatgpt": { name: "ChatGPT", type: "PRODUCT" },
      "ent-altman": { name: "Sam Altman", type: "PERSON" },
      "ent-gpt5": { name: "GPT-5", type: "PRODUCT" },
      "ent-eu": { name: "European Union", type: "ORGANIZATION" },
      "ent-crispr": { name: "CRISPR", type: "TECHNOLOGY" },
      "ent-quantum": { name: "Quantum Computing", type: "TECHNOLOGY" },
    };

    const match = ENTITY_NAMES[entityId];
    const mentionCount = MOCK_SIGNALS.filter((s) =>
      s.entity_ids?.includes(entityId)
    ).length;
    const entity = getMockEntity({
      id: entityId,
      name: match?.name ?? "Unknown Entity",
      type: match?.type ?? "ORGANIZATION",
      mention_count: mentionCount,
    });

    const detail = getMockEntityDetailResponse({ entity, signal_count: mentionCount });
    return HttpResponse.json(detail);
  }),

  http.get(`${API_BASE}/entities/:entityId/relationships`, ({ params }) => {
    const detail = getMockEntityDetailResponse({
      entity: getMockEntity({ id: params.entityId as string }),
    });
    return HttpResponse.json(detail.connected_entities);
  }),
];
