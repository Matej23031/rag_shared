from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed runtime settings for database, Qdrant, and OpenAI access."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://stayquery:stayquery@localhost:5432/stayquery"
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "stayquery_docs"

    openai_api_key: str | None = Field(default=None)
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dimension: int = 1536
    openai_timeout_seconds: int = 60

    aminess_api_base_url: str | None = Field(default=None)
    aminess_api_client_id: str | None = Field(default=None)
    aminess_api_client_key: str | None = Field(default=None)
    aminess_api_key: str | None = Field(default=None)
    aminess_api_listing_path: str = "/api/v1/knowledge-base/listing"
    aminess_api_item_path: str = "/api/v1/knowledge-base/item"
    aminess_api_timeout_seconds: int = 30

    sql_top_k: int = 8
    vector_top_k: int = 8
    hybrid_top_k: int = 10
    
@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once so all app layers use the same configuration values."""

    return Settings()
