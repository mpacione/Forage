import { z } from "zod";

export const EntityTypeSchema = z.enum([
  "PERSON",
  "ORGANIZATION",
  "TECHNOLOGY",
  "CONCEPT",
  "MATERIAL",
  "PRODUCT",
  "LOCATION",
  "EVENT",
  "PUBLICATION",
  "ORGANISM",
  "DISEASE",
]);

export type EntityType = z.infer<typeof EntityTypeSchema>;

export const EntitySchema = z.object({
  id: z.string().nullable().default(null),
  name: z.string(),
  type: EntityTypeSchema,
  description: z.string().default(""),
  mention_count: z.number().default(1),
});

export type Entity = z.infer<typeof EntitySchema>;

export const EntityRelationshipSchema = z.object({
  source_entity_id: z.string(),
  target_entity_id: z.string(),
  relationship_type: z.string(),
  strength: z.number().min(0).max(1),
  reasoning: z.string().nullable().default(null),
});

export type EntityRelationship = z.infer<typeof EntityRelationshipSchema>;

export const ConnectedEntityGroupSchema = z.object({
  relationship_type: z.string(),
  entities: z.array(EntitySchema),
});

export type ConnectedEntityGroup = z.infer<typeof ConnectedEntityGroupSchema>;

export const EntityDetailResponseSchema = z.object({
  entity: EntitySchema,
  connected_entities: z.array(ConnectedEntityGroupSchema),
  signal_count: z.number(),
});

export type EntityDetailResponse = z.infer<typeof EntityDetailResponseSchema>;
