import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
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
      expect(screen.getByText(/mentioned in 47 signals/i)).toBeInTheDocument();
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
});
