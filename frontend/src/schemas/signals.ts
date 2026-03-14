import { z } from "zod";

export const ProcessingStatusSchema = z.enum([
  "pending",
  "extracting",
  "extracted",
  "structuring",
  "structured",
  "entity_extracting",
  "entities_resolved",
  "graph_linking",
  "graph_linked",
  "implications_enriching",
  "implications_enriched",
  "image_generating",
  "completed",
  "failed",
  "deduplicated",
]);

export type ProcessingStatus = z.infer<typeof ProcessingStatusSchema>;

export const SentimentSchema = z.object({
  polarity: z.number().min(-1).max(1),
  confidence: z.number().min(0).max(1),
});

export type Sentiment = z.infer<typeof SentimentSchema>;

export const RelatedSignalSummarySchema = z.object({
  signal_id: z.string(),
  title: z.string(),
  relationship_type: z.string(),
  strength: z.number(),
  shared_entities: z.array(z.string()).default([]),
});

export type RelatedSignalSummary = z.infer<typeof RelatedSignalSummarySchema>;

export const SignalCardSchema = z.object({
  title: z.string(),
  subtitle: z.string().nullable().default(null),
  source_domain: z.string(),
  source_url: z.string(),
  date: z.string().nullable().default(null),
  hero_image: z.string().nullable().default(null),
  hero_image_prompt: z.string().nullable().default(null),
  topics: z.array(z.string()).default([]),
  sentiment: SentimentSchema.nullable().default(null),
  signal_strength: z.number().nullable().default(null),
  maturity: z.string().nullable().default(null),
  signal_horizon_type: z.string().nullable().default(null),
  effective_freshness: z.number().nullable().default(null),
  description: z.string().nullable().default(null),
  implications: z.string().nullable().default(null),
  author: z.string().nullable().default(null),
  content_type: z.string().nullable().default(null),
  shared_by: z.string().nullable().default(null),
  related_signals: z
    .array(RelatedSignalSummarySchema)
    .nullable()
    .default(null),
  novelty_score: z.number().nullable().default(null),
  source_diversity_score: z.number().nullable().default(null),
});

export type SignalCard = z.infer<typeof SignalCardSchema>;

export const SignalDetailResponseSchema = z.object({
  signal_id: z.string(),
  processing_status: ProcessingStatusSchema,
  card: SignalCardSchema.nullable().default(null),
  entity_ids: z.array(z.string()).nullable().default(null),
});

export type SignalDetailResponse = z.infer<typeof SignalDetailResponseSchema>;

export const SearchResultItemSchema = z.object({
  signal_id: z.string(),
  title: z.string(),
  description: z.string().nullable().default(null),
  topics: z.array(z.string()).default([]),
  processing_status: ProcessingStatusSchema,
  source_domain: z.string().nullable().default(null),
  source_url: z.string().nullable().default(null),
  date: z.string().nullable().default(null),
  hero_image: z.string().nullable().default(null),
});

export type SearchResultItem = z.infer<typeof SearchResultItemSchema>;

export const SearchResponseSchema = z.object({
  results: z.array(SearchResultItemSchema),
  total: z.number(),
  limit: z.number(),
  offset: z.number(),
});

export type SearchResponse = z.infer<typeof SearchResponseSchema>;

export const RelatedSignalsResponseSchema = z.object({
  results: z.array(SearchResultItemSchema),
});

export type RelatedSignalsResponse = z.infer<typeof RelatedSignalsResponseSchema>;

export const CreateSignalResponseSchema = z.object({
  signal_id: z.string(),
  processing_status: ProcessingStatusSchema,
});

export type CreateSignalResponse = z.infer<typeof CreateSignalResponseSchema>;

export const StatusSummaryResponseSchema = z.object({
  counts: z.record(z.string(), z.number()),
  total: z.number(),
});

export type StatusSummaryResponse = z.infer<typeof StatusSummaryResponseSchema>;

const ErrorDetailSchema = z.object({
  code: z.string(),
  message: z.string(),
  existing_signal_id: z.string().nullable().default(null),
});

export const ErrorResponseSchema = z.object({
  error: ErrorDetailSchema,
});

export type ErrorResponse = z.infer<typeof ErrorResponseSchema>;
