from pathlib import Path

from pydantic_settings import BaseSettings

_MONOREPO_ENV_FILE = str(
    Path(__file__).resolve().parent.parent.parent.parent / ".env"
)

_SHARED_CONFIG = {"env_file": _MONOREPO_ENV_FILE, "extra": "ignore"}


class Neo4jSettings(BaseSettings):
    uri: str = "bolt://localhost:7687"
    user: str = "neo4j"
    password: str = "forage-dev-password"

    model_config = {"env_prefix": "NEO4J_", **_SHARED_CONFIG}


class LLMSettings(BaseSettings):
    default_model: str = "anthropic/claude-haiku-4-5-20251001"
    long_context_model: str = "gemini/gemini-2.5-flash"
    relationship_model: str = "anthropic/claude-sonnet-4-6"
    verification_model: str = "anthropic/claude-sonnet-4-6"
    implications_model: str = "anthropic/claude-sonnet-4-6"

    anthropic_api_key: str = ""
    openai_api_key: str = ""
    google_api_key: str = ""

    structuring_timeout_seconds: int = 60
    entity_extraction_timeout_seconds: int = 120

    model_config = {"env_prefix": "LLM_", **_SHARED_CONFIG}


class WorkerSettings(BaseSettings):
    poll_interval_seconds: float = 2.0
    max_retries: int = 1
    dlq_sweep_interval_seconds: float = 300.0
    max_concurrent_signals: int = 10
    stuck_signal_ttl_minutes: int = 30
    stuck_signal_sweep_interval_seconds: float = 120.0
    community_detection_interval_seconds: float = 600.0

    model_config = {"env_prefix": "WORKER_", **_SHARED_CONFIG}


class PipelineSettings(BaseSettings):
    verification_threshold_words: int = 100
    global_quality_floor_words: int = 30
    content_dedup_word_count: int = 500
    community_detection_signal_threshold: int = 5
    edge_pruning_signal_count_low: int = 1000
    edge_pruning_signal_count_high: int = 10000
    max_cluster_size: int = 10
    entity_extraction_mode: str = "hybrid"
    gliner_model_name: str = "urchade/gliner_medium-v2.1"
    gliner_confidence_threshold: float = 0.4
    gliner_chunk_size_words: int = 300
    gliner_chunk_overlap_words: int = 50
    entity_similarity_threshold: float = 0.85
    leiden_resolution: float = 1.5
    leiden_max_levels: int = 3
    min_community_size: int = 3
    min_community_signal_count: int = 3
    graph_linking_chunk_size_words: int = 15000
    graph_linking_chunk_overlap_words: int = 500

    model_config = {"env_prefix": "PIPELINE_", **_SHARED_CONFIG}


class ImageGenerationSettings(BaseSettings):
    model: str = "gemini-2.5-flash-image"
    output_dir: str = "data/hero-images"

    model_config = {"env_prefix": "IMAGE_GEN_", **_SHARED_CONFIG}


class Settings(BaseSettings):
    neo4j: Neo4jSettings = Neo4jSettings()
    llm: LLMSettings = LLMSettings()
    worker: WorkerSettings = WorkerSettings()
    pipeline: PipelineSettings = PipelineSettings()
    image_generation: ImageGenerationSettings = ImageGenerationSettings()

    brightdata_api_key: str = ""

    debug: bool = False
    log_level: str = "INFO"
    extracted_content_path: str = "/data/extracted"
