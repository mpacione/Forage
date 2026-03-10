import { describe, it, expect, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import {
  fetchProjects,
  fetchProject,
  fetchCommunities,
  fetchCommunity,
  fetchCommunitySignals,
  ApiError,
} from "@/lib/api-client";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("project and community API client", () => {
  it("should fetch all projects", async () => {
    const projects = await fetchProjects();

    expect(projects.length).toBe(2);
    expect(projects[0].id).toBe("proj-human-ai");
    expect(projects[0].name).toBe("Human AI Futures");
    expect(projects[0].signal_count).toBe(1247);
  });

  it("should fetch a single project by ID", async () => {
    const project = await fetchProject("proj-human-ai");

    expect(project.id).toBe("proj-human-ai");
    expect(project.name).toBe("Human AI Futures");
  });

  it("should throw for unknown project", async () => {
    await expect(fetchProject("proj-nonexistent")).rejects.toThrow(ApiError);
  });

  it("should fetch communities for a project", async () => {
    const communities = await fetchCommunities("proj-human-ai");

    expect(communities.length).toBeGreaterThan(0);
    expect(communities[0].id).toBeTruthy();
    expect(communities[0].name).toBeTruthy();
  });

  it("should fetch a single community with sub-communities", async () => {
    const community = await fetchCommunity("comm-ethics");

    expect(community.id).toBe("comm-ethics");
    expect(community.name).toBe("Ethics & Regulation");
    expect(community.sub_communities.length).toBeGreaterThan(0);
  });

  it("should fetch signals for a community", async () => {
    const result = await fetchCommunitySignals({
      communityId: "comm-ethics",
    });

    expect(result.results.length).toBeGreaterThan(0);
    expect(result.total).toBeGreaterThan(0);
  });
});
