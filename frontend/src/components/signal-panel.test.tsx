import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeAll, afterAll, afterEach } from "vitest";
import { http, HttpResponse } from "msw";
import { server } from "@/mocks/server";
import { createQueryWrapper } from "@/lib/test-utils";
import { getMockEntity, getMockEntityDetailResponse } from "@/mocks/fixtures/entities";
import { getMockSignalDetailResponse } from "@/mocks/fixtures/signals";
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

  it("should render a signal label with icon in the panel header", () => {
    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    expect(screen.getByText("Signal")).toBeInTheDocument();
  });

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

  it("should render relationships grouped by source entity", async () => {
    const API_BASE = process.env.NEXT_PUBLIC_API_URL;

    server.use(
      http.get(`${API_BASE}/entities/:entityId`, ({ params }) => {
        const entityId = params.entityId as string;

        if (entityId === "ent-openai") {
          return HttpResponse.json(
            getMockEntityDetailResponse({
              entity: getMockEntity({ id: "ent-openai", name: "OpenAI" }),
              connected_entities: [
                {
                  relationship_type: "REGULATED_BY",
                  entities: [
                    getMockEntity({
                      id: "ent-eu",
                      name: "European Union",
                      type: "ORGANIZATION",
                    }),
                  ],
                },
              ],
            })
          );
        }

        return HttpResponse.json(
          getMockEntityDetailResponse({
            entity: getMockEntity({ id: entityId, name: "European Union" }),
            connected_entities: [],
          })
        );
      })
    );

    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Relationships")).toBeInTheDocument();
    });

    const section = screen.getByTestId("relationships-section");
    const entityGroup = within(section).getByTestId("entity-group-ent-openai");
    expect(within(entityGroup).getByText("OpenAI")).toBeInTheDocument();
    expect(within(entityGroup).getByText("REGULATED_BY")).toBeInTheDocument();
    expect(within(entityGroup).getByText("European Union")).toBeInTheDocument();
  });

  it("should call onEntityClick when clicking a target entity in a relationship group", async () => {
    const API_BASE = process.env.NEXT_PUBLIC_API_URL;
    const onEntityClick = vi.fn();
    const user = userEvent.setup();

    server.use(
      http.get(`${API_BASE}/entities/:entityId`, ({ params }) => {
        const entityId = params.entityId as string;

        if (entityId === "ent-openai") {
          return HttpResponse.json(
            getMockEntityDetailResponse({
              entity: getMockEntity({ id: "ent-openai", name: "OpenAI" }),
              connected_entities: [
                {
                  relationship_type: "REGULATED_BY",
                  entities: [
                    getMockEntity({
                      id: "ent-eu",
                      name: "European Union",
                      type: "ORGANIZATION",
                    }),
                  ],
                },
              ],
            })
          );
        }

        return HttpResponse.json(
          getMockEntityDetailResponse({
            entity: getMockEntity({ id: entityId, name: "European Union" }),
            connected_entities: [],
          })
        );
      })
    );

    render(
      <SignalPanel {...defaultProps} onEntityClick={onEntityClick} />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByText("Relationships")).toBeInTheDocument();
    });

    const entityGroup = screen.getByTestId("entity-group-ent-openai");
    await user.click(within(entityGroup).getByText("European Union"));

    expect(onEntityClick).toHaveBeenCalledWith("ent-eu");
  });

  it("should deduplicate bidirectional relationships", async () => {
    const API_BASE = process.env.NEXT_PUBLIC_API_URL;

    server.use(
      http.get(`${API_BASE}/entities/:entityId`, ({ params }) => {
        const entityId = params.entityId as string;

        if (entityId === "ent-openai") {
          return HttpResponse.json(
            getMockEntityDetailResponse({
              entity: getMockEntity({ id: "ent-openai", name: "OpenAI" }),
              connected_entities: [
                {
                  relationship_type: "PARTNERS_WITH",
                  entities: [
                    getMockEntity({
                      id: "ent-google",
                      name: "Google",
                      type: "ORGANIZATION",
                    }),
                  ],
                },
              ],
            })
          );
        }

        return HttpResponse.json(
          getMockEntityDetailResponse({
            entity: getMockEntity({ id: "ent-google", name: "Google" }),
            connected_entities: [
              {
                relationship_type: "PARTNERS_WITH",
                entities: [
                  getMockEntity({
                    id: "ent-openai",
                    name: "OpenAI",
                    type: "ORGANIZATION",
                  }),
                ],
              },
            ],
          })
        );
      })
    );

    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Relationships")).toBeInTheDocument();
    });

    const section = screen.getByTestId("relationships-section");
    const partnerLabels = within(section).getAllByText("PARTNERS_WITH");
    expect(partnerLabels).toHaveLength(1);
  });

  it("should group multiple relationship types under a single entity", async () => {
    const API_BASE = process.env.NEXT_PUBLIC_API_URL;

    server.use(
      http.get(`${API_BASE}/signals/:signalId`, () => {
        return HttpResponse.json(
          getMockSignalDetailResponse({
            signal_id: "sig-001",
            entity_ids: ["ent-openai", "ent-eu", "ent-google"],
          })
        );
      }),
      http.get(`${API_BASE}/entities/:entityId`, ({ params }) => {
        const entityId = params.entityId as string;

        if (entityId === "ent-openai") {
          return HttpResponse.json(
            getMockEntityDetailResponse({
              entity: getMockEntity({ id: "ent-openai", name: "OpenAI" }),
              connected_entities: [
                {
                  relationship_type: "REGULATED_BY",
                  entities: [
                    getMockEntity({
                      id: "ent-eu",
                      name: "European Union",
                      type: "ORGANIZATION",
                    }),
                  ],
                },
                {
                  relationship_type: "COMPETES_WITH",
                  entities: [
                    getMockEntity({
                      id: "ent-google",
                      name: "Google",
                      type: "ORGANIZATION",
                    }),
                  ],
                },
              ],
            })
          );
        }

        if (entityId === "ent-eu") {
          return HttpResponse.json(
            getMockEntityDetailResponse({
              entity: getMockEntity({ id: "ent-eu", name: "European Union" }),
              connected_entities: [],
            })
          );
        }

        return HttpResponse.json(
          getMockEntityDetailResponse({
            entity: getMockEntity({ id: "ent-google", name: "Google" }),
            connected_entities: [],
          })
        );
      })
    );

    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Relationships")).toBeInTheDocument();
    });

    const entityGroup = screen.getByTestId("entity-group-ent-openai");
    expect(within(entityGroup).getByText("REGULATED_BY")).toBeInTheDocument();
    expect(within(entityGroup).getByText("COMPETES_WITH")).toBeInTheDocument();
    expect(within(entityGroup).getByText("European Union")).toBeInTheDocument();
    expect(within(entityGroup).getByText("Google")).toBeInTheDocument();
  });

  it("should not render relationships section when no entities share connections", async () => {
    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Entities")).toBeInTheDocument();
    });

    expect(screen.queryByText("Relationships")).not.toBeInTheDocument();
  });

  it("should render an open source link button after loading", async () => {
    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    expect(
      screen.getByRole("button", { name: /open source/i })
    ).toBeInTheDocument();
  });

  it("should open source URL in a new tab when open source button is clicked", async () => {
    const user = userEvent.setup();
    const openSpy = vi.spyOn(window, "open").mockImplementation(() => null);

    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /open source/i }));

    expect(openSpy).toHaveBeenCalledWith(
      "https://techcrunch.com/2024/01/15/eu-ai-act",
      "_blank"
    );

    openSpy.mockRestore();
  });

  it("should navigate to next signal on ArrowDown", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();

    render(
      <SignalPanel
        {...defaultProps}
        signalIds={["sig-001", "sig-002", "sig-003"]}
        onNavigate={onNavigate}
      />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    await user.keyboard("{ArrowDown}");
    expect(onNavigate).toHaveBeenCalledWith("sig-002");
  });

  it("should navigate to previous signal on ArrowUp", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();

    render(
      <SignalPanel
        signalId="sig-002"
        onClose={vi.fn()}
        onEntityClick={vi.fn()}
        signalIds={["sig-001", "sig-002", "sig-003"]}
        onNavigate={onNavigate}
      />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByTestId("signal-panel")).toBeInTheDocument();
    });

    await user.keyboard("{ArrowUp}");
    expect(onNavigate).toHaveBeenCalledWith("sig-001");
  });

  it("should not navigate past first signal on ArrowUp", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();

    render(
      <SignalPanel
        {...defaultProps}
        signalIds={["sig-001", "sig-002", "sig-003"]}
        onNavigate={onNavigate}
      />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(
        screen.getByText("The Future of AI Regulation in Europe")
      ).toBeInTheDocument();
    });

    await user.keyboard("{ArrowUp}");
    expect(onNavigate).not.toHaveBeenCalled();
  });

  it("should not navigate past last signal on ArrowDown", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();

    render(
      <SignalPanel
        signalId="sig-003"
        onClose={vi.fn()}
        onEntityClick={vi.fn()}
        signalIds={["sig-001", "sig-002", "sig-003"]}
        onNavigate={onNavigate}
      />,
      { wrapper: createQueryWrapper() }
    );

    await waitFor(() => {
      expect(screen.getByTestId("signal-panel")).toBeInTheDocument();
    });

    await user.keyboard("{ArrowDown}");
    expect(onNavigate).not.toHaveBeenCalled();
  });

  it("should deduplicate entity chips when backend returns duplicate entity IDs", async () => {
    const API_BASE = process.env.NEXT_PUBLIC_API_URL;

    server.use(
      http.get(`${API_BASE}/signals/:signalId`, () => {
        return HttpResponse.json(
          getMockSignalDetailResponse({
            signal_id: "sig-001",
            entity_ids: ["ent-openai", "ent-eu", "ent-openai"],
          })
        );
      })
    );

    render(<SignalPanel {...defaultProps} />, {
      wrapper: createQueryWrapper(),
    });

    await waitFor(() => {
      expect(screen.getByText("Entities")).toBeInTheDocument();
    });

    const entitySection = screen.getByText("Entities").closest("div")!;
    const chips = within(entitySection).getAllByText("OpenAI");
    expect(chips).toHaveLength(1);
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
