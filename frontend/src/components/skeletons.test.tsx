import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import {
  CommunityCardSkeleton,
  SignalCardSkeleton,
  SignalPanelSkeleton,
  EntityPageSkeleton,
} from "./skeletons";

describe("CommunityCardSkeleton", () => {
  it("should render a skeleton card with thumbnail placeholder", () => {
    render(<CommunityCardSkeleton />);

    expect(screen.getByTestId("community-card-skeleton")).toBeInTheDocument();
  });

  it("should render skeleton pulse elements", () => {
    const { container } = render(<CommunityCardSkeleton />);

    const pulseElements = container.querySelectorAll("[data-slot='skeleton']");
    expect(pulseElements.length).toBeGreaterThanOrEqual(2);
  });
});

describe("SignalCardSkeleton", () => {
  it("should render a skeleton card", () => {
    render(<SignalCardSkeleton />);

    expect(screen.getByTestId("signal-card-skeleton")).toBeInTheDocument();
  });

  it("should render skeleton pulse elements for title and metadata", () => {
    const { container } = render(<SignalCardSkeleton />);

    const pulseElements = container.querySelectorAll("[data-slot='skeleton']");
    expect(pulseElements.length).toBeGreaterThanOrEqual(2);
  });
});

describe("SignalPanelSkeleton", () => {
  it("should render skeleton sections for signal detail", () => {
    render(<SignalPanelSkeleton />);

    expect(screen.getByTestId("signal-panel-skeleton")).toBeInTheDocument();
  });

  it("should render skeleton pulse elements for title, description, and entities", () => {
    const { container } = render(<SignalPanelSkeleton />);

    const pulseElements = container.querySelectorAll("[data-slot='skeleton']");
    expect(pulseElements.length).toBeGreaterThanOrEqual(4);
  });
});

describe("EntityPageSkeleton", () => {
  it("should render skeleton sections for entity detail", () => {
    render(<EntityPageSkeleton />);

    expect(screen.getByTestId("entity-page-skeleton")).toBeInTheDocument();
  });

  it("should render skeleton pulse elements for name, badge, and connected entities", () => {
    const { container } = render(<EntityPageSkeleton />);

    const pulseElements = container.querySelectorAll("[data-slot='skeleton']");
    expect(pulseElements.length).toBeGreaterThanOrEqual(4);
  });
});
