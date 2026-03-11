import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { SignalCard } from "./signal-card";
import { getMockSearchResultItem } from "@/mocks/fixtures/signals";

describe("SignalCard", () => {
  it("should render the signal title", () => {
    const signal = getMockSearchResultItem({ title: "The Future of AI" });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.getByText("The Future of AI")).toBeInTheDocument();
  });

  it("should render the source domain without the TLD suffix", () => {
    const signal = getMockSearchResultItem({ source_domain: "techcrunch.com" });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.getByText("techcrunch")).toBeInTheDocument();
    expect(screen.queryByText("techcrunch.com")).not.toBeInTheDocument();
  });

  it("should render the date in MM/DD/YY format", () => {
    const signal = getMockSearchResultItem({ date: "2024-03-01" });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.getByText("03/01/24")).toBeInTheDocument();
  });

  it("should not render a date element when date is null", () => {
    const signal = getMockSearchResultItem({ date: null });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.queryByTestId("signal-date")).not.toBeInTheDocument();
  });

  it("should render the hero image when provided", () => {
    const signal = getMockSearchResultItem({
      hero_image: "/images/hero.png",
    });

    const { container } = render(
      <SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />
    );

    expect(container.querySelector("img")).toBeInTheDocument();
  });

  it("should render an image placeholder when hero_image is null", () => {
    const signal = getMockSearchResultItem({ hero_image: null });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.getByTestId("image-placeholder")).toBeInTheDocument();
  });

  it("should not render the image placeholder when hero_image is provided", () => {
    const signal = getMockSearchResultItem({ hero_image: "/images/hero.png" });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.queryByTestId("image-placeholder")).not.toBeInTheDocument();
  });

  it("should call onClick when clicked", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const signal = getMockSearchResultItem();

    render(<SignalCard signal={signal} onClick={onClick} onDelete={() => {}} />);

    await user.click(screen.getByRole("button", { name: /OpenAI Announces/i }));
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("should not render a favicon", () => {
    const signal = getMockSearchResultItem({ source_domain: "techcrunch.com" });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.queryByAltText("favicon")).not.toBeInTheDocument();
  });

  it("should render the signal type icon as the first element in the metadata row", () => {
    const signal = getMockSearchResultItem();

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    const metadata = screen.getByTestId("signal-metadata");
    const firstChild = metadata.firstElementChild;
    expect(firstChild).toHaveAttribute("data-testid", "signal-icon");
  });

  it("should render the description when provided", () => {
    const signal = getMockSearchResultItem({
      description: "A detailed description of the signal content that might be quite long.",
    });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.getByText(/A detailed description/)).toBeInTheDocument();
  });

  it("should not render a description element when description is null", () => {
    const signal = getMockSearchResultItem({ description: null });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.queryByTestId("signal-description")).not.toBeInTheDocument();
  });

  it("should truncate the description to four lines", () => {
    const signal = getMockSearchResultItem({
      description: "A long description that should be truncated after four lines.",
    });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    const description = screen.getByTestId("signal-description");
    expect(description).toHaveClass("line-clamp-4");
    expect(description).not.toHaveClass("flex-1");
  });

  it("should render a more menu button", () => {
    const signal = getMockSearchResultItem();

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.getByRole("button", { name: /more/i })).toBeInTheDocument();
  });

  it("should show delete option when more menu is opened", async () => {
    const user = userEvent.setup();
    const signal = getMockSearchResultItem();

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />);

    await user.click(screen.getByRole("button", { name: /more/i }));

    await waitFor(() => {
      expect(screen.getByRole("menuitem", { name: /delete/i })).toBeInTheDocument();
    });
  });

  it("should call onDelete with signal_id when delete is clicked", async () => {
    const user = userEvent.setup();
    const onDelete = vi.fn();
    const signal = getMockSearchResultItem({ signal_id: "sig-123" });

    render(<SignalCard signal={signal} onClick={() => {}} onDelete={onDelete} />);

    await user.click(screen.getByRole("button", { name: /more/i }));

    await waitFor(() => {
      expect(screen.getByRole("menuitem", { name: /delete/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("menuitem", { name: /delete/i }));

    expect(onDelete).toHaveBeenCalledWith("sig-123");
  });

  it("should always show the more menu button", () => {
    const signal = getMockSearchResultItem();

    const { container } = render(
      <SignalCard signal={signal} onClick={() => {}} onDelete={() => {}} />
    );

    const moreWrapper = container.querySelector("[data-testid='more-menu-wrapper']");
    expect(moreWrapper).not.toHaveClass("opacity-0");
  });

  it("should not call onClick when the more menu button is clicked", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const signal = getMockSearchResultItem();

    render(<SignalCard signal={signal} onClick={onClick} onDelete={() => {}} />);

    await user.click(screen.getByRole("button", { name: /more/i }));

    expect(onClick).not.toHaveBeenCalled();
  });
});
