"""Settings, from the environment or a local .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]  # ai-engineering/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    embedder_url: str = "http://127.0.0.1:8001"
    # pgvector: the real thing (DATABASE_URL). memory: the same search over the JSONL index
    # that `trailmate-ingest --target jsonl` writes, for machines without pgvector.
    search_backend: Literal["pgvector", "memory"] = "pgvector"
    database_url: str = ""
    index_dir: Path = ROOT / "data/index"
    candidates: int = 15  # chunks fetched before keeping the best one per trail
    # Stage 2: re-score the candidates with the embedder's cross-encoder (POST /rerank).
    # Validated on the test queries: hit@1 6/10 without it, 10/10 with it.
    rerank: bool = True
    host: str = "127.0.0.1"
    port: int = 8002
    log_level: str = "INFO"
    log_json: bool = True  # false: colored console lines for local reading


@lru_cache
def get_settings() -> Settings:
    return Settings()
