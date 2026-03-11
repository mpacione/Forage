import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";

describe("MswProvider", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("should render children immediately when mocks are disabled", async () => {
    vi.stubEnv("NODE_ENV", "development");
    vi.stubEnv("NEXT_PUBLIC_USE_MOCKS", "false");

    const { MswProvider } = await import("./msw-provider");

    render(<MswProvider>Hello World</MswProvider>);

    expect(screen.getByText("Hello World")).toBeInTheDocument();
  });

  it("should render children immediately when NEXT_PUBLIC_USE_MOCKS is not set", async () => {
    vi.stubEnv("NODE_ENV", "development");
    delete process.env.NEXT_PUBLIC_USE_MOCKS;

    const { MswProvider } = await import("./msw-provider");

    render(<MswProvider>Hello World</MswProvider>);

    expect(screen.getByText("Hello World")).toBeInTheDocument();
  });

  it("should render children immediately in production", async () => {
    vi.stubEnv("NODE_ENV", "production");

    const { MswProvider } = await import("./msw-provider");

    render(<MswProvider>Hello World</MswProvider>);

    expect(screen.getByText("Hello World")).toBeInTheDocument();
  });
});
