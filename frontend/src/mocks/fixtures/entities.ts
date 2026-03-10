import type { Entity, EntityDetailResponse, ConnectedEntityGroup } from "@/schemas";

export const getMockEntity = (overrides?: Partial<Entity>): Entity => ({
  id: "ent-openai",
  name: "OpenAI",
  type: "ORGANIZATION",
  description: "An AI research and deployment company",
  mention_count: 47,
  ...overrides,
});

export const getMockConnectedEntityGroup = (
  overrides?: Partial<ConnectedEntityGroup>
): ConnectedEntityGroup => ({
  relationship_type: "CREATED",
  entities: [
    getMockEntity({
      id: "ent-gpt4",
      name: "GPT-4",
      type: "PRODUCT",
      description: "Large language model",
      mention_count: 30,
    }),
  ],
  ...overrides,
});

export const getMockEntityDetailResponse = (
  overrides?: Partial<EntityDetailResponse>
): EntityDetailResponse => ({
  entity: getMockEntity(),
  connected_entities: [
    getMockConnectedEntityGroup({
      relationship_type: "CREATED",
      entities: [
        getMockEntity({
          id: "ent-gpt4",
          name: "GPT-4",
          type: "PRODUCT",
          mention_count: 30,
        }),
        getMockEntity({
          id: "ent-dalle",
          name: "DALL-E",
          type: "PRODUCT",
          mention_count: 15,
        }),
        getMockEntity({
          id: "ent-chatgpt",
          name: "ChatGPT",
          type: "PRODUCT",
          mention_count: 42,
        }),
      ],
    }),
    getMockConnectedEntityGroup({
      relationship_type: "COMPETES_WITH",
      entities: [
        getMockEntity({
          id: "ent-google",
          name: "Google",
          type: "ORGANIZATION",
          mention_count: 38,
        }),
        getMockEntity({
          id: "ent-anthropic",
          name: "Anthropic",
          type: "ORGANIZATION",
          mention_count: 22,
        }),
      ],
    }),
    getMockConnectedEntityGroup({
      relationship_type: "LED_BY",
      entities: [
        getMockEntity({
          id: "ent-altman",
          name: "Sam Altman",
          type: "PERSON",
          mention_count: 35,
        }),
      ],
    }),
  ],
  signal_count: 47,
  ...overrides,
});

export const MOCK_ENTITIES: Entity[] = [
  getMockEntity({
    id: "ent-openai",
    name: "OpenAI",
    type: "ORGANIZATION",
    mention_count: 47,
  }),
  getMockEntity({
    id: "ent-google",
    name: "Google",
    type: "ORGANIZATION",
    mention_count: 38,
  }),
  getMockEntity({
    id: "ent-altman",
    name: "Sam Altman",
    type: "PERSON",
    mention_count: 35,
  }),
  getMockEntity({
    id: "ent-gpt5",
    name: "GPT-5",
    type: "PRODUCT",
    mention_count: 12,
  }),
  getMockEntity({
    id: "ent-eu",
    name: "European Union",
    type: "ORGANIZATION",
    mention_count: 25,
  }),
  getMockEntity({
    id: "ent-crispr",
    name: "CRISPR",
    type: "TECHNOLOGY",
    mention_count: 18,
  }),
  getMockEntity({
    id: "ent-quantum",
    name: "Quantum Computing",
    type: "TECHNOLOGY",
    mention_count: 14,
  }),
];
