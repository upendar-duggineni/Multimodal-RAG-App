from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Multimodal RAG API"
    environment: str = "development"
    frontend_origins: str = "http://localhost:5173"

    gemini_api_key: str = ""
    gemini_embedding_model: str = "gemini-embedding-2"
    embedding_dimensions: int = 768

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"

    mongodb_uri: str = ""
    mongodb_database: str = "rag_assignment"
    mongodb_collection: str = "items"
    mongodb_vector_index: str = "vector_index"

    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "ap-south-1"
    s3_bucket: str = ""
    s3_user_prefix: str = "rag-demo/your-name/"

    # Atlas cosine scores are normalised to (1 + cosine) / 2, so 0.5 means
    # "unrelated". Tune both values with `python -m scripts.tune_threshold`.
    similarity_threshold: float = 0.45  # text / pdf matches
    media_similarity_threshold: float = 0.45  # image / audio / video matches

    # Attachment search between files of the same kind (audio-to-audio,
    # video-to-video) scores far higher than text-to-media: a cat meow vs a
    # lion roar is ~0.88, horse whinny vs lion ~0.93, lion vs lion >= 0.939.
    # These have no reranker, so they need their own, much higher cutoffs.
    # The audio gap is narrow (0.927 vs 0.939): re-tune as you add clips.
    audio_match_threshold: float = 0.933
    video_match_threshold: float = 0.91

    # Claude reranker (second stage, see app/services/reranker.py).
    rerank_enabled: bool = True
    rerank_model: str = ""  # empty = use anthropic_model
    rerank_max_candidates: int = 12

    # Claude writes a caption for each uploaded image (app/services/captions.py).
    auto_caption_images: bool = True
    max_files_per_type: int = 20
    retention_days: int = 7
    max_text_bytes: int = 1_048_576
    max_pdf_bytes: int = 10_485_760
    max_image_bytes: int = 5_242_880
    max_audio_bytes: int = 10_485_760
    max_video_bytes: int = 20_971_520
    max_pdf_pages: int = 50
    max_audio_seconds: int = 60
    max_video_seconds: int = 30

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
