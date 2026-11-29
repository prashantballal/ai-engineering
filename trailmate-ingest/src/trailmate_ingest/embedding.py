"""A small client for trailmate-embedder."""

import httpx


class EmbedderClient:
    def __init__(self, base_url: str, timeout: float = 120.0) -> None:
        self._client = httpx.Client(base_url=base_url, timeout=timeout)

    def embed(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            response = self._client.post("/embed", json={"texts": batch, "input_type": "document"})
            response.raise_for_status()
            vectors.extend(response.json()["embeddings"])
        return vectors
