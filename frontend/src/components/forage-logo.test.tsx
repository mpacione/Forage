import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { ForageLogo } from "./forage-logo";

describe("ForageLogo", () => {
  it("should render the Forage logo", () => {
    render(<ForageLogo />);

    expect(screen.getByTestId("forage-logo")).toBeInTheDocument();
  });

  it("should render as an SVG element", () => {
    render(<ForageLogo />);

    const logo = screen.getByTestId("forage-logo");
    expect(logo.tagName).toBe("svg");
  });
});
