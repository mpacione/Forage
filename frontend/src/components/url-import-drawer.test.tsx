import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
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

  it("should show processing status after polling the signal", async () => {
    const signalId = "sig-poll-test";

    server.use(
      http.post(`${API_BASE}/signals`, () => {
        return HttpResponse.json(
          { signal_id: signalId, processing_status: "pending" },
          { status: 201 }
        );
      }),
      http.get(`${API_BASE}/signals/${signalId}`, () => {
        return HttpResponse.json({
          signal_id: signalId,
          processing_status: "extracting",
          card: null,
          entity_ids: null,
        });
      })
    );

    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} projectId="proj-1" />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/article");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(screen.getByText("Extracting…")).toBeInTheDocument();
    });
  });

  it("should show completed status with check icon after signal completes", async () => {
    const signalId = "sig-complete-test";

    server.use(
      http.post(`${API_BASE}/signals`, () => {
        return HttpResponse.json(
          { signal_id: signalId, processing_status: "pending" },
          { status: 201 }
        );
      }),
      http.get(`${API_BASE}/signals/${signalId}`, () => {
        return HttpResponse.json({
          signal_id: signalId,
          processing_status: "completed",
          card: null,
          entity_ids: null,
        });
      })
    );

    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} projectId="proj-1" />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/article");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(screen.getByText("Completed")).toBeInTheDocument();
    });

    expect(screen.getByTestId("status-icon-completed")).toBeInTheDocument();
  });

  it("should show failed status with error icon after signal fails", async () => {
    const signalId = "sig-fail-test";

    server.use(
      http.post(`${API_BASE}/signals`, () => {
        return HttpResponse.json(
          { signal_id: signalId, processing_status: "pending" },
          { status: 201 }
        );
      }),
      http.get(`${API_BASE}/signals/${signalId}`, () => {
        return HttpResponse.json({
          signal_id: signalId,
          processing_status: "failed",
          card: null,
          entity_ids: null,
        });
      })
    );

    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} projectId="proj-1" />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/article");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(screen.getByText("Failed")).toBeInTheDocument();
    });

    expect(screen.getByTestId("status-icon-failed")).toBeInTheDocument();
  });

  it("should show spinner icon for in-progress status", async () => {
    const signalId = "sig-spinner-test";

    server.use(
      http.post(`${API_BASE}/signals`, () => {
        return HttpResponse.json(
          { signal_id: signalId, processing_status: "pending" },
          { status: 201 }
        );
      }),
      http.get(`${API_BASE}/signals/${signalId}`, () => {
        return HttpResponse.json({
          signal_id: signalId,
          processing_status: "structuring",
          card: null,
          entity_ids: null,
        });
      })
    );

    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} projectId="proj-1" />, {
      wrapper: createQueryWrapper(),
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/article");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(screen.getByText("Structuring…")).toBeInTheDocument();
    });

    expect(screen.getByTestId("status-icon-processing")).toBeInTheDocument();
  });

  it("should invalidate project signals when a signal reaches terminal status", async () => {
    const signalId = "sig-invalidate-test";

    server.use(
      http.post(`${API_BASE}/signals`, () => {
        return HttpResponse.json(
          { signal_id: signalId, processing_status: "pending" },
          { status: 201 }
        );
      }),
      http.get(`${API_BASE}/signals/${signalId}`, () => {
        return HttpResponse.json({
          signal_id: signalId,
          processing_status: "completed",
          card: null,
          entity_ids: null,
        });
      })
    );

    const queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0 },
      },
    });

    const invalidateSpy = vi.spyOn(queryClient, "invalidateQueries");

    const Wrapper = ({ children }: { children: React.ReactNode }) => (
      <QueryClientProvider client={queryClient}>
        {children}
      </QueryClientProvider>
    );

    const user = userEvent.setup();

    render(<UrlImportDrawer {...defaultProps} projectId="proj-1" />, {
      wrapper: Wrapper,
    });

    const input = screen.getByPlaceholderText(/paste a url/i);
    await user.type(input, "https://example.com/article");
    await user.click(screen.getByRole("button", { name: /add signal/i }));

    await waitFor(() => {
      expect(invalidateSpy).toHaveBeenCalledWith({
        queryKey: ["project-signals", "proj-1"],
      });
    });
  });
});
