import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import { SignalPanel } from "./signal-panel";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("SignalPanel", () => {
  const defaultProps = {
    signalId: "sig-001",
    onClose: vi.fn(),
    onEntityClick: vi.fn(),
  };

  it("should render skeleton while loading", () => {
    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByTestId("signal-panel-skeleton")).toBeInTheDocument();
  });

  it("should render the signal title after loading", async () => {
    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });
  });

  it("should render the source domain and date", async () => {
    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText(/techcrunch\.com/)).toBeInTheDocument();
    });
  });

  it("should render the description", async () => {
    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText(/AI Act represents/i)
      ).toBeInTheDocument();
    });
  });

  it("should render the implications section", async () => {
    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Implications")).toBeInTheDocument();
    });

    expect(
      screen.getByText(/global standard for AI governance/i)
    ).toBeInTheDocument();
  });

  it("should render entity chips for related entities", async () => {
    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Entities")).toBeInTheDocument();
    });

    expect(screen.getByText("OpenAI")).toBeInTheDocument();
  });

  it("should call onClose when close button is clicked", async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();

    render(<SignalPanel {...defaultProps} onClose={onClose} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /close/i }));
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("should call onClose when Escape key is pressed", async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();

    render(<SignalPanel {...defaultProps} onClose={onClose} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("should call onEntityClick when an entity chip is clicked", async () => {
    const onEntityClick = vi.fn();
    const user = userEvent.setup();

    render(
      <SignalPanel {...defaultProps} onEntityClick={onEntityClick} />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("OpenAI")).toBeInTheDocument();
    });

    await user.click(screen.getByText("OpenAI"));
    expect(onEntityClick).toHaveBeenCalledWith("ent-openai");
  });

  it("should call onClose when backdrop is clicked", async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();

    render(<SignalPanel {...defaultProps} onClose={onClose} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    await user.click(screen.getByTestId("signal-panel-backdrop"));
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("should not render when signalId is null", () => {
    const { container } = render(
      <SignalPanel signalId={null} onClose={() => {}} onEntityClick={() => {}} />,
      { wrapper: createQueryWrapper() }
    );

    expect(container.querySelector("[data-testid='signal-panel']")).not.toBeInTheDocument();
  });

  it("should lock body scroll when panel is open", () => {
    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(document.body.style.overflow).toBe("hidden");
  });

  it("should restore body scroll when panel closes", () => {
    const Wrapper = createQueryWrapper();
    const { rerender } = render(
      <Wrapper>
        <SignalPanel {...defaultProps} />
      </Wrapper>
    );

    expect(document.body.style.overflow).toBe("hidden");

    rerender(
      <Wrapper>
        <SignalPanel signalId={null} onClose={() => {}} onEntityClick={() => {}} />
      </Wrapper>
    );

    expect(document.body.style.overflow).toBe("");
  });
});
