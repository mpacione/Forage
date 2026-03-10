import { describe, it, expect, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { fetchEntity } from "@/lib/api-client";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("fetchEntity", () => {
  it("should fetch entity detail by ID", async () => {
    const detail = await fetchEntity("ent-openai");

    expect(detail.entity.name).toBe("OpenAI");
    expect(detail.entity.type).toBe("ORGANIZATION");
    expect(detail.signal_count).toBe(47);
  });

  it("should include connected entities grouped by relationship type", async () => {
    const detail = await fetchEntity("ent-openai");

    expect(detail.connected_entities.length).toBeGreaterThan(0);
    expect(detail.connected_entities[0].relationship_type).toBe("CREATED");
  });
});
