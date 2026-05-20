from __future__ import annotations

import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://orbital:orbital@db:5432/orbital_takehome"
    anthropic_api_key: str = ""
    upload_dir: str = "uploads"
    max_upload_size: int = 25 * 1024 * 1024  # 25MB
    # Retrieval / embeddings
    embedding_provider: str = "local"  # "local" | "openai"
    embedding_dim: int = 384  # bge-small-en-v1.5 = 384; text-embedding-3-small = 1536
    local_embedding_model: str = "BAAI/bge-small-en-v1.5"
    openai_api_key: str = ""
    openai_embedding_model: str = "text-embedding-3-small"
    retrieval_top_k: int = 6
    chunk_target_chars: int = 1100
    chunk_overlap_lines: int = 2
    # OCR (for scanned PDFs with no text layer)
    ocr_enabled: bool = True
    ocr_language: str = "eng"
    ocr_dpi: int = 300
    ocr_min_chars_per_page: int = 100
    # LLM
    answer_model: str = "anthropic:claude-sonnet-4-6"

    model_config = {"env_file": ".env"}


settings = Settings()

# Ensure the Anthropic API key is available as an environment variable
# so that pydantic-ai's Anthropic integration can pick it up.
if settings.anthropic_api_key:
    os.environ.setdefault("ANTHROPIC_API_KEY", settings.anthropic_api_key)
