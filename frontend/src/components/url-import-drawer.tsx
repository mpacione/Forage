"use client";

import { useState, useEffect, useRef } from "react";
import { useMutation, useQueries, useQueryClient } from "@tanstack/react-query";
import { X, Loader2, CheckCircle2, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { createSignal, fetchSignal, ApiError } from "@/lib/api-client";
import {
  getStatusDisplay,
  isTerminalStatus,
  type StatusVariant,
} from "@/lib/processing-status";
import type { ProcessingStatus } from "@/schemas/signals";

type UrlImportDrawerProps = {
  isOpen: boolean;
  onClose: () => void;
  projectId?: string;
};

type QueueEntry = {
  url: string;
  status: "queued" | "failed";
  signalId?: string;
};

const POLL_INTERVAL_MS = 2000;

const StatusIcon = ({ variant }: { variant: StatusVariant }) => {
  if (variant === "processing") {
    return (
      <Loader2
        className="h-3 w-3 animate-spin"
        data-testid="status-icon-processing"
      />
    );
  }
  if (variant === "completed") {
    return (
      <CheckCircle2
        className="h-3 w-3 text-green-600"
        data-testid="status-icon-completed"
      />
    );
  }
  if (variant === "failed") {
    return (
      <XCircle
        className="h-3 w-3 text-red-600"
        data-testid="status-icon-failed"
      />
    );
  }
  return null;
};

const VARIANT_CLASSES: Record<StatusVariant, string> = {
  queued: "bg-green-100 text-green-700",
  processing: "bg-blue-100 text-blue-700",
  completed: "bg-green-100 text-green-700",
  failed: "bg-red-100 text-red-700",
};

export const UrlImportDrawer = ({
  isOpen,
  onClose,
  projectId,
}: UrlImportDrawerProps) => {
  const [url, setUrl] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [queue, setQueue] = useState<QueueEntry[]>([]);
  const queryClient = useQueryClient();
  const invalidatedSignalIds = useRef<Set<string>>(new Set());

  const mutation = useMutation({
    mutationFn: (submittedUrl: string) => createSignal(submittedUrl),
    onSuccess: (data, submittedUrl) => {
      setQueue((prev) => [
        ...prev,
        { url: submittedUrl, status: "queued", signalId: data.signal_id },
      ]);
      setUrl("");
      setValidationError(null);
      setApiError(null);
    },
    onError: (error: Error, submittedUrl) => {
      setQueue((prev) => [...prev, { url: submittedUrl, status: "failed" }]);
      const message =
        error instanceof ApiError ? error.message : "Something went wrong";
      setApiError(message);
    },
  });

  const pollableEntries = queue.filter(
    (entry): entry is QueueEntry & { signalId: string } =>
      entry.signalId !== undefined && entry.status === "queued"
  );

  const signalQueries = useQueries({
    queries: pollableEntries.map((entry) => ({
      queryKey: ["signal-poll", entry.signalId],
      queryFn: () => fetchSignal(entry.signalId),
      refetchInterval: (query: { state: { data?: { processing_status: string } } }) => {
        const status = query.state.data?.processing_status;
        if (status && isTerminalStatus(status as ProcessingStatus)) {
          return false;
        }
        return POLL_INTERVAL_MS;
      },
    })),
  });

  const polledStatuses = new Map<string, ProcessingStatus>();
  pollableEntries.forEach((entry, index) => {
    const query = signalQueries[index];
    if (query?.data?.processing_status) {
      polledStatuses.set(
        entry.signalId,
        query.data.processing_status as ProcessingStatus
      );
    }
  });

  const terminalSignalIds = Array.from(polledStatuses.entries())
    .filter(([, status]) => isTerminalStatus(status))
    .map(([id]) => id)
    .sort()
    .join(",");

  useEffect(() => {
    if (!projectId || !terminalSignalIds) return;

    const ids = terminalSignalIds.split(",");
    const newIds = ids.filter((id) => !invalidatedSignalIds.current.has(id));

    if (newIds.length === 0) return;

    for (const id of newIds) {
      invalidatedSignalIds.current.add(id);
    }
    queryClient.invalidateQueries({
      queryKey: ["project-signals", projectId],
    });
  }, [terminalSignalIds, projectId, queryClient]);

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
          {queue.map((entry, i) => {
            const polledStatus = entry.signalId
              ? polledStatuses.get(entry.signalId)
              : undefined;
            const displayStatus = polledStatus
              ? getStatusDisplay(polledStatus)
              : entry.status === "failed"
                ? { label: "Failed", variant: "failed" as StatusVariant }
                : { label: "Queued", variant: "queued" as StatusVariant };

            return (
              <div
                key={`${entry.url}-${i}`}
                className="flex items-center justify-between text-sm"
              >
                <span className="truncate mr-2">
                  {(() => {
                    try {
                      const parsed = new URL(entry.url);
                      return `${parsed.hostname}${parsed.pathname}`;
                    } catch {
                      return entry.url;
                    }
                  })()}
                </span>
                <span
                  className={`flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-xs ${VARIANT_CLASSES[displayStatus.variant]}`}
                >
                  <StatusIcon variant={displayStatus.variant} />
                  {displayStatus.label}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </aside>
  );
};
