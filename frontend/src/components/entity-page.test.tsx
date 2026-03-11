import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { http, HttpResponse } from "msw";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import { getMockEntity, getMockEntityDetailResponse } from "@/mocks/fixtures/entities";
import { EntityPage } from "./entity-page";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("EntityPage", () => {
  const defaultProps = {
    projectId: "proj-001",
    projectName: "Test Project",
    entityId: "ent-openai",
    onEntityClick: vi.fn(),
    onSignalClick: vi.fn(),
  };

  it("should render skeleton while loading", () => {
    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByTestId("entity-page-skeleton")).toBeInTheDocument();
  });

  it("should render the entity name after loading", async () => {
    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "OpenAI" })).toBeInTheDocument();
    });
  });

  it("should render the entity type badge", async () => {
    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("ORGANIZATION")).toBeInTheDocument();
    });
  });

  it("should render the mention count", async () => {
    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText(/mentioned in 2 signals/i)).toBeInTheDocument();
    });
  });

  it("should render connected entities grouped by relationship type", async () => {
    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("CREATED")).toBeInTheDocument();
    });

    expect(screen.getByText("GPT-4")).toBeInTheDocument();
    expect(screen.getByText("COMPETES_WITH")).toBeInTheDocument();
    expect(screen.getByText("Google")).toBeInTheDocument();
  });

  it("should call onEntityClick when a connected entity chip is clicked", async () => {
    const onEntityClick = vi.fn();
    const user = userEvent.setup();

    render(
      <EntityPage {...defaultProps} onEntityClick={onEntityClick} />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("GPT-4")).toBeInTheDocument();
    });

    await user.click(screen.getByText("GPT-4"));
    expect(onEntityClick).toHaveBeenCalledWith("ent-gpt4");
  });

  it("should render breadcrumb navigation with project name", async () => {
    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByText("Test Project")).toBeInTheDocument();
  });

  it("should render signal cards mentioning this entity", async () => {
    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });
  });

  it("should render a sort button with newest and oldest options", async () => {
    const user = userEvent.setup();

    render(<EntityPage {...defaultProps} />, {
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

    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /search/i }));
    await user.type(screen.getByPlaceholderText("Search signals..."), "GPT-5");

    expect(screen.getByText("OpenAI Releases GPT-5")).toBeInTheDocument();
    expect(
      screen.queryByText("The Future of AI Regulation in Europe")
    ).not.toBeInTheDocument();
  });

  it("should show empty state when entity has no connected entities", async () => {
    const API_BASE = process.env.NEXT_PUBLIC_API_URL;

    server.use(
      http.get(`${API_BASE}/entities/:entityId`, () => {
        return HttpResponse.json(
          getMockEntityDetailResponse({
            entity: getMockEntity({ id: "ent-lonely", name: "Lonely Entity" }),
            connected_entities: [],
          })
        );
      })
    );

    render(
      <EntityPage {...defaultProps} entityId="ent-lonely" />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByText(/no connected entities found/i)
      ).toBeInTheDocument();
    });
  });

  it("should render a back button next to the entity heading", async () => {
    render(<EntityPage {...defaultProps} onBack={() => {}} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "OpenAI" })).toBeInTheDocument();
    });

    expect(
      screen.getByRole("button", { name: /go back/i })
    ).toBeInTheDocument();
  });

  it("should call onBack when back button is clicked", async () => {
    const onBack = vi.fn();
    const user = userEvent.setup();

    render(<EntityPage {...defaultProps} onBack={onBack} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "OpenAI" })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /go back/i }));
    expect(onBack).toHaveBeenCalledOnce();
  });

  it("should render community in breadcrumb when communityName and communityHref are provided", async () => {
    render(
      <EntityPage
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

  it("should not render community in breadcrumb when communityName is not provided", async () => {
    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.queryByRole("link", { name: "LLMs" })).not.toBeInTheDocument();
  });

  it("should not render a back button when onBack is not provided", async () => {
    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "OpenAI" })).toBeInTheDocument();
    });

    expect(
      screen.queryByRole("button", { name: /go back/i })
    ).not.toBeInTheDocument();
  });

  it("should show empty state when entity has no signals", async () => {
    const API_BASE = process.env.NEXT_PUBLIC_API_URL;

    server.use(
      http.get(`${API_BASE}/signals/by-entity/:entityId`, () => {
        return HttpResponse.json({
          results: [],
          total: 0,
          limit: 20,
          offset: 0,
        });
      })
    );

    render(<EntityPage {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText(/no signals mention this entity yet/i)
      ).toBeInTheDocument();
    });
  });
});
