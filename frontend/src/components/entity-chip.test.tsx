import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { EntityChip } from "./entity-chip";
import { getMockEntity } from "@/mocks/fixtures/entities";

describe("EntityChip", () => {
  it("should render the entity name", () => {
    const entity = getMockEntity({ name: "OpenAI" });

    render(<EntityChip entity={entity} onClick={() => {}} />);

    expect(screen.getByText("OpenAI")).toBeInTheDocument();
  });

  it("should render the entity type abbreviation", () => {
    const entity = getMockEntity({ type: "ORGANIZATION" });

    render(<EntityChip entity={entity} onClick={() => {}} />);

    expect(screen.getByText("ORG")).toBeInTheDocument();
  });

  it("should render PERSON type abbreviation", () => {
    const entity = getMockEntity({ type: "PERSON" });

    render(<EntityChip entity={entity} onClick={() => {}} />);

    expect(screen.getByText("PER")).toBeInTheDocument();
  });

  it("should render TECHNOLOGY type abbreviation", () => {
    const entity = getMockEntity({ type: "TECHNOLOGY" });

    render(<EntityChip entity={entity} onClick={() => {}} />);

    expect(screen.getByText("TECH")).toBeInTheDocument();
  });

  it("should render PRODUCT type abbreviation", () => {
    const entity = getMockEntity({ type: "PRODUCT" });

    render(<EntityChip entity={entity} onClick={() => {}} />);

    expect(screen.getByText("PROD")).toBeInTheDocument();
  });

  it("should call onClick when clicked", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const entity = getMockEntity({ id: "ent-openai" });

    render(<EntityChip entity={entity} onClick={onClick} />);

    await user.click(screen.getByRole("button"));
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("should apply color based on entity type", () => {
    const entity = getMockEntity({ type: "ORGANIZATION" });

    render(<EntityChip entity={entity} onClick={() => {}} />);

    const chip = screen.getByRole("button");
    expect(chip.className).toContain("purple");
  });

  it("should apply blue color for PERSON type", () => {
    const entity = getMockEntity({ type: "PERSON" });

    render(<EntityChip entity={entity} onClick={() => {}} />);

    const chip = screen.getByRole("button");
    expect(chip.className).toContain("blue");
  });

  it("should render an icon for the entity type", () => {
    const entity = getMockEntity({ type: "TECHNOLOGY" });

    const { container } = render(
      <EntityChip entity={entity} onClick={() => {}} />
    );

    expect(container.querySelector("button svg")).toBeInTheDocument();
  });
});
