import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import { getMockSearchResultItem } from "@/mocks/fixtures";
import { ProjectFeed } from "./project-feed";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("ProjectFeed", () => {
  it("should render the project name in the top bar", async () => {
    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    expect(screen.getByText("Human AI Futures")).toBeInTheDocument();
  });

  it("should render skeleton cards while loading", () => {
    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    expect(screen.getAllByTestId("community-card-skeleton").length).toBeGreaterThan(0);
  });

  it("should render community cards after loading", async () => {
    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
    });

    expect(screen.getByText("Large Language Models")).toBeInTheDocument();
    expect(screen.getByText("Robotics & Embodied AI")).toBeInTheDocument();
  });

  it("should render signal counts for communities", async () => {
    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("121 Signals")).toBeInTheDocument();
    });
  });

  it("should render sub-topic counts for communities with children", async () => {
    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("11 sub-topics")).toBeInTheDocument();
    });
  });

  it("should call onCommunityClick when a community card is clicked", async () => {
    const onCommunityClick = vi.fn();

    render(
      <ProjectFeed
        projectId="proj-human-ai"
        projectName="Human AI Futures"
        onCommunityClick={onCommunityClick}
      />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
    });

    const { default: userEvent } = await import("@testing-library/user-event");
    const user = userEvent.setup();

    const ethicsCard = screen.getByText("Ethics & Regulation").closest("button");
    await user.click(ethicsCard!);

    expect(onCommunityClick).toHaveBeenCalledWith("comm-ethics");
  });

  it("should render a sort button with options", async () => {
    const user = userEvent.setup();

    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    const sortButton = screen.getByRole("button", { name: /sort/i });
    expect(sortButton).toBeInTheDocument();

    await user.click(sortButton);
    await waitFor(() => {
      expect(screen.getByText("Signal count")).toBeInTheDocument();
    });
    expect(screen.getByText("Name (A-Z)")).toBeInTheDocument();
  });

  it("should sort communities by signal count by default", async () => {
    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("Large Language Models")).toBeInTheDocument();
    });

    const headings = screen.getAllByRole("heading", { level: 3 });
    expect(headings[0]?.textContent).toBe("Large Language Models");
  });

  it("should sort communities by name when name sort is selected", async () => {
    const user = userEvent.setup();

    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("Large Language Models")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /sort/i }));
    await waitFor(() => {
      expect(screen.getByText("Name (A-Z)")).toBeInTheDocument();
    });
    await user.click(screen.getByText("Name (A-Z)"));

    await waitFor(() => {
      const headings = screen.getAllByRole("heading", { level: 3 });
      expect(headings[0]?.textContent).toContain("Biotechnology");
    });
  });

  it("should render project switcher when projects are provided", async () => {
    const user = userEvent.setup();
    const onProjectSelect = vi.fn();

    render(
      <ProjectFeed
        projectId="proj-human-ai"
        projectName="Human AI Futures"
        onProjectSelect={onProjectSelect}
      />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: /human ai futures/i })
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /human ai futures/i }));

    expect(screen.getByText("Climate & Sustainability")).toBeInTheDocument();

    await user.click(screen.getByText("Climate & Sustainability"));
    expect(onProjectSelect).toHaveBeenCalledWith("proj-climate");
  });

  it("should render signal cards at the project root", async () => {
    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });
  });

  it("should call onSignalClick when a signal card at project root is clicked", async () => {
    const user = userEvent.setup();
    const onSignalClick = vi.fn();

    render(
      <ProjectFeed
        projectId="proj-human-ai"
        projectName="Human AI Futures"
        onSignalClick={onSignalClick}
      />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    await user.click(
      screen.getByText("The Future of AI Regulation in Europe").closest("button")!
    );

    expect(onSignalClick).toHaveBeenCalledWith("sig-001");
  });

  it("should show empty state when no communities exist", async () => {
    render(
      <ProjectFeed projectId="proj-empty" projectName="Empty Project" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByText(/no signals yet/i)
      ).toBeInTheDocument();
    });
  });

  describe("cross-level search", () => {
    it("should show matching signal cards from the API when searching", async () => {
      const user = userEvent.setup();

      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      await user.click(screen.getByRole("button", { name: /search/i }));
      await user.type(screen.getByPlaceholderText("Search signals..."), "Quantum");

      await waitFor(() => {
        expect(
          screen.getByText("Quantum Computing Breakthrough at Google")
        ).toBeInTheDocument();
      });
    });

    it("should show matching community cards alongside signal results when searching", async () => {
      const user = userEvent.setup();

      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      await user.click(screen.getByRole("button", { name: /search/i }));
      await user.type(screen.getByPlaceholderText("Search signals..."), "Quantum");

      await waitFor(() => {
        expect(
          screen.getByText("Quantum Computing Breakthrough at Google")
        ).toBeInTheDocument();
      });

      expect(screen.getByText("Quantum Computing")).toBeInTheDocument();
    });

    it("should show a close search button when searching", async () => {
      const user = userEvent.setup();

      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      await user.click(screen.getByRole("button", { name: /search/i }));
      await user.type(screen.getByPlaceholderText("Search signals..."), "Quantum");

      expect(
        screen.getByRole("button", { name: /close search/i })
      ).toBeInTheDocument();
    });

    it("should return to community grid when close search button is clicked", async () => {
      const user = userEvent.setup();

      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      await user.click(screen.getByRole("button", { name: /search/i }));
      await user.type(screen.getByPlaceholderText("Search signals..."), "Quantum");

      await waitFor(() => {
        expect(
          screen.getByText("Quantum Computing Breakthrough at Google")
        ).toBeInTheDocument();
      });

      await user.click(
        screen.getByRole("button", { name: /close search/i })
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      expect(
        screen.queryByPlaceholderText("Search signals...")
      ).not.toBeInTheDocument();
    });

    it("should call onSignalClick when a signal card in search results is clicked", async () => {
      const user = userEvent.setup();
      const onSignalClick = vi.fn();

      render(
        <ProjectFeed
          projectId="proj-human-ai"
          projectName="Human AI Futures"
          onSignalClick={onSignalClick}
        />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      await user.click(screen.getByRole("button", { name: /search/i }));
      await user.type(screen.getByPlaceholderText("Search signals..."), "Quantum");

      await waitFor(() => {
        expect(
          screen.getByText("Quantum Computing Breakthrough at Google")
        ).toBeInTheDocument();
      });

      await user.click(
        screen.getByText("Quantum Computing Breakthrough at Google").closest("button")!
      );

      expect(onSignalClick).toHaveBeenCalledWith("sig-003");
    });

    it("should call onCommunityClick when a community card in search results is clicked", async () => {
      const user = userEvent.setup();
      const onCommunityClick = vi.fn();

      render(
        <ProjectFeed
          projectId="proj-human-ai"
          projectName="Human AI Futures"
          onCommunityClick={onCommunityClick}
        />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      await user.click(screen.getByRole("button", { name: /search/i }));
      await user.type(screen.getByPlaceholderText("Search signals..."), "Quantum");

      await waitFor(() => {
        expect(screen.getByText("Quantum Computing")).toBeInTheDocument();
      });

      await user.click(
        screen.getByText("Quantum Computing").closest("button")!
      );

      expect(onCommunityClick).toHaveBeenCalledWith("comm-quantum");
    });

    it("should show an empty state when search has no results", async () => {
      const user = userEvent.setup();

      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      await user.click(screen.getByRole("button", { name: /search/i }));
      await user.type(screen.getByPlaceholderText("Search signals..."), "zzzznonexistent");

      await waitFor(() => {
        expect(
          screen.getByText(/no results found/i)
        ).toBeInTheDocument();
      });
    });
  });

  describe("detect communities", () => {
    it("should render a detect communities button", async () => {
      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      expect(
        screen.getByRole("button", { name: /detect communities/i })
      ).toBeInTheDocument();
    });

    it("should call the detect communities API when button is clicked", async () => {
      const user = userEvent.setup();
      let detectCalled = false;

      server.use(
        http.post(`${API_BASE}/projects/:projectId/detect-communities`, () => {
          detectCalled = true;
          return HttpResponse.json({
            communities_created: 3,
            status: "completed",
          });
        })
      );

      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      await user.click(
        screen.getByRole("button", { name: /detect communities/i })
      );

      await waitFor(() => {
        expect(detectCalled).toBe(true);
      });
    });
  });

  describe("load more", () => {
    const paginatedSignals = Array.from({ length: 4 }, (_, i) =>
      getMockSearchResultItem({
        signal_id: `sig-page-${i}`,
        title: `Paginated Signal ${i + 1}`,
      })
    );

    const setupPaginatedHandler = (pageSize = 2) => {
      server.use(
        http.get(`${API_BASE}/projects/:projectId/signals`, ({ request }) => {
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

      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Paginated Signal 1")).toBeInTheDocument();
      });

      expect(
        screen.getByRole("button", { name: /load more/i })
      ).toBeInTheDocument();
    });

    it("should not render Load More button when all signals are loaded", async () => {
      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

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

      server.use(
        http.get(`${API_BASE}/projects/:projectId/signals`, ({ request }) => {
          const url = new URL(request.url);
          const limit = 2;
          const offset = Number(url.searchParams.get("offset") ?? "0");

          const results = paginatedSignals.slice(offset, offset + limit);

          return HttpResponse.json({
            results,
            total: paginatedSignals.length,
            limit,
            offset,
          });
        })
      );

      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Paginated Signal 1")).toBeInTheDocument();
      });

      expect(screen.getByText("Paginated Signal 2")).toBeInTheDocument();
      expect(screen.queryByText("Paginated Signal 3")).not.toBeInTheDocument();

      await user.click(screen.getByRole("button", { name: /load more/i }));

      await waitFor(() => {
        expect(screen.getByText("Paginated Signal 3")).toBeInTheDocument();
      });

      expect(screen.getByText("Paginated Signal 4")).toBeInTheDocument();
    });
  });
});
