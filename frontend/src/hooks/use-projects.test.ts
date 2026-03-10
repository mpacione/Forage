import { renderHook, waitFor } from "@testing-library/react";
import { describe, it, expect, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import { useProjects, useCommunities, useCommunity } from "@/hooks/use-projects";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("project and community hooks", () => {
  it("should fetch projects", async () => {
    const { result } = renderHook(() => useProjects(), {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.length).toBe(2);
    expect(result.current.data?.[0].name).toBe("Human AI Futures");
  });

  it("should fetch communities for a project", async () => {
    const { result } = renderHook(
      () => useCommunities("proj-human-ai"),
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.length).toBeGreaterThan(0);
  });

  it("should not fetch communities when projectId is null", async () => {
    const { result } = renderHook(() => useCommunities(null), {
      wrapper: createQueryWrapper(),
    });

    expect(result.current.isFetching).toBe(false);
  });

  it("should fetch a community with sub-communities", async () => {
    const { result } = renderHook(() => useCommunity("comm-ethics"), {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(result.current.data?.name).toBe("Ethics & Regulation");
    expect(result.current.data?.sub_communities.length).toBeGreaterThan(0);
  });
});
