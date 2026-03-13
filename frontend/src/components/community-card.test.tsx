import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { CommunityCard } from "./community-card";
import { getMockCommunity } from "@/mocks/fixtures/projects";

describe("CommunityCard", () => {
  it("should render the community name", () => {
    const community = getMockCommunity({ name: "Ethics & Regulation" });

    render(<CommunityCard community={community} onClick={() => {}} />);

    expect(screen.getByText("Ethics & Regulation")).toBeInTheDocument();
  });

  it("should render the signal count", () => {
    const community = getMockCommunity({ signal_count: 121 });

    render(<CommunityCard community={community} onClick={() => {}} />);

    expect(screen.getByText("121 Signals")).toBeInTheDocument();
  });

  it("should render sub-community count when greater than zero", () => {
    const community = getMockCommunity({ sub_community_count: 8 });

    render(<CommunityCard community={community} onClick={() => {}} />);

    expect(screen.getByText("8 sub-topics")).toBeInTheDocument();
  });

  it("should not render sub-community count when zero", () => {
    const community = getMockCommunity({ sub_community_count: 0 });

    render(<CommunityCard community={community} onClick={() => {}} />);

    expect(screen.queryByText(/sub-topics/)).not.toBeInTheDocument();
  });

  it("should render grey placeholders for sub-communities without hero images", () => {
    const community = getMockCommunity({
      sub_community_count: 4,
      thumbnail_urls: ["/img/1.png", "/img/2.png"],
    });

    const { container } = render(
      <CommunityCard community={community} onClick={() => {}} />
    );

    const images = container.querySelectorAll(
      "[data-testid='thumbnail-grid'] img"
    );
    const placeholders = container.querySelectorAll(
      "[data-testid='thumbnail-empty']"
    );
    expect(images).toHaveLength(2);
    expect(placeholders).toHaveLength(2);
  });

  it("should show overflow count inside a grey placeholder when more than 8 sub-communities exist", () => {
    const community = getMockCommunity({
      sub_community_count: 11,
      thumbnail_urls: [
        "/img/1.png",
        "/img/2.png",
        "/img/3.png",
        "/img/4.png",
        "/img/5.png",
        "/img/6.png",
        "/img/7.png",
      ],
    });

    render(<CommunityCard community={community} onClick={() => {}} />);

    const overflow = screen.getByTestId("thumbnail-overflow");
    expect(overflow).toHaveTextContent("+4");
  });

  it("should call onClick when clicked", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const community = getMockCommunity({ name: "Ethics & Regulation" });

    render(<CommunityCard community={community} onClick={onClick} />);

    await user.click(screen.getByRole("button", { name: /Ethics & Regulation/i }));
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("should show depth indicator when sub-communities exist", () => {
    const community = getMockCommunity({ sub_community_count: 3 });

    const { container } = render(
      <CommunityCard community={community} onClick={() => {}} />
    );

    expect(container.querySelector("[data-depth-indicator]")).toBeInTheDocument();
  });

  it("should show two depth indicators for stacked effect when sub-communities exist", () => {
    const community = getMockCommunity({ sub_community_count: 3 });

    const { container } = render(
      <CommunityCard community={community} onClick={() => {}} />
    );

    expect(container.querySelectorAll("[data-depth-indicator]")).toHaveLength(2);
  });

  it("should not show depth indicator for leaf communities", () => {
    const community = getMockCommunity({ sub_community_count: 0 });

    const { container } = render(
      <CommunityCard community={community} onClick={() => {}} />
    );

    expect(container.querySelector("[data-depth-indicator]")).not.toBeInTheDocument();
  });

  it("should render the description when provided", () => {
    const community = getMockCommunity({
      description: "A cluster exploring ethical frameworks and AI governance.",
    });

    render(<CommunityCard community={community} onClick={() => {}} />);

    expect(
      screen.getByText(/A cluster exploring ethical frameworks/)
    ).toBeInTheDocument();
  });

  it("should not render a description element when description is null", () => {
    const community = getMockCommunity({ description: null });

    render(<CommunityCard community={community} onClick={() => {}} />);

    expect(
      screen.queryByTestId("community-description")
    ).not.toBeInTheDocument();
  });

  it("should render a hero image when provided", () => {
    const community = getMockCommunity({
      hero_image: "/data/hero-images/community-001.png",
    });

    const { container } = render(
      <CommunityCard community={community} onClick={() => {}} />
    );

    const heroImg = container.querySelector("[data-testid='community-hero-image']");
    expect(heroImg).toBeInTheDocument();
  });

  it("should not render a hero image when hero_image is null", () => {
    const community = getMockCommunity({ hero_image: null });

    const { container } = render(
      <CommunityCard community={community} onClick={() => {}} />
    );

    expect(
      container.querySelector("[data-testid='community-hero-image']")
    ).not.toBeInTheDocument();
  });

  it("should render the collection type icon as the first element in the metadata row", () => {
    const community = getMockCommunity();

    render(<CommunityCard community={community} onClick={() => {}} />);

    const metadata = screen.getByTestId("community-metadata");
    const firstChild = metadata.firstElementChild;
    expect(firstChild).toHaveAttribute("data-testid", "collection-icon");
  });

  it("should render a more menu button", () => {
    const community = getMockCommunity();

    render(<CommunityCard community={community} onClick={() => {}} onDelete={() => {}} />);

    expect(screen.getByRole("button", { name: /more/i })).toBeInTheDocument();
  });

  it("should show delete option when more menu is opened", async () => {
    const user = userEvent.setup();
    const community = getMockCommunity();

    render(<CommunityCard community={community} onClick={() => {}} onDelete={() => {}} />);

    await user.click(screen.getByRole("button", { name: /more/i }));

    await waitFor(() => {
      expect(screen.getByRole("menuitem", { name: /delete/i })).toBeInTheDocument();
    });
  });

  it("should call onDelete with community id when delete is clicked", async () => {
    const user = userEvent.setup();
    const onDelete = vi.fn();
    const community = getMockCommunity({ id: "comm-123" });

    render(<CommunityCard community={community} onClick={() => {}} onDelete={onDelete} />);

    await user.click(screen.getByRole("button", { name: /more/i }));

    await waitFor(() => {
      expect(screen.getByRole("menuitem", { name: /delete/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("menuitem", { name: /delete/i }));

    expect(onDelete).toHaveBeenCalledWith("comm-123");
  });

  it("should render thumbnail grid when thumbnails exist but sub_community_count is zero", () => {
    const community = getMockCommunity({
      sub_community_count: 0,
      thumbnail_urls: ["/img/1.png", "/img/2.png", "/img/3.png"],
    });

    const { container } = render(
      <CommunityCard community={community} onClick={() => {}} />
    );

    const grid = container.querySelector("[data-testid='thumbnail-grid']");
    expect(grid).toBeInTheDocument();
    const images = container.querySelectorAll(
      "[data-testid='thumbnail-grid'] img"
    );
    expect(images).toHaveLength(3);
  });

  it("should not render thumbnail grid when both thumbnails and sub_community_count are empty", () => {
    const community = getMockCommunity({
      sub_community_count: 0,
      thumbnail_urls: [],
    });

    const { container } = render(
      <CommunityCard community={community} onClick={() => {}} />
    );

    expect(
      container.querySelector("[data-testid='thumbnail-grid']")
    ).not.toBeInTheDocument();
  });

  it("should not call onClick when the more menu button is clicked", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const community = getMockCommunity();

    render(<CommunityCard community={community} onClick={onClick} onDelete={() => {}} />);

    await user.click(screen.getByRole("button", { name: /more/i }));

    expect(onClick).not.toHaveBeenCalled();
  });
});
