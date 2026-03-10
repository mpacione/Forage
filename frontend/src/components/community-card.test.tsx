import { render, screen } from "@testing-library/react";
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

    expect(screen.getByText("121 signals")).toBeInTheDocument();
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

  it("should render thumbnail images when available", () => {
    const community = getMockCommunity({
      thumbnail_urls: ["/img/1.png", "/img/2.png", "/img/3.png", "/img/4.png"],
    });

    const { container } = render(
      <CommunityCard community={community} onClick={() => {}} />
    );

    const images = container.querySelectorAll("img");
    expect(images.length).toBe(4);
  });

  it("should render a placeholder when no thumbnails exist", () => {
    const community = getMockCommunity({ thumbnail_urls: [] });

    render(<CommunityCard community={community} onClick={() => {}} />);

    expect(screen.queryAllByRole("img").length).toBe(0);
    expect(screen.getByTestId("thumbnail-placeholder")).toBeInTheDocument();
  });

  it("should call onClick when clicked", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const community = getMockCommunity();

    render(<CommunityCard community={community} onClick={onClick} />);

    await user.click(screen.getByRole("button"));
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

  it("should render a collection type icon in the card footer", () => {
    const community = getMockCommunity();

    const { container } = render(
      <CommunityCard community={community} onClick={() => {}} />
    );

    expect(container.querySelector("[data-testid='collection-icon']")).toBeInTheDocument();
  });
});
