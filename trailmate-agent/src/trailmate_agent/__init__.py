"""trailmate-agent: Phase 1's graph with its rule-based router replaced by a tool-using agent."""


def main() -> None:
    """`trailmate-agent`: serve the API and the chat UI (http://127.0.0.1:8010)."""
    import uvicorn

    from trailmate_agent.config import get_settings

    settings = get_settings()
    uvicorn.run("trailmate_agent.api:app", host=settings.host, port=settings.port)
