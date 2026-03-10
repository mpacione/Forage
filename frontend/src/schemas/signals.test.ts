import { describe, it, expect } from "vitest";
import {
  SentimentSchema,
  RelatedSignalSummarySchema,
  SignalCardSchema,
  SignalDetailResponseSchema,
  SearchResponseSchema,
  CreateSignalResponseSchema,
  StatusSummaryResponseSchema,
  ProcessingStatusSchema,
  ErrorResponseSchema,
} from "./signals";

describe("Signal schemas", () => {
  describe("ProcessingStatusSchema", () => {
    it("should accept valid processing statuses", () => {
      const statuses = [
        "pending",
        "extracting",
        "completed",
        "failed",
        "deduplicated",
      ];

      for (const status of statuses) {
        expect(ProcessingStatusSchema.parse(status)).toBe(status);
      }
    });

    it("should reject invalid processing status", () => {
      expect(() => ProcessingStatusSchema.parse("invalid")).toThrow();
    });
  });

  describe("SentimentSchema", () => {
    it("should parse valid sentiment", () => {
      const result = SentimentSchema.parse({
        polarity: 0.8,
        confidence: 0.95,
      });

      expect(result.polarity).toBe(0.8);
      expect(result.confidence).toBe(0.95);
    });

    it("should reject polarity outside range", () => {
      expect(() =>
        SentimentSchema.parse({ polarity: 1.5, confidence: 0.5 })
      ).toThrow();
      expect(() =>
        SentimentSchema.parse({ polarity: -1.5, confidence: 0.5 })
      ).toThrow();
    });

    it("should reject confidence outside range", () => {
      expect(() =>
        SentimentSchema.parse({ polarity: 0.5, confidence: 1.5 })
      ).toThrow();
    });
  });

  describe("RelatedSignalSummarySchema", () => {
    it("should parse valid related signal", () => {
      const result = RelatedSignalSummarySchema.parse({
        signal_id: "sig-123",
        title: "Related Article",
        relationship_type: "SHARED_ENTITY",
        strength: 0.85,
        shared_entities: ["OpenAI", "GPT-4"],
      });

      expect(result.signal_id).toBe("sig-123");
      expect(result.shared_entities).toEqual(["OpenAI", "GPT-4"]);
    });

    it("should default shared_entities to empty array", () => {
      const result = RelatedSignalSummarySchema.parse({
        signal_id: "sig-123",
        title: "Related Article",
        relationship_type: "SHARED_ENTITY",
        strength: 0.85,
      });

      expect(result.shared_entities).toEqual([]);
    });
  });

  describe("SignalCardSchema", () => {
    it("should parse a complete signal card", () => {
      const result = SignalCardSchema.parse({
        title: "OpenAI Releases GPT-5",
        subtitle: "Next generation model",
        source_domain: "techcrunch.com",
        source_url: "https://techcrunch.com/openai-gpt5",
        date: "2024-01-15",
        hero_image: "data/hero-images/abc123.png",
        topics: ["artificial_intelligence", "transformers"],
        sentiment: { polarity: 0.7, confidence: 0.9 },
        signal_strength: 0.85,
        description: "OpenAI has released GPT-5.",
        implications: "This could reshape the AI landscape.",
        author: "John Doe",
      });

      expect(result.title).toBe("OpenAI Releases GPT-5");
      expect(result.topics).toEqual([
        "artificial_intelligence",
        "transformers",
      ]);
      expect(result.sentiment?.polarity).toBe(0.7);
    });

    it("should parse a minimal signal card with only required fields", () => {
      const result = SignalCardSchema.parse({
        title: "Minimal Signal",
        source_domain: "example.com",
        source_url: "https://example.com/article",
      });

      expect(result.title).toBe("Minimal Signal");
      expect(result.subtitle).toBeNull();
      expect(result.hero_image).toBeNull();
      expect(result.topics).toEqual([]);
      expect(result.sentiment).toBeNull();
      expect(result.description).toBeNull();
    });
  });

  describe("SignalDetailResponseSchema", () => {
    it("should parse a complete signal detail response", () => {
      const result = SignalDetailResponseSchema.parse({
        signal_id: "sig-abc",
        processing_status: "completed",
        card: {
          title: "Test Signal",
          source_domain: "example.com",
          source_url: "https://example.com/test",
        },
        entity_ids: ["ent-1", "ent-2"],
      });

      expect(result.signal_id).toBe("sig-abc");
      expect(result.card?.title).toBe("Test Signal");
      expect(result.entity_ids).toEqual(["ent-1", "ent-2"]);
    });

    it("should parse a signal detail with null card and entity_ids", () => {
      const result = SignalDetailResponseSchema.parse({
        signal_id: "sig-pending",
        processing_status: "pending",
      });

      expect(result.card).toBeNull();
      expect(result.entity_ids).toBeNull();
    });
  });

  describe("SearchResponseSchema", () => {
    it("should parse search results with pagination", () => {
      const result = SearchResponseSchema.parse({
        results: [
          {
            signal_id: "sig-1",
            title: "Result One",
            description: "First result",
            topics: ["ai"],
            processing_status: "completed",
          },
          {
            signal_id: "sig-2",
            title: "Result Two",
            topics: [],
            processing_status: "completed",
          },
        ],
        total: 42,
        limit: 20,
        offset: 0,
      });

      expect(result.results).toHaveLength(2);
      expect(result.total).toBe(42);
      expect(result.results[1].description).toBeNull();
    });
  });

  describe("CreateSignalResponseSchema", () => {
    it("should parse create signal response", () => {
      const result = CreateSignalResponseSchema.parse({
        signal_id: "sig-new",
        processing_status: "pending",
      });

      expect(result.signal_id).toBe("sig-new");
      expect(result.processing_status).toBe("pending");
    });
  });

  describe("StatusSummaryResponseSchema", () => {
    it("should parse status summary", () => {
      const result = StatusSummaryResponseSchema.parse({
        counts: { pending: 5, completed: 100, failed: 2 },
        total: 107,
      });

      expect(result.counts.pending).toBe(5);
      expect(result.total).toBe(107);
    });
  });

  describe("ErrorResponseSchema", () => {
    it("should parse error with existing_signal_id", () => {
      const result = ErrorResponseSchema.parse({
        error: {
          code: "DUPLICATE_URL",
          message: "URL already exists",
          existing_signal_id: "sig-existing",
        },
      });

      expect(result.error.code).toBe("DUPLICATE_URL");
      expect(result.error.existing_signal_id).toBe("sig-existing");
    });

    it("should parse error without existing_signal_id", () => {
      const result = ErrorResponseSchema.parse({
        error: {
          code: "INVALID_URL",
          message: "Not a valid URL",
        },
      });

      expect(result.error.existing_signal_id).toBeNull();
    });
  });
});
