import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import { getMockSearchResultItem } from "@/mocks/fixtures";
import { SignalMasonry } from "./signal-masonry";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("SignalMasonry", () => {
  const defaultProps = {
    projectId: "proj-001",
    projectName: "Test Project",
    communityId: "comm-ethics",
    communityName: "AI & Machine Learning",
    onSignalClick: vi.fn(),
  };

  it("should render breadcrumb navigation with project and community names", () => {
    render(<SignalMasonry {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByText("Test Project")).toBeInTheDocument();
    expect(screen.getByText("AI & Machine Learning")).toBeInTheDocument();
  });

  it("should render skeleton cards while loading", () => {
    render(<SignalMasonry {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getAllByTestId("signal-card-skeleton").length).toBeGreaterThan(0);
  });

  it("should render signal cards after loading", async () => {
    render(<SignalMasonry {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });
  });

  it("should call onSignalClick when a signal card is clicked", async () => {
    const onSignalClick = vi.fn();
    const user = userEvent.setup();

    render(
      <SignalMasonry {...defaultProps} onSignalClick={onSignalClick} />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    const card = screen
      .getByText("The Future of AI Regulation in Europe")
      .closest("button");
    await user.click(card!);

    expect(onSignalClick).toHaveBeenCalledWith("sig-001");
  });

  it("should render a search icon button", () => {
    render(<SignalMasonry {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByRole("button", { name: /search/i })).toBeInTheDocument();
  });

  it("should show empty state when no signals exist", async () => {
    render(
      <SignalMasonry
        {...defaultProps}
        communityId="comm-empty"
      />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByText(
          "No signals yet. Signals will appear here as they're processed."
        )
      ).toBeInTheDocument();
    });
  });

  it("should render a sort button with newest and oldest options", async () => {
    const user = userEvent.setup();

    render(<SignalMasonry {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    const sortButton = screen.getByRole("button", { name: /sort/i });
    expect(sortButton).toBeInTheDocument();

    await user.click(sortButton);
    await waitFor(() => {
      expect(screen.getByText("Newest first")).toBeInTheDocument();
    });
    expect(screen.getByText("Oldest first")).toBeInTheDocument();
  });

  it("should filter signals when typing in the search input", async () => {
    const user = userEvent.setup();

    render(<SignalMasonry {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /search/i }));
    await user.type(screen.getByPlaceholderText("Search signals..."), "Quantum");

    expect(
      screen.getByText("Quantum Computing Breakthrough at Google")
    ).toBeInTheDocument();
    expect(
      screen.queryByText("The Future of AI Regulation in Europe")
    ).not.toBeInTheDocument();
  });

  it("should make the project breadcrumb a link", () => {
    render(<SignalMasonry {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    const projectLink = screen.getByText("Test Project");
    expect(projectLink.closest("a")).toHaveAttribute(
      "href",
      "/projects/proj-001"
    );
  });

  describe("load more", () => {
    const paginatedSignals = Array.from({ length: 4 }, (_, i) =>
      getMockSearchResultItem({
        signal_id: `sig-comm-${i}`,
        title: `Community Signal ${i + 1}`,
      })
    );

    const setupPaginatedHandler = (pageSize = 2) => {
      server.use(
        http.get(`${API_BASE}/communities/:communityId/signals`, ({ request }) => {
          const url = new URL(request.url);
          const offset = Number(url.searchParams.get("offset") ?? "0");

          const results = paginatedSignals.slice(offset, offset + pageSize);

          return HttpResponse.json({
            results,
            total: paginatedSignals.length,
            limit: pageSize,
            offset,
          });
        })
      );
    };

    it("should render a Load More button when there are more signals to load", async () => {
      setupPaginatedHandler();

      render(<SignalMasonry {...defaultProps} />, {
        wrapper: createQueryWrapper(),
      });

      await waitFor(() => {
        expect(screen.getByText("Community Signal 1")).toBeInTheDocument();
      });

      expect(
        screen.getByRole("button", { name: /load more/i })
      ).toBeInTheDocument();
    });

    it("should not render Load More button when all signals are loaded", async () => {
      render(<SignalMasonry {...defaultProps} />, {
        wrapper: createQueryWrapper(),
      });

      await waitFor(() => {
        expect(
          screen.getByText("The Future of AI Regulation in Europe")
        ).toBeInTheDocument();
      });

      expect(
        screen.queryByRole("button", { name: /load more/i })
      ).not.toBeInTheDocument();
    });

    it("should load more signals when Load More is clicked", async () => {
      const user = userEvent.setup();
      setupPaginatedHandler();

      render(<SignalMasonry {...defaultProps} />, {
        wrapper: createQueryWrapper(),
      });

      await waitFor(() => {
        expect(screen.getByText("Community Signal 1")).toBeInTheDocument();
      });

      expect(screen.getByText("Community Signal 2")).toBeInTheDocument();
      expect(screen.queryByText("Community Signal 3")).not.toBeInTheDocument();

      await user.click(screen.getByRole("button", { name: /load more/i }));

      await waitFor(() => {
        expect(screen.getByText("Community Signal 3")).toBeInTheDocument();
      });

      expect(screen.getByText("Community Signal 4")).toBeInTheDocument();
    });
  });
});
