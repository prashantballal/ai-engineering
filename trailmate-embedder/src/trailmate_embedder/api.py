"""HTTP API: POST /embed turns texts into vectors; POST /rerank scores passages for a query.

Run:  uv run trailmate-embedder        (http://127.0.0.1:8001, docs at /docs)
"""

import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from trailmate_observability import RequestIdMiddleware, configure_logging, get_logger

from trailmate_embedder.config import Settings, get_settings
from trailmate_embedder.model import (
    CrossEncoderReranker,
    Embedder,
    Reranker,
    SentenceTransformerEmbedder,
)

log = get_logger("trailmate.embedder")


class EmbedRequest(BaseModel):
    texts: list[Annotated[str, Field(min_length=1, max_length=8000)]] = Field(min_length=1)
    # "query" for a search question, "document" for content being indexed. Only matters
    # for models that use different prefixes for the two (see Settings).
    input_type: Literal["query", "document"] = "document"


class EmbedResponse(BaseModel):
    model: str
    dimensions: int
    embeddings: list[list[float]]


class RerankRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    documents: list[Annotated[str, Field(min_length=1, max_length=8000)]] = Field(min_length=1)


class RerankResponse(BaseModel):
    model: str
    scores: list[float]  # same order as `documents`


def get_embedder(request: Request) -> Embedder:
    embedder: Embedder = request.app.state.embedder
    return embedder


EmbedderDep = Annotated[Embedder, Depends(get_embedder)]


def get_reranker(request: Request) -> Reranker:
    reranker: Reranker = request.app.state.reranker
    return reranker


RerankerDep = Annotated[Reranker, Depends(get_reranker)]


def create_app(
    settings: Settings | None = None,
    load_embedder: Callable[[str], Embedder] = SentenceTransformerEmbedder,
    load_reranker: Callable[[str], Reranker] = CrossEncoderReranker,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging("trailmate-embedder", settings.log_level, json=settings.log_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.embedder = load_embedder(settings.model)  # both loaded once, at startup
        app.state.reranker = load_reranker(settings.reranker)
        yield

    app = FastAPI(title="TrailMate embedder", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)

    @app.get("/health")
    def health(embedder: EmbedderDep, reranker: RerankerDep) -> dict[str, str | int]:
        return {
            "status": "ok",
            "model": embedder.model_name,
            "dimensions": embedder.dimensions,
            "reranker": reranker.model_name,
        }

    # A plain `def`, not `async def`: encoding is CPU work, and FastAPI runs sync routes in a
    # thread pool, so a long batch never blocks the event loop.
    @app.post("/embed")
    def embed(body: EmbedRequest, embedder: EmbedderDep) -> EmbedResponse:
        if len(body.texts) > settings.max_texts:
            raise HTTPException(422, f"at most {settings.max_texts} texts per request")
        prefix = settings.query_prefix if body.input_type == "query" else settings.document_prefix
        started = time.perf_counter()
        vectors = embedder.embed([prefix + text for text in body.texts])
        log.info(
            "embed",
            texts=len(body.texts),
            input_type=body.input_type,
            ms=round((time.perf_counter() - started) * 1000, 1),
        )
        return EmbedResponse(
            model=embedder.model_name, dimensions=embedder.dimensions, embeddings=vectors
        )

    @app.post("/rerank")
    def rerank(body: RerankRequest, reranker: RerankerDep) -> RerankResponse:
        if len(body.documents) > settings.max_texts:
            raise HTTPException(422, f"at most {settings.max_texts} documents per request")
        started = time.perf_counter()
        scores = reranker.score(body.query, body.documents)
        log.info(
            "rerank",
            documents=len(body.documents),
            ms=round((time.perf_counter() - started) * 1000, 1),
        )
        return RerankResponse(model=reranker.model_name, scores=scores)

    return app


app = create_app()
