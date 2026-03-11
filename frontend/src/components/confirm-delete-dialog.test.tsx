import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { ConfirmDeleteDialog } from "./confirm-delete-dialog";

describe("ConfirmDeleteDialog", () => {
  it("should render title and description when open", () => {
    render(
      <ConfirmDeleteDialog
        open={true}
        onConfirm={() => {}}
        onCancel={() => {}}
        title="Delete signal?"
        description="This action cannot be undone."
      />
    );

    expect(screen.getByText("Delete signal?")).toBeInTheDocument();
    expect(screen.getByText("This action cannot be undone.")).toBeInTheDocument();
  });

  it("should call onConfirm when delete button is clicked", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();

    render(
      <ConfirmDeleteDialog
        open={true}
        onConfirm={onConfirm}
        onCancel={() => {}}
        title="Delete signal?"
        description="This action cannot be undone."
      />
    );

    await user.click(screen.getByRole("button", { name: /delete/i }));

    expect(onConfirm).toHaveBeenCalledOnce();
  });

  it("should call onCancel when cancel button is clicked", async () => {
    const user = userEvent.setup();
    const onCancel = vi.fn();

    render(
      <ConfirmDeleteDialog
        open={true}
        onConfirm={() => {}}
        onCancel={onCancel}
        title="Delete signal?"
        description="This action cannot be undone."
      />
    );

    await user.click(screen.getByRole("button", { name: /cancel/i }));

    expect(onCancel).toHaveBeenCalledOnce();
  });

  it("should not render content when closed", () => {
    render(
      <ConfirmDeleteDialog
        open={false}
        onConfirm={() => {}}
        onCancel={() => {}}
        title="Delete signal?"
        description="This action cannot be undone."
      />
    );

    expect(screen.queryByText("Delete signal?")).not.toBeInTheDocument();
  });
});
