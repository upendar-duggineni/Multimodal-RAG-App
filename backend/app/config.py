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

    similarity_threshold: float = 0.45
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
