import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { createQueryWrapper } from "@/lib/test-utils";
import Home from "./page";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
}));

describe("Home page", () => {
  it("renders loading state", () => {
    render(<Home />, { wrapper: createQueryWrapper() });

    expect(screen.getByText("Loading...")).toBeInTheDocument();
  });
});
