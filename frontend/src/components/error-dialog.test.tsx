import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { ErrorDialog } from "./error-dialog";

describe("ErrorDialog", () => {
  const defaultProps = {
    isOpen: true,
    onClose: vi.fn(),
    title: "Duplicate Signal",
    message: "This URL has already been submitted.",
  };

  it("should render the error title when open", () => {
    render(<ErrorDialog {...defaultProps} />);

    expect(screen.getByText("Duplicate Signal")).toBeInTheDocument();
  });

  it("should render the error message", () => {
    render(<ErrorDialog {...defaultProps} />);

    expect(screen.getByText("This URL has already been submitted.")).toBeInTheDocument();
  });

  it("should not render when closed", () => {
    render(<ErrorDialog {...defaultProps} isOpen={false} />);

    expect(screen.queryByText("Duplicate Signal")).not.toBeInTheDocument();
  });

  it("should call onClose when dismiss button is clicked", async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();

    render(<ErrorDialog {...defaultProps} onClose={onClose} />);

    await user.click(screen.getByRole("button", { name: /dismiss/i }));
    expect(onClose).toHaveBeenCalledOnce();
  });
});
