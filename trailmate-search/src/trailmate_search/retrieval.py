"""Retrieval policy: many chunks in, a few distinct trails out.

Two stages. Vector search is fast but compares whole-text summaries, so it struggles with
phrases like "not too crowded". A cross-encoder reads the query and a chunk together, so
it ranks better, but it is too slow to run over everything. So: vectors pick ~15
candidate chunks, the cross-encoder re-orders them, then we keep one chunk per trail.


A query about waterfalls can match the Overview, Details and Trail Notes of the same trail.
Returning three chunks of one trail would hide the alternatives, so we fetch more chunks
than we need, keep only the best chunk of each trail, and return the top `k` trails.
"""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class ChunkHit:
    trail_id: str
    section: str
    content: str
    embedded_text: str  # the labelled text that was embedded: what the reranker reads
    score: float  # the ranking score (the rerank score once reranked)
    similarity: float  # cosine similarity from the vector search
    trail: dict[str, object]  # the trail's columns: name, tagline, difficulty, ...


def rescored(hits: list[ChunkHit], scores: list[float]) -> list[ChunkHit]:
    """The same hits, with the reranker's scores as their ranking scores."""
    return [replace(hit, score=score) for hit, score in zip(hits, scores, strict=True)]


def best_chunk_per_trail(hits: list[ChunkHit], k: int) -> list[ChunkHit]:
    best: dict[str, ChunkHit] = {}
    for hit in sorted(hits, key=lambda h: h.score, reverse=True):
        best.setdefault(hit.trail_id, hit)  # the first one seen is the highest-scoring
    return list(best.values())[:k]
