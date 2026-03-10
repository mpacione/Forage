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

type QueueEntry = {
  url: string;
  status: "queued" | "failed";
};

export const UrlImportDrawer = ({ isOpen, onClose }: UrlImportDrawerProps) => {
  const [url, setUrl] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [queue, setQueue] = useState<QueueEntry[]>([]);

  const mutation = useMutation({
    mutationFn: (submittedUrl: string) => createSignal(submittedUrl),
    onSuccess: (_data, submittedUrl) => {
      setQueue((prev) => [...prev, { url: submittedUrl, status: "queued" }]);
      setUrl("");
      setValidationError(null);
      setApiError(null);
    },
    onError: (error: Error, submittedUrl) => {
      setQueue((prev) => [...prev, { url: submittedUrl, status: "failed" }]);
      const message =
        error instanceof ApiError
          ? error.message
          : "Something went wrong";
      setApiError(message);
    },
  });

  const handleSubmit = () => {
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

        <Button onClick={handleSubmit} disabled={mutation.isPending}>
          Add Signal
        </Button>
      </div>

      {queue.length > 0 && (
        <div className="flex flex-col gap-2 border-t p-4">
          {queue.map((entry, i) => (
            <div
              key={`${entry.url}-${i}`}
              className="flex items-center justify-between text-sm"
            >
              <span className="truncate mr-2">
                {new URL(entry.url).hostname}
                {new URL(entry.url).pathname}
              </span>
              <span
                className={
                  entry.status === "queued"
                    ? "shrink-0 rounded-full bg-green-100 px-2 py-0.5 text-xs text-green-700"
                    : "shrink-0 rounded-full bg-red-100 px-2 py-0.5 text-xs text-red-700"
                }
              >
                {entry.status === "queued" ? "Queued" : "Failed"}
              </span>
            </div>
          ))}
        </div>
      )}
    </aside>
  );
};
