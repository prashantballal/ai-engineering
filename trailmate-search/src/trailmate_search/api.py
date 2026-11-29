"""HTTP API: POST /search returns similarity-ranked trails. GET /health reports the index.

Run:  uv run trailmate-search      (http://127.0.0.1:8002, docs at /docs)
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from trailmate_observability import RequestIdMiddleware, configure_logging, get_logger

from trailmate_search.config import Settings, get_settings
from trailmate_search.embedder_client import EmbedderClient
from trailmate_search.models import SearchRequest, SearchResponse
from trailmate_search.repository import ChunkRepository, InMemoryRepository, PgvectorRepository
from trailmate_search.service import SearchService

log = get_logger("trailmate.search")


async def open_repository(settings: Settings) -> ChunkRepository:
    if settings.search_backend == "memory":
        return InMemoryRepository.from_index_dir(settings.index_dir)
    if not settings.database_url:
        raise RuntimeError("SEARCH_BACKEND=pgvector needs DATABASE_URL (or use =memory)")
    repository = PgvectorRepository(settings.database_url)
    await repository.open()
    return repository


def get_service(request: Request) -> SearchService:
    service: SearchService = request.app.state.service
    return service


ServiceDep = Annotated[SearchService, Depends(get_service)]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging("trailmate-search", settings.log_level, json=settings.log_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        repository = await open_repository(settings)
        embedder = EmbedderClient(settings.embedder_url)
        app.state.repository = repository
        app.state.service = SearchService(
            embedder, repository, settings.candidates, settings.rerank
        )
        yield
        await embedder.close()
        await repository.close()

    app = FastAPI(title="TrailMate search", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)

    @app.get("/health")
    async def health(request: Request) -> dict[str, Any]:
        chunks = await request.app.state.repository.count()
        return {"status": "ok", "backend": settings.search_backend, "chunks": chunks}

    @app.post("/search")
    async def search(body: SearchRequest, service: ServiceDep) -> SearchResponse:
        response = await service.search(body.query, body.k)
        log.info(  # metadata only: the query text is the user's words, so it stays out
            "search",
            query_chars=len(body.query),
            k=body.k,
            results=[r.trail_id for r in response.results],
            took_ms=response.took_ms,
        )
        return response

    return app


app = create_app()
