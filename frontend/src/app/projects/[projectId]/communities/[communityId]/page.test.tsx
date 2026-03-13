import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import CommunityPage from "./page";

vi.mock("next/navigation", () => ({
  useParams: () => ({ projectId: "proj-human-ai", communityId: "comm-ethics" }),
  useRouter: () => ({ push: vi.fn() }),
}));

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("CommunityPage", () => {
  it("should render the community name after loading", async () => {
    render(<CommunityPage />, { wrapper: createQueryWrapper() });

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Ethics & Regulation" })
      ).toBeInTheDocument();
    });
  });

  it("should render signal cards after loading", async () => {
    render(<CommunityPage />, { wrapper: createQueryWrapper() });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });
  });
});
