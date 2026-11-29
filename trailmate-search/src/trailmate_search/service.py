"""Search = embed the query, fetch the nearest chunks, rerank them, keep the best per trail."""

import time
from typing import Protocol

from trailmate_search.models import SearchResponse, TrailResult
from trailmate_search.repository import ChunkRepository
from trailmate_search.retrieval import best_chunk_per_trail, rescored


class QueryEmbedder(Protocol):
    async def embed_query(self, text: str) -> list[float]: ...

    async def rerank(self, query: str, documents: list[str]) -> list[float]: ...


class SearchService:
    def __init__(self, embedder: QueryEmbedder, repository: ChunkRepository,
                 candidates: int = 15, rerank: bool = True) -> None:  # fmt: skip
        self._embedder = embedder
        self._repository = repository
        self._candidates = candidates
        self._rerank = rerank

    async def search(self, query: str, k: int) -> SearchResponse:
        started = time.perf_counter()
        vector = await self._embedder.embed_query(query)
        hits = await self._repository.nearest(vector, max(self._candidates, k))
        if self._rerank and hits:
            scores = await self._embedder.rerank(query, [hit.embedded_text for hit in hits])
            hits = rescored(hits, scores)
        results = [
            TrailResult(
                trail_id=hit.trail_id,
                score=round(hit.score, 4),
                similarity=round(hit.similarity, 4),
                matched_section=hit.section,
                snippet=hit.content,
                **hit.trail,  # type: ignore[arg-type]
            )
            for hit in best_chunk_per_trail(hits, k)
        ]
        took_ms = round((time.perf_counter() - started) * 1000, 1)
        return SearchResponse(query=query, results=results, took_ms=took_ms)
