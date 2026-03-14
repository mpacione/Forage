import { describe, it, expect } from "vitest";
import { isTerminalStatus, getStatusDisplay } from "./processing-status";

describe("isTerminalStatus", () => {
  it("should return true for completed", () => {
    expect(isTerminalStatus("completed")).toBe(true);
  });

  it("should return true for failed", () => {
    expect(isTerminalStatus("failed")).toBe(true);
  });

  it("should return false for extracting", () => {
    expect(isTerminalStatus("extracting")).toBe(false);
  });

  it("should return false for pending", () => {
    expect(isTerminalStatus("pending")).toBe(false);
  });
});

describe("getStatusDisplay", () => {
  it("should return processing variant for extracting", () => {
    const result = getStatusDisplay("extracting");
    expect(result).toEqual({ label: "Extracting…", variant: "processing" });
  });

  it("should return processing variant for structuring", () => {
    const result = getStatusDisplay("structuring");
    expect(result).toEqual({ label: "Structuring…", variant: "processing" });
  });

  it("should return completed variant for completed", () => {
    const result = getStatusDisplay("completed");
    expect(result).toEqual({ label: "Completed", variant: "completed" });
  });

  it("should return failed variant for failed", () => {
    const result = getStatusDisplay("failed");
    expect(result).toEqual({ label: "Failed", variant: "failed" });
  });

  it("should return queued variant for pending", () => {
    const result = getStatusDisplay("pending");
    expect(result).toEqual({ label: "Queued", variant: "queued" });
  });

  it("should return processing variant for entity_extracting", () => {
    const result = getStatusDisplay("entity_extracting");
    expect(result).toEqual({ label: "Extracting entities…", variant: "processing" });
  });

  it("should return processing variant for graph_linking", () => {
    const result = getStatusDisplay("graph_linking");
    expect(result).toEqual({ label: "Linking graph…", variant: "processing" });
  });

  it("should return processing variant for implications_enriching", () => {
    const result = getStatusDisplay("implications_enriching");
    expect(result).toEqual({ label: "Enriching…", variant: "processing" });
  });

  it("should return processing variant for image_generating", () => {
    const result = getStatusDisplay("image_generating");
    expect(result).toEqual({ label: "Generating image…", variant: "processing" });
  });
});
