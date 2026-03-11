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

  it("should render the source domain without the TLD suffix", () => {
    const signal = getMockSearchResultItem({ source_domain: "techcrunch.com" });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    expect(screen.getByText("techcrunch")).toBeInTheDocument();
    expect(screen.queryByText("techcrunch.com")).not.toBeInTheDocument();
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

  it("should render an image placeholder when hero_image is null", () => {
    const signal = getMockSearchResultItem({ hero_image: null });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    expect(screen.getByTestId("image-placeholder")).toBeInTheDocument();
  });

  it("should not render the image placeholder when hero_image is provided", () => {
    const signal = getMockSearchResultItem({ hero_image: "/images/hero.png" });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    expect(screen.queryByTestId("image-placeholder")).not.toBeInTheDocument();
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

  it("should render the description when provided", () => {
    const signal = getMockSearchResultItem({
      description: "A detailed description of the signal content that might be quite long.",
    });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    expect(screen.getByText(/A detailed description/)).toBeInTheDocument();
  });

  it("should not render a description element when description is null", () => {
    const signal = getMockSearchResultItem({ description: null });

    render(<SignalCard signal={signal} onClick={() => {}} />);

    expect(screen.queryByTestId("signal-description")).not.toBeInTheDocument();
  });
});
