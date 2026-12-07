"""trailmate-search: semantic search over the trail dataset (FastAPI + pgvector)."""

import sys


def main() -> None:
    """`trailmate-search`: serve the API on the configured host and port."""
    import uvicorn

    from trailmate_search.config import get_settings

    settings = get_settings()
    # psycopg's async mode (the pgvector pool) can't run on Windows' default
    # ProactorEventLoop; the pool opens lazily, so the service would start and then fail
    # every request with a 500. uvicorn takes a loop factory as "module:callable".
    loop = "asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto"
    uvicorn.run("trailmate_search.api:app", host=settings.host, port=settings.port, loop=loop)
