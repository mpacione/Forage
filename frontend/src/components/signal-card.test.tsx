import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { SignalCard } from "./signal-card";
import { getMockSearchResultItem } from "@/mocks/fixtures/signals";

describe("SignalCard", () => {
  it("should render the signal title", () => {
    const signal = getMockSearchResultItem({ title: "The Future of AI" });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    expect(screen.getByText("The Future of AI")).toBeInTheDocument();
  });

  it("should render the source domain", () => {
    const signal = getMockSearchResultItem({ source_domain: "example.com" });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    expect(screen.getByText("example.com")).toBeInTheDocument();
  });

  it("should render the date when provided", () => {
    const signal = getMockSearchResultItem({ date: "2024-03-01" });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    expect(screen.getByText("Mar 1, 2024")).toBeInTheDocument();
  });

  it("should not render a date element when date is null", () => {
    const signal = getMockSearchResultItem({ date: null });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    expect(screen.queryByTestId("signal-date")).not.toBeInTheDocument();
  });

  it("should render the hero image when provided", () => {
    const signal = getMockSearchResultItem({
      hero_image: "/images/hero.png",
    });

    const { container } = render(
      <SignalCard signal={signal} onClick={() => {}} />
    );

    expect(container.querySelector("img")).toBeInTheDocument();
  });

  it("should not render any images when hero_image and source_domain are null", () => {
    const signal = getMockSearchResultItem({ hero_image: null, source_domain: null });

    const { container } = render(
      <SignalCard signal={signal} onClick={() => {}} />
    );

    expect(container.querySelector("img")).not.toBeInTheDocument();
  });

  it("should call onClick when clicked", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const signal = getMockSearchResultItem();

    render(<SignalCard signal={signal} onClick={onClick} />);

    await user.click(screen.getByRole("button"));
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("should render a favicon when source_domain is provided", () => {
    const signal = getMockSearchResultItem({ source_domain: "techcrunch.com" });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    const favicon = screen.getByAltText("favicon");
    expect(favicon).toBeInTheDocument();
    expect(favicon).toHaveAttribute(
      "src",
      expect.stringContaining("techcrunch.com")
    );
  });

  it("should not render a favicon when source_domain is null", () => {
    const signal = getMockSearchResultItem({ source_domain: null });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    expect(screen.queryByAltText("favicon")).not.toBeInTheDocument();
  });

  it("should render a signal type icon in the metadata row", () => {
    const signal = getMockSearchResultItem();

    const { container } = render(
      <SignalCard signal={signal} onClick={() => {}} />
    );

    expect(container.querySelector("[data-testid='signal-icon']")).toBeInTheDocument();
  });
});
