"""The HTTP contract. trailmate-search-java implements exactly the same shapes."""

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    k: int = Field(default=3, ge=1, le=10)  # distinct trails to return


class TrailResult(BaseModel):
    trail_id: str
    name: str
    tagline: str
    score: float  # the ranking score: the reranker's score, or `similarity` if reranking is off
    similarity: float  # cosine similarity of the best-matching chunk: 1 = same meaning
    matched_section: str  # which section of the trail matched best
    snippet: str  # that section's text
    difficulty: str | None
    distance_km: float | None
    elevation_gain_m: float | None
    best_for: str | None
    dogs_allowed: str | None


class SearchResponse(BaseModel):
    query: str
    results: list[TrailResult]
    took_ms: float
