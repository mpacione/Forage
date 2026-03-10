import { describe, it, expect, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "./server";
import {
  fetchSignal,
  fetchSearch,
  fetchSignalsByEntity,
  createSignal,
  fetchStatusSummary,
  ApiError,
} from "@/lib/api-client";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("MSW mock handlers", () => {
  describe("signals", () => {
    it("should return a signal by ID", async () => {
      const result = await fetchSignal("sig-001");

      expect(result.signal_id).toBe("sig-001");
      expect(result.card?.title).toBe(
        "The Future of AI Regulation in Europe"
      );
      expect(result.processing_status).toBe("completed");
    });

    it("should return 404 for unknown signal", async () => {
      await expect(fetchSignal("sig-nonexistent")).rejects.toThrow(ApiError);
    });

    it("should search signals by query", async () => {
      const result = await fetchSearch({ query: "OpenAI" });

      expect(result.results.length).toBeGreaterThan(0);
      expect(result.total).toBeGreaterThan(0);
    });

    it("should return signals by entity", async () => {
      const result = await fetchSignalsByEntity({ entityId: "ent-openai" });

      expect(result.results.length).toBeGreaterThan(0);
    });

    it("should create a signal from URL", async () => {
      const result = await createSignal("https://example.com/new-article");

      expect(result.signal_id).toBeTruthy();
      expect(result.processing_status).toBe("pending");
    });

    it("should reject invalid URL on create", async () => {
      await expect(createSignal("not-a-url")).rejects.toMatchObject({
        code: "INVALID_URL",
      });
    });

    it("should return status summary", async () => {
      const result = await fetchStatusSummary();

      expect(result.total).toBeGreaterThan(0);
      expect(result.counts.completed).toBeGreaterThan(0);
    });
  });
});
