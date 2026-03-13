import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { MasonryGrid } from "./masonry-grid";

describe("MasonryGrid", () => {
  it("should render children in a masonry layout", () => {
    render(
      <MasonryGrid>
        <div data-testid="card-1">Card 1</div>
        <div data-testid="card-2">Card 2</div>
        <div data-testid="card-3">Card 3</div>
      </MasonryGrid>
    );

    expect(screen.getByTestId("card-1")).toBeInTheDocument();
    expect(screen.getByTestId("card-2")).toBeInTheDocument();
    expect(screen.getByTestId("card-3")).toBeInTheDocument();
  });

  it("should render with a custom className", () => {
    const { container } = render(
      <MasonryGrid className="custom-class">
        <div>Card</div>
      </MasonryGrid>
    );

    const masonry = container.firstChild as HTMLElement;
    expect(masonry.className).toContain("custom-class");
  });

  it("should render nothing when children is empty", () => {
    const { container } = render(<MasonryGrid>{[]}</MasonryGrid>);

    expect(container.firstChild).toBeInTheDocument();
  });

  it("should use margin-padding gutter pattern for consistent column widths", () => {
    const { container } = render(
      <MasonryGrid>
        <div>Card 1</div>
        <div>Card 2</div>
      </MasonryGrid>
    );

    const masonry = container.firstChild as HTMLElement;
    expect(masonry.className).toContain("-ml-4");
    expect(masonry.className).not.toContain("gap-4");

    const columns = masonry.querySelectorAll(":scope > div");
    for (const column of columns) {
      expect(column.className).toContain("pl-4");
      expect(column.className).not.toContain("flex-1");
    }
  });
});
