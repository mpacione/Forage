import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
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

  it("should render a search input", () => {
    render(<SignalMasonry {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByPlaceholderText("Search signals...")).toBeInTheDocument();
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
});
