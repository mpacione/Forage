import type { Project, Community, CommunityDetailResponse } from "@/schemas";

export const getMockProject = (overrides?: Partial<Project>): Project => ({
  id: "proj-human-ai",
  name: "Human AI Futures",
  description: "Exploring the intersection of humanity and artificial intelligence",
  signal_count: 1247,
  community_count: 24,
  created_at: "2024-01-01T00:00:00Z",
  updated_at: "2024-03-09T14:20:00Z",
  ...overrides,
});

export const getMockCommunity = (
  overrides?: Partial<Community>
): Community => ({
  id: "comm-ethics",
  name: "Ethics & Regulation",
  level: 0,
  signal_count: 121,
  sub_community_count: 8,
  parent_community_id: null,
  thumbnail_urls: [
    "/images/thumb-001.png",
    "/images/thumb-002.png",
    "/images/thumb-003.png",
    "/images/thumb-004.png",
  ],
  description:
    "Exploring the ethical frameworks, policy debates, and regulatory approaches shaping how AI technologies are governed worldwide.",
  hero_image: null,
  hero_image_prompt: null,
  entity_count: 47,
  dominant_topics: ["ai_regulation", "ethics", "policy", "governance"],
  dominant_entity_types: ["ORGANIZATION", "PERSON", "TECHNOLOGY"],
  dominant_relationship_types: ["REGULATES", "CREATED_BY", "COMPETES_WITH"],
  source_domains: ["techcrunch.com", "wired.com", "arxiv.org", "reuters.com"],
  source_diversity: 4,
  temporal_span_start: "2024-01-15T00:00:00Z",
  temporal_span_end: "2025-03-01T00:00:00Z",
  findings: [
    "Regulatory frameworks are converging around risk-based approaches across major jurisdictions",
    "Industry self-regulation efforts are accelerating in response to proposed legislation",
    "Academic research on AI safety is increasingly influencing policy discussions",
  ],
  rank: 0.87,
  rank_explanation: "High signal density with strong cross-entity connections and active policy developments",
  activity_trend: "increasing",
  modularity_score: 0.72,
  cohesion_score: 0.85,
  stability_score: 0.64,
  predecessor_community_id: null,
  created_at: "2024-01-20T10:00:00Z",
  updated_at: "2025-03-01T14:30:00Z",
  ...overrides,
});

export const MOCK_PROJECTS: Project[] = [
  getMockProject({
    id: "proj-human-ai",
    name: "Human AI Futures",
    signal_count: 1247,
    community_count: 24,
  }),
  getMockProject({
    id: "proj-climate",
    name: "Climate & Sustainability",
    description: "Tracking climate technology, policy, and investment signals",
    signal_count: 832,
    community_count: 18,
    created_at: "2024-02-15T00:00:00Z",
    updated_at: "2024-03-08T10:00:00Z",
  }),
];

export const MOCK_COMMUNITIES: Community[] = [
  getMockCommunity({
    id: "comm-ethics",
    name: "Ethics & Regulation",
    signal_count: 121,
    sub_community_count: 11,
  }),
  getMockCommunity({
    id: "comm-llm",
    name: "Large Language Models",
    signal_count: 245,
    sub_community_count: 5,
    thumbnail_urls: ["/images/thumb-010.png", "/images/thumb-011.png"],
  }),
  getMockCommunity({
    id: "comm-robotics",
    name: "Robotics & Embodied AI",
    signal_count: 67,
    sub_community_count: 0,
    thumbnail_urls: ["/images/thumb-020.png"],
  }),
  getMockCommunity({
    id: "comm-biotech",
    name: "Biotechnology & Gene Editing",
    signal_count: 89,
    sub_community_count: 3,
  }),
  getMockCommunity({
    id: "comm-quantum",
    name: "Quantum Computing",
    signal_count: 42,
    sub_community_count: 0,
    thumbnail_urls: [],
  }),
  getMockCommunity({
    id: "comm-climate-tech",
    name: "Climate Technology",
    signal_count: 156,
    sub_community_count: 6,
  }),
];

export const getMockCommunityDetailResponse = (
  overrides?: Partial<CommunityDetailResponse>
): CommunityDetailResponse => ({
  ...getMockCommunity(),
  sub_communities: [
    getMockCommunity({
      id: "comm-eu-ai-act",
      name: "EU AI Act",
      level: 1,
      signal_count: 34,
      sub_community_count: 0,
      parent_community_id: "comm-ethics",
    }),
    getMockCommunity({
      id: "comm-bias-fairness",
      name: "Bias & Fairness",
      level: 1,
      signal_count: 28,
      sub_community_count: 0,
      parent_community_id: "comm-ethics",
    }),
    getMockCommunity({
      id: "comm-safety-alignment",
      name: "Safety & Alignment",
      level: 1,
      signal_count: 45,
      sub_community_count: 2,
      parent_community_id: "comm-ethics",
    }),
  ],
  ...overrides,
});

export const MOCK_SUB_COMMUNITIES: Community[] = [
  getMockCommunity({
    id: "comm-eu-ai-act",
    name: "EU AI Act",
    level: 1,
    signal_count: 34,
    sub_community_count: 0,
    parent_community_id: "comm-ethics",
  }),
  getMockCommunity({
    id: "comm-bias-fairness",
    name: "Bias & Fairness",
    level: 1,
    signal_count: 28,
    sub_community_count: 0,
    parent_community_id: "comm-ethics",
  }),
  getMockCommunity({
    id: "comm-safety-alignment",
    name: "Safety & Alignment",
    level: 1,
    signal_count: 45,
    sub_community_count: 2,
    parent_community_id: "comm-ethics",
  }),
];
