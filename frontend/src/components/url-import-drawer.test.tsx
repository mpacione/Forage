import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import { UrlImportDrawer } from "./url-import-drawer";

const API_BASE = "http://localhost:8000";

beforeAll(() => {
  process.env.NEXT_PUBLIC_API_URL = API_BASE;
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => server.resetHandlers());

afterAll(() => server.close());

describe("UrlImportDrawer", () => {
  const defaultProps = {
    isOpen: true,
    onClose: vi.fn(),
  };

  it("should render a URL input field when open", () => {
    render(<UrlImportDrawer {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByPlaceholderText(/paste a url/i)).toBeInTheDocument();
  });

  it("should not render when closed", () => {
    const { container } = render(
      <UrlImportDrawer isOpen={false} onClose={() => {}} />,
      { wrapper: createQueryWrapper() }
    );

    expect(container.querySelector("[data-testid='url-import-drawer']")).not.toBeInTheDocument();
  });

  it("should render a submit button", () => {
    render(<UrlImportDrawer {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByRole("button", { name: /add signal/i })).toBeInTheDocument();
  });

  it("should show validation error for invalid URL", async () => {
    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "not-a-url");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    expect(screen.getByText(/must start with http/i)).toBeInTheDocument();
  });

  it("should submit a valid URL and show it in the queue", async () => {
    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/article");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(screen.getByText("Queued")).toBeInTheDocument();
    });
  });

  it("should call onClose when close button is clicked", async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();

    render(<UrlImportDrawer isOpen={true} onClose={onClose} />, {
      wrapper: createQueryWrapper(),
    });

    await user.click(screen.getByRole("button", { name: /close/i }));
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("should clear the input after successful submission", async () => {
    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/article");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(screen.getByText("Queued")).toBeInTheDocument();
    });

    expect(input).toHaveValue("");
  });

  it("should show error message when API returns duplicate URL", async () => {
    server.use(
      http.post(`${API_BASE}/signals`, () => {
        return HttpResponse.json(
          {
            error: {
              code: "DUPLICATE_URL",
              message: "This URL has already been submitted",
              existing_signal_id: "sig-existing",
            },
          },
          { status: 409 }
        );
      })
    );

    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/duplicate");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/already been submitted/i)
      ).toBeInTheDocument();
    });
  });

  it("should show error message when API returns a server error", async () => {
    server.use(
      http.post(`${API_BASE}/signals`, () => {
        return HttpResponse.json(
          {
            error: {
              code: "INTERNAL_ERROR",
              message: "Something went wrong on the server",
            },
          },
          { status: 500 }
        );
      })
    );

    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/article");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/something went wrong/i)
      ).toBeInTheDocument();
    });
  });

  it("should show submitted URL in queue as Queued after successful submission", async () => {
    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/article");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(screen.getByText(/example\.com/)).toBeInTheDocument();
    });

    expect(screen.getByText("Queued")).toBeInTheDocument();
  });

  it("should show submitted URL in queue as Failed after server error", async () => {
    server.use(
      http.post(`${API_BASE}/signals`, () => {
        return HttpResponse.json(
          {
            error: {
              code: "INTERNAL_ERROR",
              message: "Something went wrong on the server",
            },
          },
          { status: 500 }
        );
      })
    );

    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/broken");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(screen.getByText(/example\.com/)).toBeInTheDocument();
    });

    expect(screen.getByText("Failed")).toBeInTheDocument();
  });

  it("should accumulate multiple submitted URLs in the queue", async () => {
    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/first");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(screen.getByText(/first/)).toBeInTheDocument();
    });

    await user.type(input, "https://example.com/second");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(screen.getByText(/second/)).toBeInTheDocument();
    });

    expect(screen.getAllByText("Queued")).toHaveLength(2);
  });
});
