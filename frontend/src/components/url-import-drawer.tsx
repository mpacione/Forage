"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { createSignal, ApiError } from "@/lib/api-client";

type UrlImportDrawerProps = {
  isOpen: boolean;
  onClose: () => void;
};

export const UrlImportDrawer = ({ isOpen, onClose }: UrlImportDrawerProps) => {
  const [url, setUrl] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: (submittedUrl: string) => createSignal(submittedUrl),
    onSuccess: () => {
      setUrl("");
      setSuccessMessage("Signal submitted successfully");
      setValidationError(null);
      setApiError(null);
    },
    onError: (error: Error) => {
      setSuccessMessage(null);
      const message =
        error instanceof ApiError
          ? error.message
          : "Something went wrong";
      setApiError(message);
    },
  });

  const handleSubmit = () => {
    setSuccessMessage(null);
    setApiError(null);

    if (!url.startsWith("http://") && !url.startsWith("https://")) {
      setValidationError("URL must start with http:// or https://");
      return;
    }

    setValidationError(null);
    mutation.mutate(url);
  };

  if (!isOpen) {
    return null;
  }

  return (
    <aside
      data-testid="url-import-drawer"
      className="fixed right-0 top-0 z-50 flex h-full w-[360px] flex-col bg-background shadow-xl"
    >
      <div className="flex items-center justify-between border-b p-4">
        <h2 className="text-sm font-semibold">Add Signal</h2>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Close"
          onClick={onClose}
        >
          <X className="h-4 w-4" />
        </Button>
      </div>

      <div className="flex flex-col gap-4 p-4">
        <input
          type="url"
          placeholder="Paste a URL..."
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          className="h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-xs outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
        />

        {validationError && (
          <p className="text-sm text-destructive">{validationError}</p>
        )}

        {apiError && (
          <p className="text-sm text-destructive">{apiError}</p>
        )}

        {successMessage && (
          <p className="text-sm text-green-600">{successMessage}</p>
        )}

        <Button onClick={handleSubmit} disabled={mutation.isPending}>
          Add Signal
        </Button>
      </div>
    </aside>
  );
};
