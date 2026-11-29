"""The agent's chat model: a tier on the Phase 1 LiteLLM proxy, as in Phase 1."""

from langchain_openai import ChatOpenAI

from trailmate_agent.config import Settings


def make_chat_model(settings: Settings) -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.agent_tier,
        base_url=settings.litellm_base_url,
        api_key=settings.litellm_api_key,
        timeout=settings.model_timeout_s,
        max_retries=settings.model_max_retries,
        max_tokens=settings.model_max_tokens,  # type: ignore[call-arg]
        temperature=settings.model_temperature,
    )
