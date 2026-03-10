import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { TopBar } from "./top-bar";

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

    it("should render the search input", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={() => {}}
        />
      );

      expect(screen.getByPlaceholderText("Search signals...")).toBeInTheDocument();
    });

    it("should call onSearchChange when typing in search", async () => {
      const user = userEvent.setup();
      const onSearchChange = vi.fn();

      render(
        <TopBar
          variant="project-feed"
          projectName="Human AI Futures"
          onSearchChange={onSearchChange}
        />
      );

      const searchInput = screen.getByPlaceholderText("Search signals...");
      await user.type(searchInput, "AI");

      expect(onSearchChange).toHaveBeenCalled();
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

  describe("sort dropdown", () => {
    it("should render a sort dropdown when sortOptions are provided", () => {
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

      expect(screen.getByRole("combobox", { name: /sort/i })).toBeInTheDocument();
    });

    it("should not render a sort dropdown when sortOptions are not provided", () => {
      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
        />
      );

      expect(screen.queryByRole("combobox", { name: /sort/i })).not.toBeInTheDocument();
    });

    it("should call onSortChange when a sort option is selected", async () => {
      const user = userEvent.setup();
      const onSortChange = vi.fn();

      render(
        <TopBar
          variant="project-feed"
          projectName="Test"
          onSearchChange={() => {}}
          sortOptions={[
            { value: "name", label: "Name (A-Z)" },
            { value: "signals", label: "Signal count" },
          ]}
          onSortChange={onSortChange}
        />
      );

      await user.selectOptions(
        screen.getByRole("combobox", { name: /sort/i }),
        "name"
      );

      expect(onSortChange).toHaveBeenCalledWith("name");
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
  });
});
