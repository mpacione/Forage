import type { ProcessingStatus } from "@/schemas/signals";

export type StatusVariant = "processing" | "completed" | "failed" | "queued";

export type StatusDisplay = {
  label: string;
  variant: StatusVariant;
};

const TERMINAL_STATUSES: ReadonlySet<ProcessingStatus> = new Set([
  "completed",
  "failed",
]);

const STATUS_LABELS: Record<ProcessingStatus, string> = {
  pending: "Queued",
  extracting: "Extracting…",
  extracted: "Extracted",
  structuring: "Structuring…",
  structured: "Structured",
  entity_extracting: "Extracting entities…",
  entities_resolved: "Entities resolved",
  graph_linking: "Linking graph…",
  graph_linked: "Graph linked",
  implications_enriching: "Enriching…",
  implications_enriched: "Enriched",
  image_generating: "Generating image…",
  completed: "Completed",
  failed: "Failed",
  deduplicated: "Deduplicated",
};

const IN_PROGRESS_STATUSES: ReadonlySet<ProcessingStatus> = new Set([
  "extracting",
  "structuring",
  "entity_extracting",
  "graph_linking",
  "implications_enriching",
  "image_generating",
]);

const getVariant = (status: ProcessingStatus): StatusVariant => {
  if (status === "completed") return "completed";
  if (status === "failed") return "failed";
  if (IN_PROGRESS_STATUSES.has(status)) return "processing";
  return "queued";
};

export const isTerminalStatus = (status: ProcessingStatus): boolean => {
  return TERMINAL_STATUSES.has(status);
};

export const getStatusDisplay = (status: ProcessingStatus): StatusDisplay => {
  return {
    label: STATUS_LABELS[status],
    variant: getVariant(status),
  };
};
