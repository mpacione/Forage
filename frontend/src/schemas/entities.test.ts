import { describe, it, expect } from "vitest";
import {
  EntityTypeSchema,
  EntitySchema,
  EntityRelationshipSchema,
  ConnectedEntityGroupSchema,
  EntityDetailResponseSchema,
} from "./entities";

describe("Entity schemas", () => {
  describe("EntityTypeSchema", () => {
    it("should accept all 11 entity types", () => {
      const types = [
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
      ];

      for (const type of types) {
        expect(EntityTypeSchema.parse(type)).toBe(type);
      }
    });

    it("should reject invalid entity type", () => {
      expect(() => EntityTypeSchema.parse("INVALID")).toThrow();
    });
  });

  describe("EntitySchema", () => {
    it("should parse a complete entity", () => {
      const result = EntitySchema.parse({
        id: "ent-123",
        name: "OpenAI",
        type: "ORGANIZATION",
        description: "An AI research company",
        mention_count: 47,
      });

      expect(result.name).toBe("OpenAI");
      expect(result.type).toBe("ORGANIZATION");
      expect(result.mention_count).toBe(47);
    });

    it("should default description to empty string and mention_count to 1", () => {
      const result = EntitySchema.parse({
        id: "ent-456",
        name: "GPT-4",
        type: "PRODUCT",
      });

      expect(result.description).toBe("");
      expect(result.mention_count).toBe(1);
    });

    it("should allow null id", () => {
      const result = EntitySchema.parse({
        name: "Some Entity",
        type: "CONCEPT",
      });

      expect(result.id).toBeNull();
    });
  });

  describe("EntityRelationshipSchema", () => {
    it("should parse a relationship between entities", () => {
      const result = EntityRelationshipSchema.parse({
        source_entity_id: "ent-1",
        target_entity_id: "ent-2",
        relationship_type: "CREATED",
        strength: 0.95,
        reasoning: "OpenAI created GPT-4",
      });

      expect(result.relationship_type).toBe("CREATED");
      expect(result.strength).toBe(0.95);
      expect(result.reasoning).toBe("OpenAI created GPT-4");
    });

    it("should allow null reasoning", () => {
      const result = EntityRelationshipSchema.parse({
        source_entity_id: "ent-1",
        target_entity_id: "ent-2",
        relationship_type: "COMPETES_WITH",
        strength: 0.78,
      });

      expect(result.reasoning).toBeNull();
    });

    it("should reject strength outside 0-1 range", () => {
      expect(() =>
        EntityRelationshipSchema.parse({
          source_entity_id: "ent-1",
          target_entity_id: "ent-2",
          relationship_type: "CREATED",
          strength: 1.5,
        })
      ).toThrow();
    });
  });

  describe("ConnectedEntityGroupSchema", () => {
    it("should parse a group of connected entities by relationship type", () => {
      const result = ConnectedEntityGroupSchema.parse({
        relationship_type: "CREATED",
        entities: [
          {
            id: "ent-1",
            name: "GPT-4",
            type: "PRODUCT",
            description: "Large language model",
            mention_count: 30,
          },
          {
            id: "ent-2",
            name: "DALL-E",
            type: "PRODUCT",
            description: "Image generation model",
            mention_count: 15,
          },
        ],
      });

      expect(result.relationship_type).toBe("CREATED");
      expect(result.entities).toHaveLength(2);
      expect(result.entities[0].name).toBe("GPT-4");
    });
  });

  describe("EntityDetailResponseSchema", () => {
    it("should parse a full entity detail response", () => {
      const result = EntityDetailResponseSchema.parse({
        entity: {
          id: "ent-openai",
          name: "OpenAI",
          type: "ORGANIZATION",
          description: "An AI research company",
          mention_count: 47,
        },
        connected_entities: [
          {
            relationship_type: "CREATED",
            entities: [
              {
                id: "ent-gpt4",
                name: "GPT-4",
                type: "PRODUCT",
              },
            ],
          },
          {
            relationship_type: "COMPETES_WITH",
            entities: [
              {
                id: "ent-google",
                name: "Google",
                type: "ORGANIZATION",
              },
            ],
          },
        ],
        signal_count: 47,
      });

      expect(result.entity.name).toBe("OpenAI");
      expect(result.connected_entities).toHaveLength(2);
      expect(result.signal_count).toBe(47);
    });
  });
});
