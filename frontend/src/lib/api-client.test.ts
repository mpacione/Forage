import { describe, it, expect, beforeAll, afterAll, afterEach } from "vitest";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import {
  fetchSignal,
  fetchSearch,
  fetchSignalsByEntity,
  createSignal,
  fetchStatusSummary,
  ApiError,
} from "./api-client";

const API_BASE = "http://localhost:8000";

const server = setupServer();

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("API client", () => {
  describe("fetchSignal", () => {
    it("should fetch and parse a signal detail response", async () => {
      server.use(
        http.get(`${API_BASE}/signals/sig-123`, () => {
          return HttpResponse.json({
            signal_id: "sig-123",
            processing_status: "completed",
            card: {
              title: "Test Signal",
              source_domain: "example.com",
              source_url: "https://example.com/test",
            },
            entity_ids: ["ent-1"],
          });
        })
      );

      const result = await fetchSignal("sig-123");

      expect(result.signal_id).toBe("sig-123");
      expect(result.card?.title).toBe("Test Signal");
      expect(result.entity_ids).toEqual(["ent-1"]);
    });

    it("should throw ApiError on 404", async () => {
      server.use(
        http.get(`${API_BASE}/signals/sig-missing`, () => {
          return HttpResponse.json(
            {
              error: {
                code: "SIGNAL_NOT_FOUND",
                message: "No signal with this ID",
              },
            },
            { status: 404 }
          );
        })
      );

      await expect(fetchSignal("sig-missing")).rejects.toThrow(ApiError);
      await expect(fetchSignal("sig-missing")).rejects.toMatchObject({
        code: "SIGNAL_NOT_FOUND",
      });
    });
  });

  describe("fetchSearch", () => {
    it("should fetch search results with pagination", async () => {
      server.use(
        http.get(`${API_BASE}/signals/search`, ({ request }) => {
          const url = new URL(request.url);
          expect(url.searchParams.get("q")).toBe("openai");
          expect(url.searchParams.get("limit")).toBe("20");
          expect(url.searchParams.get("offset")).toBe("0");

          return HttpResponse.json({
            results: [
              {
                signal_id: "sig-1",
                title: "OpenAI News",
                topics: ["ai"],
                processing_status: "completed",
              },
            ],
            total: 1,
            limit: 20,
            offset: 0,
          });
        })
      );

      const result = await fetchSearch({
        query: "openai",
        limit: 20,
        offset: 0,
      });

      expect(result.results).toHaveLength(1);
      expect(result.total).toBe(1);
    });
  });

  describe("fetchSignalsByEntity", () => {
    it("should fetch signals for an entity with pagination", async () => {
      server.use(
        http.get(`${API_BASE}/signals/by-entity/ent-1`, ({ request }) => {
          const url = new URL(request.url);
          expect(url.searchParams.get("limit")).toBe("20");
          expect(url.searchParams.get("offset")).toBe("0");

          return HttpResponse.json({
            results: [
              {
                signal_id: "sig-1",
                title: "Entity Signal",
                topics: [],
                processing_status: "completed",
              },
            ],
            total: 1,
            limit: 20,
            offset: 0,
          });
        })
      );

      const result = await fetchSignalsByEntity({
        entityId: "ent-1",
        limit: 20,
        offset: 0,
      });

      expect(result.results).toHaveLength(1);
    });
  });

  describe("createSignal", () => {
    it("should submit a URL and return the new signal", async () => {
      server.use(
        http.post(`${API_BASE}/signals`, async ({ request }) => {
          const body = (await request.json()) as { url: string };
          expect(body.url).toBe("https://example.com/new");

          return HttpResponse.json(
            {
              signal_id: "sig-new",
              processing_status: "pending",
            },
            { status: 201 }
          );
        })
      );

      const result = await createSignal("https://example.com/new");

      expect(result.signal_id).toBe("sig-new");
      expect(result.processing_status).toBe("pending");
    });

    it("should throw ApiError on duplicate URL", async () => {
      server.use(
        http.post(`${API_BASE}/signals`, () => {
          return HttpResponse.json(
            {
              error: {
                code: "DUPLICATE_URL",
                message: "URL already exists",
                existing_signal_id: "sig-existing",
              },
            },
            { status: 409 }
          );
        })
      );

      await expect(
        createSignal("https://example.com/dupe")
      ).rejects.toMatchObject({
        code: "DUPLICATE_URL",
        existingSignalId: "sig-existing",
      });
    });
  });

  describe("fetchStatusSummary", () => {
    it("should fetch processing status counts", async () => {
      server.use(
        http.get(`${API_BASE}/signals/status-summary`, () => {
          return HttpResponse.json({
            counts: { pending: 5, completed: 100, failed: 2 },
            total: 107,
          });
        })
      );

      const result = await fetchStatusSummary();

      expect(result.counts.pending).toBe(5);
      expect(result.total).toBe(107);
    });
  });

  describe("network errors", () => {
    it("should throw ApiError on network failure", async () => {
      server.use(
        http.get(`${API_BASE}/signals/sig-123`, () => {
          return HttpResponse.error();
        })
      );

      await expect(fetchSignal("sig-123")).rejects.toThrow(ApiError);
    });
  });
});
