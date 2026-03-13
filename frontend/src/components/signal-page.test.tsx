import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { http, HttpResponse } from "msw";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import { getMockSignalDetailResponse } from "@/mocks/fixtures/signals";
import { SignalPage } from "./signal-page";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("SignalPage", () => {
  const defaultProps = {
    projectId: "proj-001",
    projectName: "Test Project",
    signalId: "sig-001",
    onEntityClick: vi.fn(),
    onRelatedSignalClick: vi.fn(),
    onBack: vi.fn(),
  };

  it("should render skeleton while loading", () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByTestId("signal-page-skeleton")).toBeInTheDocument();
  });

  it("should render the signal title after loading", async () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "The Future of AI Regulation in Europe" })
      ).toBeInTheDocument();
    });
  });

  it("should render signal metadata: domain, date, author", async () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText(/techcrunch\.com/)).toBeInTheDocument();
    });
  });

  it("should render the signal description", async () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText(/European Union.s AI Act represents/)
      ).toBeInTheDocument();
    });
  });

  it("should render the implications section", async () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Implications")).toBeInTheDocument();
    });
  });

  it("should render entities as chips", async () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("European Union")).toBeInTheDocument();
    });

    expect(screen.getByText("OpenAI")).toBeInTheDocument();
  });

  it("should call onEntityClick when an entity chip is clicked", async () => {
    const onEntityClick = vi.fn();
    const user = userEvent.setup();

    render(
      <SignalPage {...defaultProps} onEntityClick={onEntityClick} />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("OpenAI")).toBeInTheDocument();
    });

    await user.click(screen.getByText("OpenAI"));
    expect(onEntityClick).toHaveBeenCalledWith("ent-openai");
  });

  it("should render the hero image when available", async () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "The Future of AI Regulation in Europe" })
      ).toBeInTheDocument();
    });

    const img = document.querySelector("img");
    expect(img).toBeInTheDocument();
  });

  it("should render related signals section when present", async () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Related Signals")).toBeInTheDocument();
    });

    expect(screen.getByText("OpenAI Releases GPT-5")).toBeInTheDocument();
    expect(screen.getByText("Quantum Computing Breakthrough at Google")).toBeInTheDocument();
  });

  it("should call onRelatedSignalClick when a related signal card is clicked", async () => {
    const onRelatedSignalClick = vi.fn();
    const user = userEvent.setup();

    render(
      <SignalPage {...defaultProps} onRelatedSignalClick={onRelatedSignalClick} />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("OpenAI Releases GPT-5")).toBeInTheDocument();
    });

    await user.click(screen.getByText("OpenAI Releases GPT-5"));
    expect(onRelatedSignalClick).toHaveBeenCalledWith("sig-002");
  });

  it("should not render related signals section when there are none", async () => {
    server.use(
      http.get(`${API_BASE}/signals/:signalId/related`, () => {
        return HttpResponse.json({ results: [] });
      }),
      http.get(`${API_BASE}/signals/:signalId`, () => {
        return HttpResponse.json(
          getMockSignalDetailResponse({
            signal_id: "sig-no-rel",
            entity_ids: [],
          })
        );
      })
    );

    render(
      <SignalPage {...defaultProps} signalId="sig-no-rel" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "The Future of AI Regulation in Europe" })
      ).toBeInTheDocument();
    });

    expect(screen.queryByText("Related Signals")).not.toBeInTheDocument();
  });

  it("should render a back button", async () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "The Future of AI Regulation in Europe" })
      ).toBeInTheDocument();
    });

    expect(
      screen.getByRole("button", { name: /go back/i })
    ).toBeInTheDocument();
  });

  it("should call onBack when back button is clicked", async () => {
    const onBack = vi.fn();
    const user = userEvent.setup();

    render(
      <SignalPage {...defaultProps} onBack={onBack} />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "The Future of AI Regulation in Europe" })
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /go back/i }));
    expect(onBack).toHaveBeenCalledOnce();
  });

  it("should render breadcrumb navigation with project name", () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByText("Test Project")).toBeInTheDocument();
  });

  it("should render community in breadcrumb when provided", () => {
    render(
      <SignalPage
        {...defaultProps}
        communityName="LLMs"
        communityHref="/projects/proj-001/communities/comm-llm"
      />,
      { wrapper: createQueryWrapper() }
    );

    const communityLink = screen.getByRole("link", { name: "LLMs" });
    expect(communityLink).toBeInTheDocument();
    expect(communityLink).toHaveAttribute(
      "href",
      "/projects/proj-001/communities/comm-llm"
    );
  });

  it("should render topics when present", async () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("artificial_intelligence")).toBeInTheDocument();
    });

    expect(screen.getByText("regulation")).toBeInTheDocument();
  });

  it("should place description in the left column and entities in the right column", async () => {
    render(<SignalPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("European Union")).toBeInTheDocument();
    });

    const leftColumn = screen.getByTestId("signal-content-left");
    const rightColumn = screen.getByTestId("signal-content-right");

    expect(leftColumn.textContent).toContain("Implications");
    expect(rightColumn.textContent).toContain("Entities");
    expect(rightColumn.textContent).toContain("European Union");
  });
});
