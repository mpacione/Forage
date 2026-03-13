import type { SignalCard, SignalDetailResponse, SearchResultItem, RelatedSignalSummary } from "@/schemas";

export const getMockRelatedSignalSummary = (
  overrides?: Partial<RelatedSignalSummary>
): RelatedSignalSummary => ({
  signal_id: "sig-related-001",
  title: "Related: AI Safety Standards Emerging",
  relationship_type: "shared_entity",
  strength: 0.75,
  shared_entities: ["ent-openai", "ent-eu"],
  ...overrides,
});

export const getMockSignalCard = (
  overrides?: Partial<SignalCard>
): SignalCard => ({
  title: "The Future of AI Regulation in Europe",
  subtitle: "How the EU AI Act will reshape the tech industry",
  source_domain: "techcrunch.com",
  source_url: "https://techcrunch.com/2024/01/15/eu-ai-act",
  date: "2024-01-15",
  hero_image: "/data/hero-images/abc123.png",
  hero_image_prompt: null,
  topics: ["artificial_intelligence", "regulation", "europe"],
  sentiment: { polarity: 0.3, confidence: 0.85 },
  signal_strength: 0.78,
  maturity: "emerging",
  signal_horizon_type: "emerging_pattern",
  effective_freshness: 0.9,
  description:
    "The European Union's AI Act represents the most comprehensive attempt to regulate artificial intelligence globally.",
  implications:
    "This regulation could set the global standard for AI governance, forcing companies like OpenAI and Google to adapt their products for the European market.",
  author: "Sarah Chen",
  content_type: "news_article",
  shared_by: null,
  related_signals: null,
  novelty_score: 0.65,
  source_diversity_score: null,
  ...overrides,
});

export const getMockSignalDetailResponse = (
  overrides?: Partial<SignalDetailResponse>
): SignalDetailResponse => ({
  signal_id: "sig-abc-123",
  processing_status: "completed",
  card: getMockSignalCard(),
  entity_ids: ["ent-openai", "ent-eu", "ent-google"],
  ...overrides,
});

export const getMockSearchResultItem = (
  overrides?: Partial<SearchResultItem>
): SearchResultItem => ({
  signal_id: "sig-search-1",
  title: "OpenAI Announces New Model",
  description: "OpenAI has released a new language model.",
  topics: ["artificial_intelligence"],
  processing_status: "completed",
  source_domain: "techcrunch.com",
  source_url: "https://techcrunch.com/openai-new-model",
  date: "2024-03-01",
  hero_image: "/data/hero-images/search-1.png",
  ...overrides,
});

export const MOCK_SIGNALS: SignalDetailResponse[] = [
  getMockSignalDetailResponse({
    signal_id: "sig-001",
    card: getMockSignalCard({
      title: "The Future of AI Regulation in Europe",
      source_domain: "techcrunch.com",
      hero_image: "data/hero-images/001.png",
      topics: ["artificial_intelligence", "regulation"],
      related_signals: [
        getMockRelatedSignalSummary({
          signal_id: "sig-002",
          title: "OpenAI Releases GPT-5",
          relationship_type: "shared_entity",
          strength: 0.82,
          shared_entities: ["ent-openai"],
        }),
        getMockRelatedSignalSummary({
          signal_id: "sig-003",
          title: "Quantum Computing Breakthrough at Google",
          relationship_type: "shared_topic",
          strength: 0.45,
          shared_entities: [],
        }),
      ],
    }),
    entity_ids: ["ent-eu", "ent-openai"],
  }),
  getMockSignalDetailResponse({
    signal_id: "sig-002",
    card: getMockSignalCard({
      title: "OpenAI Releases GPT-5",
      subtitle: "Next generation language model",
      description:
        "OpenAI has unveiled GPT-5, its most powerful language model to date, with significant improvements in reasoning and multimodal capabilities.",
      source_domain: "theverge.com",
      source_url: "https://theverge.com/openai-gpt5",
      hero_image: "data/hero-images/002.png",
      topics: ["artificial_intelligence", "language_models"],
      signal_strength: 0.92,
      related_signals: [
        getMockRelatedSignalSummary({
          signal_id: "sig-001",
          title: "The Future of AI Regulation in Europe",
          relationship_type: "shared_entity",
          strength: 0.82,
          shared_entities: ["ent-openai"],
        }),
      ],
    }),
    entity_ids: ["ent-openai", "ent-gpt5", "ent-altman"],
  }),
  getMockSignalDetailResponse({
    signal_id: "sig-003",
    card: getMockSignalCard({
      title: "Quantum Computing Breakthrough at Google",
      description:
        "A team at Google has achieved a major milestone in quantum error correction, bringing practical quantum computing closer to reality.",
      source_domain: "nature.com",
      source_url: "https://nature.com/quantum-google",
      hero_image: null,
      topics: ["quantum_computing", "google"],
      sentiment: { polarity: 0.8, confidence: 0.95 },
    }),
    entity_ids: ["ent-google", "ent-quantum"],
  }),
  getMockSignalDetailResponse({
    signal_id: "sig-004",
    card: getMockSignalCard({
      title: "Climate Tech Investment Surges in 2024",
      subtitle: null,
      description:
        "Global investment in climate technology has reached record levels, with over $50 billion deployed in 2024 alone.",
      source_domain: "bloomberg.com",
      source_url: "https://bloomberg.com/climate-tech",
      hero_image: "data/hero-images/004.png",
      topics: ["climate", "investment", "technology"],
      maturity: "growth",
    }),
    entity_ids: ["ent-climate-fund"],
  }),
  getMockSignalDetailResponse({
    signal_id: "sig-005",
    card: getMockSignalCard({
      title: "CRISPR Gene Therapy Approved for Sickle Cell",
      description:
        "The FDA has granted approval for a CRISPR-based gene therapy to treat sickle cell disease, marking a historic milestone in genetic medicine.",
      source_domain: "statnews.com",
      source_url: "https://statnews.com/crispr-sickle-cell",
      hero_image: "data/hero-images/005.png",
      topics: ["biotechnology", "gene_therapy", "healthcare"],
      signal_strength: 0.88,
      maturity: "emerging",
    }),
    entity_ids: ["ent-crispr", "ent-vertex"],
  }),
];
