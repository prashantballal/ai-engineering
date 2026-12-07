"""Day 3: how tiers become chat-model clients pointed at the LiteLLM proxy."""

from langchain_core.messages import AIMessage, AIMessageChunk

from trailmate_workflow.config import Settings
from trailmate_workflow.llm import make_chat_model, make_reply_models, model_name_from


def test_make_chat_model_targets_proxy_tier() -> None:
    model = make_chat_model("smart", Settings(_env_file=None))

    assert model.model_name == "smart"  # the TIER name; LiteLLM maps it to a real model
    assert model.openai_api_base == "http://127.0.0.1:4000/v1"
    assert (model.max_tokens, model.max_retries) == (300, 1)


def test_paths_map_to_tiers_from_settings() -> None:
    models = make_reply_models(Settings(_env_file=None, trail_tier="fast", general_tier="smart"))

    assert (models.trail.tier, models.general.tier) == ("fast", "smart")


def test_api_key_falls_back_to_master_key(monkeypatch) -> None:
    monkeypatch.delenv("LITELLM_API_KEY", raising=False)
    monkeypatch.setenv("LITELLM_MASTER_KEY", "test-key-not-secret")

    model = make_chat_model("fast", Settings(_env_file=None))

    assert model.openai_api_key.get_secret_value() == "test-key-not-secret"


def test_model_name_from_reads_metadata() -> None:
    message = AIMessage("x", response_metadata={"model_name": "ollama_chat/qwen3:4b-instruct"})

    assert model_name_from(message) == "ollama_chat/qwen3:4b-instruct"
    assert model_name_from(AIMessage("x")) is None


def test_make_chat_model_asks_for_response_headers() -> None:
    # LiteLLM names the deployment that answered only in a response header (below).
    assert make_chat_model("smart", Settings(_env_file=None)).include_response_headers is True


def test_model_name_from_prefers_litellm_deployment_header() -> None:
    # LiteLLM 1.110 rewrites the body's `model` to the alias we requested ("smart") unless
    # it fell back, and reports the real deployment in `x-litellm-model-name`.
    message = AIMessage(
        "x",
        response_metadata={
            "model_name": "smart",
            "headers": {"x-litellm-model-name": "ollama_chat/qwen3:4b-instruct"},
        },
    )

    assert model_name_from(message) == "ollama_chat/qwen3:4b-instruct"


def test_model_name_from_survives_streamed_chunks_being_added() -> None:
    # When streaming, the headers arrive on the first chunk only; the reply node adds the
    # chunks together (`full + chunk`), and the header must still be there afterwards.
    first = AIMessageChunk(
        "Hel", response_metadata={"headers": {"x-litellm-model-name": "ollama_chat/llama3.2:1b"}}
    )
    last = AIMessageChunk("lo", response_metadata={"model_name": "smart"})

    assert model_name_from(first + last) == "ollama_chat/llama3.2:1b"


def test_model_name_from_falls_back_to_body_model_without_the_header() -> None:
    message = AIMessage("x", response_metadata={"model_name": "smart", "headers": {}})

    assert model_name_from(message) == "smart"
