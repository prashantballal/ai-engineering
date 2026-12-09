"""Settings, read from the environment or a local .env file (the environment wins)."""

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]  # ai-engineering/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    log_level: str = "INFO"
    log_json: bool = True  # false: colored console lines for local reading
    host: str = "127.0.0.1"
    port: int = 8010

    # The model, through the Phase 1 LiteLLM proxy. Tool calling needs the better tier.
    litellm_base_url: str = "http://127.0.0.1:4000/v1"
    litellm_api_key: SecretStr = Field(
        default=SecretStr("no-key"),
        validation_alias=AliasChoices("LITELLM_API_KEY", "LITELLM_MASTER_KEY"),
    )
    agent_tier: str = "smart"
    model_timeout_s: float = 60.0
    model_max_retries: int = 1
    model_max_tokens: int = 400
    model_temperature: float = 0.2  # decisions should be steady; a little variety in wording

    # The Phase 2 search service, used as the agent's tool.
    search_url: str = "http://127.0.0.1:8002"
    search_k: int = 3
    max_searches: int = 2  # per user message; after that the agent must answer
    # Two top results whose ranking scores differ by less than this are a "close call",
    # and the agent is told to explain the difference and let the user choose.
    close_call_margin: float = 1.0

    max_input_chars: int = 1000
    stream_holdback_chars: int = 48
    history_messages: int = 12  # earlier messages of the conversation sent to the model
    # Where conversations are saved (SQLite), so the chat page's history survives restarts.
    # ":memory:" keeps them in this process only (the tests use that).
    conversations_db: str = str(ROOT / "data/agent/conversations.sqlite3")
    # Langfuse's address, for the chat page's "View in Langfuse" links. The same variable the
    # Langfuse client reads; the links appear only while tracing is on.
    langfuse_base_url: str = Field(default="", validation_alias="LANGFUSE_BASE_URL")


@lru_cache
def get_settings() -> Settings:
    return Settings()
