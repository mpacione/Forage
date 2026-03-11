import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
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

  it("should render a sort dropdown with options", async () => {
    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    const sortSelect = screen.getByRole("combobox", { name: /sort/i });
    expect(sortSelect).toBeInTheDocument();

    const options = within(sortSelect).getAllByRole("option");
    expect(options).toHaveLength(2);
  });

  it("should sort communities by signal count by default", async () => {
    render(
      <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("Large Language Models")).toBeInTheDocument();
    });

    const buttons = screen.getAllByRole("button").filter(
      (btn) => btn.getAttribute("aria-label") !== "Add URL"
    );
    const firstCardName = buttons[0]?.textContent;
    expect(firstCardName).toContain("Large Language Models");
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

    await user.selectOptions(
      screen.getByRole("combobox", { name: /sort/i }),
      "name"
    );

    const buttons = screen.getAllByRole("button").filter(
      (btn) => btn.getAttribute("aria-label") !== "Add URL"
    );
    const firstCardName = buttons[0]?.textContent;
    expect(firstCardName).toContain("Biotechnology");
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

  it("should show empty state when no communities exist", async () => {
    render(
      <ProjectFeed projectId="proj-empty" projectName="Empty Project" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByText(/no communities detected yet/i)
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

      const searchInput = screen.getByPlaceholderText("Search signals...");
      await user.type(searchInput, "Quantum");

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

      const searchInput = screen.getByPlaceholderText("Search signals...");
      await user.type(searchInput, "Quantum");

      await waitFor(() => {
        expect(
          screen.getByText("Quantum Computing Breakthrough at Google")
        ).toBeInTheDocument();
      });

      expect(screen.getByText("Quantum Computing")).toBeInTheDocument();
    });

    it("should show a back button with the project name when searching", async () => {
      const user = userEvent.setup();

      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      const searchInput = screen.getByPlaceholderText("Search signals...");
      await user.type(searchInput, "Quantum");

      await waitFor(() => {
        expect(
          screen.getByRole("button", { name: /back to human ai futures/i })
        ).toBeInTheDocument();
      });
    });

    it("should return to community grid when back button is clicked", async () => {
      const user = userEvent.setup();

      render(
        <ProjectFeed projectId="proj-human-ai" projectName="Human AI Futures" />,
        { wrapper: createQueryWrapper() }
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      const searchInput = screen.getByPlaceholderText("Search signals...");
      await user.type(searchInput, "Quantum");

      await waitFor(() => {
        expect(
          screen.getByText("Quantum Computing Breakthrough at Google")
        ).toBeInTheDocument();
      });

      await user.click(
        screen.getByRole("button", { name: /back to human ai futures/i })
      );

      await waitFor(() => {
        expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      });

      expect(
        screen.queryByText("Quantum Computing Breakthrough at Google")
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

      const searchInput = screen.getByPlaceholderText("Search signals...");
      await user.type(searchInput, "Quantum");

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

      const searchInput = screen.getByPlaceholderText("Search signals...");
      await user.type(searchInput, "Quantum");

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

      const searchInput = screen.getByPlaceholderText("Search signals...");
      await user.type(searchInput, "zzzznonexistent");

      await waitFor(() => {
        expect(
          screen.getByText(/no results found/i)
        ).toBeInTheDocument();
      });
    });
  });
});
