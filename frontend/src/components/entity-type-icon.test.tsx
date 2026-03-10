import { render } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { EntityTypeIcon } from "./entity-type-icon";
import type { EntityType } from "@/schemas";

const ALL_ENTITY_TYPES: EntityType[] = [
  "PERSON",
  "ORGANIZATION",
  "PRODUCT",
  "TECHNOLOGY",
  "CONCEPT",
  "LOCATION",
  "EVENT",
  "PUBLICATION",
  "ORGANISM",
  "DISEASE",
  "MATERIAL",
];

describe("EntityTypeIcon", () => {
  it("should render an SVG icon for every entity type", () => {
    for (const type of ALL_ENTITY_TYPES) {
      const { container } = render(<EntityTypeIcon type={type} />);
      expect(container.querySelector("svg")).toBeInTheDocument();
    }
  });

  it("should apply a custom className", () => {
    const { container } = render(
      <EntityTypeIcon type="PERSON" className="h-3 w-3" />
    );
    expect(container.querySelector("svg")).toHaveClass("h-3", "w-3");
  });
});
