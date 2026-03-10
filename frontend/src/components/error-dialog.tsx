"use client";

import { Button } from "@/components/ui/button";

type ErrorDialogProps = {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  message: string;
};

export const ErrorDialog = ({
  isOpen,
  onClose,
  title,
  message,
}: ErrorDialogProps) => {
  if (!isOpen) {
    return null;
  }

  return (
    <>
      <div className="fixed inset-0 z-50 bg-black/50" onClick={onClose} />
      <div
        role="alertdialog"
        aria-labelledby="error-dialog-title"
        aria-describedby="error-dialog-message"
        className="fixed left-1/2 top-1/2 z-50 w-full max-w-md -translate-x-1/2 -translate-y-1/2 rounded-lg bg-background p-6 shadow-xl"
      >
        <h2 id="error-dialog-title" className="text-lg font-semibold">
          {title}
        </h2>
        <p
          id="error-dialog-message"
          className="mt-2 text-sm text-muted-foreground"
        >
          {message}
        </p>
        <div className="mt-4 flex justify-end">
          <Button onClick={onClose}>Dismiss</Button>
        </div>
      </div>
    </>
  );
};
