"""trailmate-embedder: turns text into vectors with a local sentence-transformers model."""


def main() -> None:
    """`trailmate-embedder`: serve the API on the configured host and port."""
    import uvicorn

    from trailmate_embedder.config import get_settings

    settings = get_settings()
    uvicorn.run("trailmate_embedder.api:app", host=settings.host, port=settings.port)
