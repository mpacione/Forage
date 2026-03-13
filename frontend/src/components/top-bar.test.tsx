import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { FolderOpen, Layers } from "lucide-react";
import { TopBar } from "./top-bar";

vi.mock("next-themes", () => ({
  useTheme: () => ({
    theme: "light",
    setTheme: vi.fn(),
  }),
}));

describe("TopBar", () => {
  describe("project feed variant", () => {
    it("should render the project name", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
        />
      );

      expect(screen.getByText("Human AI Futures")).toBeInTheDocument();
    });

    it("should render a search icon button", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
        />
      );

      expect(screen.getByRole("button", { name: /search/i })).toBeInTheDocument();
    });

    it("should render the add URL button", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
        />
      );

      expect(
        screen.getByRole("button", { name: /add url/i })
      ).toBeInTheDocument();
    });

    it("should call onAddUrl when add URL button is clicked", async () => {
      const user = userEvent.setup();
      const onAddUrl = vi.fn();

      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
          onAddUrl={onAddUrl}
        />
      );

      await user.click(screen.getByRole("button", { name: /add url/i }));
      expect(onAddUrl).toHaveBeenCalledOnce();
    });
  });

  describe("project switcher", () => {
    it("should render project name as a clickable button when projects are provided", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
          projects={[
            { id: "proj-1", name: "Human AI Futures", description: "", signal_count: 1247, community_count: 24, created_at: "", updated_at: "" },
            { id: "proj-2", name: "Climate & Sustainability", description: "", signal_count: 832, community_count: 18, created_at: "", updated_at: "" },
          ]}
          onProjectSelect={() => {}}
        />
      );

      expect(
        screen.getByRole("button", { name: /human ai futures/i })
      ).toBeInTheDocument();
    });

    it("should show project list when switcher button is clicked", async () => {
      const user = userEvent.setup();

      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
          projects={[
            { id: "proj-1", name: "Human AI Futures", description: "", signal_count: 1247, community_count: 24, created_at: "", updated_at: "" },
            { id: "proj-2", name: "Climate & Sustainability", description: "", signal_count: 832, community_count: 18, created_at: "", updated_at: "" },
          ]}
          onProjectSelect={() => {}}
        />
      );

      await user.click(screen.getByRole("button", { name: /human ai futures/i }));

      expect(screen.getByText("Climate & Sustainability")).toBeInTheDocument();
      expect(screen.getByText("832 signals")).toBeInTheDocument();
    });

    it("should call onProjectSelect when a project is clicked", async () => {
      const user = userEvent.setup();
      const onProjectSelect = vi.fn();

      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
          projects={[
            { id: "proj-1", name: "Human AI Futures", description: "", signal_count: 1247, community_count: 24, created_at: "", updated_at: "" },
            { id: "proj-2", name: "Climate & Sustainability", description: "", signal_count: 832, community_count: 18, created_at: "", updated_at: "" },
          ]}
          onProjectSelect={onProjectSelect}
        />
      );

      await user.click(screen.getByRole("button", { name: /human ai futures/i }));
      await user.click(screen.getByText("Climate & Sustainability"));

      expect(onProjectSelect).toHaveBeenCalledWith("proj-2");
    });
  });

  describe("sort dropdown", () => {
    it("should render a sort button when sortOptions are provided", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
          sortOptions={[
            { value: "name", label: "Name (A-Z)" },
            { value: "signals", label: "Signal count" },
          ]}
          onSortChange={() => {}}
        />
      );

      expect(screen.getByRole("button", { name: /sort/i })).toBeInTheDocument();
    });

    it("should not render a sort button when sortOptions are not provided", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
        />
      );

      expect(screen.queryByRole("button", { name: /sort/i })).not.toBeInTheDocument();
    });

    it("should call onSortChange when a sort option is clicked", async () => {
      const user = userEvent.setup();
      const onSortChange = vi.fn();

      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
          sortOptions={[
            { value: "signals", label: "Signal count" },
            { value: "name", label: "Name (A-Z)" },
          ]}
          onSortChange={onSortChange}
        />
      );

      await user.click(screen.getByRole("button", { name: /sort/i }));
      await waitFor(() => {
        expect(screen.getByText("Name (A-Z)")).toBeInTheDocument();
      });
      await user.click(screen.getByText("Name (A-Z)"));

      expect(onSortChange).toHaveBeenCalledWith("name");
    });
  });

  describe("search mode", () => {
    it("should show search input when search icon is clicked", async () => {
      const user = userEvent.setup();

      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
        />
      );

      await user.click(screen.getByRole("button", { name: /search/i }));

      expect(screen.getByPlaceholderText("Search signals...")).toBeInTheDocument();
    });

    it("should show a close search button when search is open", async () => {
      const user = userEvent.setup();

      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
        />
      );

      await user.click(screen.getByRole("button", { name: /search/i }));

      expect(
        screen.getByRole("button", { name: /close search/i })
      ).toBeInTheDocument();
    });

    it("should call onSearchChange when typing in search mode", async () => {
      const user = userEvent.setup();
      const onSearchChange = vi.fn();

      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={onSearchChange}
        />
      );

      await user.click(screen.getByRole("button", { name: /search/i }));
      await user.type(screen.getByPlaceholderText("Search signals..."), "AI");

      expect(onSearchChange).toHaveBeenCalled();
    });

    it("should exit search mode when close search button is clicked", async () => {
      const user = userEvent.setup();

      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
        />
      );

      await user.click(screen.getByRole("button", { name: /search/i }));
      expect(screen.getByPlaceholderText("Search signals...")).toBeInTheDocument();

      await user.click(screen.getByRole("button", { name: /close search/i }));

      expect(screen.queryByPlaceholderText("Search signals...")).not.toBeInTheDocument();
      expect(screen.getByRole("button", { name: /search/i })).toBeInTheDocument();
    });

    it("should call onSearchChange with empty string when close search button is clicked", async () => {
      const user = userEvent.setup();
      const onSearchChange = vi.fn();

      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={onSearchChange}
        />
      );

      await user.click(screen.getByRole("button", { name: /search/i }));
      await user.type(screen.getByPlaceholderText("Search signals..."), "Quantum");
      onSearchChange.mockClear();

      await user.click(screen.getByRole("button", { name: /close search/i }));

      expect(onSearchChange).toHaveBeenCalledWith("");
    });

    it("should hide sort and add URL buttons when search is open", async () => {
      const user = userEvent.setup();

      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
          onAddUrl={() => {}}
          sortOptions={[
            { value: "signals", label: "Signal count" },
            { value: "name", label: "Name (A-Z)" },
          ]}
          onSortChange={() => {}}
        />
      );

      await user.click(screen.getByRole("button", { name: /search/i }));

      expect(screen.queryByRole("button", { name: /sort/i })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: /add url/i })).not.toBeInTheDocument();
    });
  });

  describe("breadcrumb variant", () => {
    it("should render breadcrumb segments", () => {
      render(
        <TopBar
          variant="breadcrumb"
          breadcrumbs={[
            { label: "Human AI Futures", href: "/projects/proj-1" },
            { label: "Ethics & Regulation", href: "/projects/proj-1/communities/comm-1" },
          ]}
          onSearchChange={() => {}}
        />
      );

      expect(screen.getByText("Human AI Futures")).toBeInTheDocument();
      expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
    });

    it("should render breadcrumb links as clickable", () => {
      render(
        <TopBar
          variant="breadcrumb"
          breadcrumbs={[
            { label: "Human AI Futures", href: "/projects/proj-1" },
            { label: "Ethics & Regulation", href: "/projects/proj-1/communities/comm-1" },
          ]}
          onSearchChange={() => {}}
        />
      );

      const link = screen.getByRole("link", { name: "Human AI Futures" });
      expect(link).toHaveAttribute("href", "/projects/proj-1");
    });

    it("should render breadcrumb icons when provided", () => {
      const { container } = render(
        <TopBar
          variant="breadcrumb"
          breadcrumbs={[
            { label: "Human AI Futures", href: "/projects/proj-1", icon: FolderOpen },
            { label: "LLMs", href: "/communities/comm-1", icon: Layers },
          ]}
          onSearchChange={() => {}}
        />
      );

      const svgs = container.querySelectorAll("nav svg");
      expect(svgs.length).toBeGreaterThanOrEqual(2);
    });

    it("should render breadcrumbs without href as non-link text", () => {
      render(
        <TopBar
          variant="breadcrumb"
          breadcrumbs={[
            { label: "Human AI Futures", href: "/projects/proj-1" },
            { label: "Ethics & Regulation" },
          ]}
          onSearchChange={() => {}}
        />
      );

      const lastCrumb = screen.getByText("Ethics & Regulation");
      expect(lastCrumb.tagName).not.toBe("A");
    });

    it("should truncate long breadcrumb labels with ellipsis", () => {
      const longLabel =
        "Physical Intelligence Introduces π0: A General-Purpose Robot Foundation Model for Physical Tasks";

      render(
        <TopBar
          variant="breadcrumb"
          breadcrumbs={[
            { label: "Project", href: "/projects/proj-1" },
            { label: longLabel },
          ]}
          onSearchChange={() => {}}
        />
      );

      expect(screen.queryByText(longLabel)).not.toBeInTheDocument();
      expect(screen.getByText(/Physical Intelligence/)).toBeInTheDocument();
      expect(screen.getByText(/…$/)).toBeInTheDocument();
    });

    it("should show full label in title attribute when truncated", () => {
      const longLabel =
        "Physical Intelligence Introduces π0: A General-Purpose Robot Foundation Model for Physical Tasks";

      render(
        <TopBar
          variant="breadcrumb"
          breadcrumbs={[
            { label: "Project", href: "/projects/proj-1" },
            { label: longLabel },
          ]}
          onSearchChange={() => {}}
        />
      );

      const truncatedElement = screen.getByText(/Physical Intelligence/);
      expect(truncatedElement.closest("[title]")).toHaveAttribute("title", longLabel);
    });

    it("should not truncate short breadcrumb labels", () => {
      render(
        <TopBar
          variant="breadcrumb"
          breadcrumbs={[
            { label: "Human AI Futures", href: "/projects/proj-1" },
            { label: "Ethics & Regulation" },
          ]}
          onSearchChange={() => {}}
        />
      );

      expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
      const element = screen.getByText("Ethics & Regulation");
      expect(element.closest("[title]")).toBeNull();
    });
  });

  describe("detect communities button", () => {
    it("should render detect communities button when onDetectCommunities is provided", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
          onDetectCommunities={() => {}}
        />
      );

      expect(
        screen.getByRole("button", { name: /detect communities/i })
      ).toBeInTheDocument();
    });

    it("should not render detect communities button when onDetectCommunities is not provided", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
        />
      );

      expect(
        screen.queryByRole("button", { name: /detect communities/i })
      ).not.toBeInTheDocument();
    });

    it("should call onDetectCommunities when clicked", async () => {
      const user = userEvent.setup();
      const onDetectCommunities = vi.fn();

      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
          onDetectCommunities={onDetectCommunities}
        />
      );

      await user.click(
        screen.getByRole("button", { name: /detect communities/i })
      );
      expect(onDetectCommunities).toHaveBeenCalledOnce();
    });

    it("should show loading state when isDetecting is true", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
          onDetectCommunities={() => {}}
          isDetecting={true}
        />
      );

      const button = screen.getByRole("button", { name: /detect communities/i });
      expect(button).toBeDisabled();
    });
  });

  describe("theme toggle and logo", () => {
    it("should render a toggle theme button", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
        />
      );

      expect(
        screen.getByRole("button", { name: /toggle theme/i })
      ).toBeInTheDocument();
    });

    it("should render the Forage logo", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
        />
      );

      expect(screen.getByTestId("forage-logo")).toBeInTheDocument();
    });

    it("should show the Forage logo in search mode", async () => {
      const user = userEvent.setup();

      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
        />
      );

      await user.click(screen.getByRole("button", { name: /search/i }));

      expect(screen.getByTestId("forage-logo")).toBeInTheDocument();
    });

    it("should show the toggle theme button in search mode", async () => {
      const user = userEvent.setup();

      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
        />
      );

      await user.click(screen.getByRole("button", { name: /search/i }));

      expect(
        screen.getByRole("button", { name: /toggle theme/i })
      ).toBeInTheDocument();
    });
  });
});
