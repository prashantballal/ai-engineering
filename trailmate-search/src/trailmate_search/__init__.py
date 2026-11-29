"""trailmate-search: semantic search over the trail dataset (FastAPI + pgvector)."""


def main() -> None:
    """`trailmate-search`: serve the API on the configured host and port."""
    import uvicorn

    from trailmate_search.config import get_settings

    settings = get_settings()
    uvicorn.run("trailmate_search.api:app", host=settings.host, port=settings.port)
