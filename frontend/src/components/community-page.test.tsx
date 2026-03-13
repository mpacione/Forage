import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { http, HttpResponse } from "msw";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import { getMockCommunityDetailResponse } from "@/mocks/fixtures/projects";
import { CommunityPage } from "./community-page";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("CommunityPage", () => {
  const defaultProps = {
    projectId: "proj-human-ai",
    projectName: "Human AI Futures",
    communityId: "comm-ethics",
    onSignalClick: vi.fn(),
    onSubCommunityClick: vi.fn(),
    onBack: vi.fn(),
  };

  it("should render skeleton while loading", () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByTestId("community-page-skeleton")).toBeInTheDocument();
  });

  it("should render the community name as a heading after loading", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Ethics & Regulation" })
      ).toBeInTheDocument();
    });
  });

  it("should render the community description", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByTestId("community-content-left")
      ).toBeInTheDocument();
    });

    const leftColumn = screen.getByTestId("community-content-left");
    expect(leftColumn.textContent).toContain("Exploring the ethical frameworks");
  });

  it("should render findings section with header and items", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Findings")).toBeInTheDocument();
    });

    expect(
      screen.getByText(/Regulatory frameworks are converging/)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Industry self-regulation efforts/)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Academic research on AI safety/)
    ).toBeInTheDocument();
  });

  it("should render breadcrumb with project name", () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByText("Human AI Futures")).toBeInTheDocument();
  });

  it("should render a back button and call onBack when clicked", async () => {
    const onBack = vi.fn();
    const user = userEvent.setup();

    render(<CommunityPage {...defaultProps} onBack={onBack} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Ethics & Regulation" })
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /go back/i }));
    expect(onBack).toHaveBeenCalledOnce();
  });

  it("should render hero image when provided", async () => {
    server.use(
      http.get(`${API_BASE}/communities/:communityId`, () => {
        return HttpResponse.json(
          getMockCommunityDetailResponse({
            hero_image: "/data/hero-images/community-001.png",
          })
        );
      })
    );

    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Ethics & Regulation" })
      ).toBeInTheDocument();
    });

    const img = document.querySelector("img");
    expect(img).toBeInTheDocument();
    expect(img).toHaveAttribute("src", "/data/hero-images/community-001.png");
  });

  it("should render dominant topics as badges", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("ai_regulation")).toBeInTheDocument();
    });

    expect(screen.getByText("ethics")).toBeInTheDocument();
    expect(screen.getByText("policy")).toBeInTheDocument();
    expect(screen.getByText("governance")).toBeInTheDocument();
  });

  it("should render signal and entity counts", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText(/121 signals/i)).toBeInTheDocument();
    });

    expect(screen.getByText(/47 entities/i)).toBeInTheDocument();
  });

  it("should render community health scores", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Cohesion")).toBeInTheDocument();
    });

    expect(screen.getByText("Modularity")).toBeInTheDocument();
    expect(screen.getByText("Stability")).toBeInTheDocument();
    expect(screen.getByText("85%")).toBeInTheDocument();
    expect(screen.getByText("72%")).toBeInTheDocument();
    expect(screen.getByText("64%")).toBeInTheDocument();
  });

  it("should render activity trend", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Activity")).toBeInTheDocument();
    });

    const rightColumn = screen.getByTestId("community-content-right");
    expect(rightColumn.textContent).toContain("increasing");
  });

  it("should render dominant entity types", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("ORGANIZATION")).toBeInTheDocument();
    });

    expect(screen.getByText("PERSON")).toBeInTheDocument();
    expect(screen.getByText("TECHNOLOGY")).toBeInTheDocument();
  });

  it("should render dominant relationship types", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("REGULATES")).toBeInTheDocument();
    });

    expect(screen.getByText("CREATED_BY")).toBeInTheDocument();
    expect(screen.getByText("COMPETES_WITH")).toBeInTheDocument();
  });

  it("should render source domains", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText(/techcrunch\.com/)).toBeInTheDocument();
    });

    expect(screen.getByText(/wired\.com/)).toBeInTheDocument();
  });

  it("should render sub-communities when present", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Sub-Communities")).toBeInTheDocument();
    });

    expect(screen.getByText("EU AI Act")).toBeInTheDocument();
    expect(screen.getByText("Bias & Fairness")).toBeInTheDocument();
    expect(screen.getByText("Safety & Alignment")).toBeInTheDocument();
  });

  it("should call onSubCommunityClick when a sub-community is clicked", async () => {
    const onSubCommunityClick = vi.fn();
    const user = userEvent.setup();

    render(
      <CommunityPage {...defaultProps} onSubCommunityClick={onSubCommunityClick} />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("EU AI Act")).toBeInTheDocument();
    });

    const euAiActCard = screen.getByText("EU AI Act").closest("button");
    expect(euAiActCard).toBeInTheDocument();
    await user.click(euAiActCard!);
    expect(onSubCommunityClick).toHaveBeenCalledWith("comm-eu-ai-act");
  });

  it("should not render sub-communities section when empty", async () => {
    server.use(
      http.get(`${API_BASE}/communities/:communityId`, () => {
        return HttpResponse.json(
          getMockCommunityDetailResponse({ sub_communities: [] })
        );
      })
    );

    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Ethics & Regulation" })
      ).toBeInTheDocument();
    });

    expect(screen.queryByText("Sub-Communities")).not.toBeInTheDocument();
  });

  it("should render signal cards", async () => {
    render(<CommunityPage {...defaultProps} />, {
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
      <CommunityPage {...defaultProps} onSignalClick={onSignalClick} />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    const signalCard = screen.getByText("The Future of AI Regulation in Europe").closest("button");
    expect(signalCard).toBeInTheDocument();
    await user.click(signalCard!);
    expect(onSignalClick).toHaveBeenCalledWith("sig-001");
  });

  it("should place findings in the left column and entity types in the right column", async () => {
    render(<CommunityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Findings")).toBeInTheDocument();
    });

    const leftColumn = screen.getByTestId("community-content-left");
    const rightColumn = screen.getByTestId("community-content-right");

    expect(leftColumn.textContent).toContain("Findings");
    expect(leftColumn.textContent).toContain("Regulatory frameworks");
    expect(rightColumn.textContent).toContain("ORGANIZATION");
    expect(rightColumn.textContent).toContain("Cohesion");
  });
});
