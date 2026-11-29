"""Settings, read from EMBEDDER_* environment variables or a local .env file."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EMBEDDER_", env_file=".env", extra="ignore")

    # 384 dimensions, ~90 MB, fast on a laptop CPU. Changing it changes the vector size,
    # so the database column (vector(384)) and every stored embedding must change with it.
    model: str = "sentence-transformers/all-MiniLM-L6-v2"
    # A cross-encoder reads a query and a passage TOGETHER and scores how well they match.
    # Slower than comparing vectors, so search uses it only to re-order its top candidates.
    reranker: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    host: str = "127.0.0.1"
    port: int = 8001
    log_level: str = "INFO"
    log_json: bool = True  # false: colored console lines for local reading
    max_texts: int = 64  # per request
    # Some models want a different prefix for questions and for documents (e5, bge).
    # all-MiniLM-L6-v2 doesn't, so both default to nothing.
    query_prefix: str = ""
    document_prefix: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
