import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import EntityRoutePage from "./page";

vi.mock("next/navigation", () => ({
  useParams: () => ({ projectId: "proj-human-ai", entityId: "ent-openai" }),
  useRouter: () => ({ push: vi.fn(), back: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("EntityRoutePage", () => {
  it("should render the entity name after loading", async () => {
    render(<EntityRoutePage />, { wrapper: createQueryWrapper() });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "OpenAI" })).toBeInTheDocument();
    });
  });

  it("should render connected entities", async () => {
    render(<EntityRoutePage />, { wrapper: createQueryWrapper() });

    await waitFor(() => {
      expect(screen.getByText("GPT-4")).toBeInTheDocument();
    });
  });
});
