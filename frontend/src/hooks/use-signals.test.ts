import { describe, it, expect, beforeAll, afterAll, afterEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { useSignal, useSearch } from "./use-signals";
import { createQueryWrapper } from "@/lib/test-utils";

const API_BASE = "http://localhost:8000";

const server = setupServer();

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("useSignal", () => {
  it("should fetch and return a signal", async () => {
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

    const { result } = renderHook(() => useSignal("sig-123"), {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.signal_id).toBe("sig-123");
    expect(result.current.data?.card?.title).toBe("Test Signal");
  });

  it("should not fetch when signalId is null", () => {
    const { result } = renderHook(() => useSignal(null), {
      wrapper: createQueryWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
  });
});

describe("useSearch", () => {
  it("should fetch search results", async () => {
    server.use(
      http.get(`${API_BASE}/signals/search`, () => {
        return HttpResponse.json({
          results: [
            {
              signal_id: "sig-1",
              title: "Result",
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

    const { result } = renderHook(() => useSearch("openai"), {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.results).toHaveLength(1);
  });

  it("should not fetch when query is empty", () => {
    const { result } = renderHook(() => useSearch(""), {
      wrapper: createQueryWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
  });
});
