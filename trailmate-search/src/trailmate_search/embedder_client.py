"""Calls trailmate-embedder for the query vector and the rerank scores.

Each call forwards the current request's X-Request-ID (Phase 4), so the embedder's log
lines carry the same id as the search and agent lines for that chat message.
"""

import httpx
from trailmate_observability import outgoing_headers


class EmbedderClient:
    def __init__(
        self,
        base_url: str,
        timeout: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout, transport=transport)

    async def embed_query(self, text: str) -> list[float]:
        # input_type "query": the embedder adds a query prefix for models that need one
        response = await self._client.post(
            "/embed", json={"texts": [text], "input_type": "query"}, headers=outgoing_headers()
        )
        response.raise_for_status()
        vector: list[float] = response.json()["embeddings"][0]
        return vector

    async def rerank(self, query: str, documents: list[str]) -> list[float]:
        response = await self._client.post(
            "/rerank", json={"query": query, "documents": documents}, headers=outgoing_headers()
        )
        response.raise_for_status()
        scores: list[float] = response.json()["scores"]
        return scores

    async def close(self) -> None:
        await self._client.aclose()
