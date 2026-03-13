import { z } from "zod";

export const ProjectSchema = z.object({
  id: z.string(),
  name: z.string(),
  description: z.string().nullable().default(null),
  signal_count: z.number().default(0),
  community_count: z.number().default(0),
  created_at: z.string(),
  updated_at: z.string(),
});

export type Project = z.infer<typeof ProjectSchema>;

export const CommunitySchema = z.object({
  id: z.string(),
  name: z.string(),
  level: z.number(),
  signal_count: z.number(),
  sub_community_count: z.number(),
  parent_community_id: z.string().nullable(),
  thumbnail_urls: z.array(z.string()).default([]),
  description: z.string().nullable().default(null),
  hero_image: z.string().nullable().default(null),
  hero_image_prompt: z.string().nullable().default(null),
  entity_count: z.number().default(0),
  dominant_topics: z.array(z.string()).default([]),
  dominant_entity_types: z.array(z.string()).default([]),
  dominant_relationship_types: z.array(z.string()).default([]),
  source_domains: z.array(z.string()).default([]),
  source_diversity: z.number().default(0),
  temporal_span_start: z.string().nullable().default(null),
  temporal_span_end: z.string().nullable().default(null),
  findings: z.array(z.string()).default([]),
  rank: z.number().nullable().default(null),
  rank_explanation: z.string().nullable().default(null),
  activity_trend: z.string().nullable().default(null),
  modularity_score: z.number().nullable().default(null),
  cohesion_score: z.number().nullable().default(null),
  stability_score: z.number().nullable().default(null),
  predecessor_community_id: z.string().nullable().default(null),
  created_at: z.string().nullable().default(null),
  updated_at: z.string().nullable().default(null),
});

export type Community = z.infer<typeof CommunitySchema>;

export const CommunityDetailResponseSchema = CommunitySchema.extend({
  sub_communities: z.array(CommunitySchema).default([]),
});

export type CommunityDetailResponse = z.infer<
  typeof CommunityDetailResponseSchema
>;

export const DetectCommunitiesResponseSchema = z.object({
  communities_created: z.number(),
  status: z.string(),
});

export type DetectCommunitiesResponse = z.infer<
  typeof DetectCommunitiesResponseSchema
>;
