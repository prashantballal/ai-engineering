"""Retrieval policy, the in-memory index, the service and the HTTP contract, with fakes."""

import math
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest

from trailmate_search.api import create_app
from trailmate_search.config import Settings
from trailmate_search.evaluate import PAIRS, QUERIES, evaluate
from trailmate_search.models import SearchResponse, TrailResult
from trailmate_search.repository import InMemoryRepository
from trailmate_search.retrieval import ChunkHit, best_chunk_per_trail
from trailmate_search.service import SearchService

FACTS = {"name": "", "tagline": "", "difficulty": "Easy", "distance_km": 3.0,
         "elevation_gain_m": 10.0, "best_for": "x", "dogs_allowed": "Yes"}  # fmt: skip


def unit(*xs: float) -> list[float]:
    norm = math.sqrt(sum(x * x for x in xs))
    return [x / norm for x in xs]


def chunk(trail_id: str, section: str, vector: list[float]) -> dict[str, object]:
    text = f"{trail_id} {section}"
    return {"trail_id": trail_id, "section": section, "content": text,
            "embedded_text": f"{trail_id} — {section}: {text}", "embedding": vector}  # fmt: skip


def repository() -> InMemoryRepository:
    chunks = [
        chunk("lake", "Overview", unit(1, 0, 0)),
        chunk("lake", "Details", unit(0.9, 0.1, 0)),
        chunk("falls", "Overview", unit(0.7, 0.7, 0)),
        chunk("summit", "Overview", unit(0, 0, 1)),
    ]
    trails = {t: {**FACTS, "trail_id": t, "name": t.title()} for t in ("lake", "falls", "summit")}
    return InMemoryRepository(chunks, trails)


class FakeEmbedder:
    def __init__(self, vector: list[float], rerank_scores: dict[str, float] | None = None) -> None:
        self.vector = vector
        self.rerank_scores = rerank_scores or {}
        self.reranked: list[list[str]] = []

    async def embed_query(self, text: str) -> list[float]:
        return self.vector

    async def rerank(self, query: str, documents: list[str]) -> list[float]:
        self.reranked.append(documents)
        return [self.rerank_scores.get(d.split(" ")[0], 0.0) for d in documents]


def hit(trail_id: str, section: str, score: float) -> ChunkHit:
    return ChunkHit(trail_id, section, "", "", score, score, FACTS)


def test_keeps_only_the_best_chunk_of_each_trail() -> None:
    hits = [hit("a", "Overview", 0.9), hit("a", "Details", 0.8), hit("b", "Notes", 0.85)]

    best = best_chunk_per_trail(hits, k=3)

    assert [(h.trail_id, h.section) for h in best] == [("a", "Overview"), ("b", "Notes")]


def test_returns_at_most_k_trails_in_score_order() -> None:
    hits = [hit(t, "Overview", s) for t, s in [("a", 0.2), ("b", 0.9), ("c", 0.5), ("d", 0.7)]]

    assert [h.trail_id for h in best_chunk_per_trail(hits, k=2)] == ["b", "d"]


@pytest.mark.anyio
async def test_in_memory_index_ranks_by_cosine_similarity() -> None:
    hits = await repository().nearest(unit(1, 0, 0), limit=4)

    assert [h.trail_id for h in hits] == ["lake", "lake", "falls", "summit"]
    assert hits[0].similarity == pytest.approx(1.0)
    assert hits[-1].similarity == pytest.approx(0.0, abs=1e-6)


@pytest.mark.anyio
async def test_search_without_rerank_dedupes_by_trail() -> None:
    service = SearchService(FakeEmbedder(unit(1, 0, 0)), repository(), rerank=False)

    response = await service.search("easy lake", k=3)

    assert [r.trail_id for r in response.results] == ["lake", "falls", "summit"]
    assert response.results[0].matched_section == "Overview"
    assert response.results[0].score == response.results[0].similarity


@pytest.mark.anyio
async def test_rerank_can_change_the_order() -> None:
    embedder = FakeEmbedder(unit(1, 0, 0), rerank_scores={"summit": 5.0, "lake": 1.0})
    service = SearchService(embedder, repository(), rerank=True)

    response = await service.search("big climb", k=2)

    assert [r.trail_id for r in response.results] == ["summit", "lake"]
    assert response.results[0].score == 5.0  # the rerank score ranks...
    assert response.results[0].similarity == pytest.approx(0.0, abs=1e-4)  # ...cosine is kept
    assert embedder.reranked[0][0].startswith("lake — Overview:")  # the labelled text


def test_missing_index_explains_how_to_build_it(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="trailmate-ingest --target jsonl"):
        InMemoryRepository.from_index_dir(tmp_path)


@asynccontextmanager
async def client():
    app = create_app(Settings(_env_file=None, search_backend="memory"))
    app.state.repository = repository()
    app.state.service = SearchService(
        FakeEmbedder(unit(0, 0, 1)), app.state.repository, rerank=False
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.anyio
async def test_search_endpoint_contract() -> None:
    async with client() as c:
        body = (await c.post("/search", json={"query": "snowy summit", "k": 1})).json()

    assert body["query"] == "snowy summit" and isinstance(body["took_ms"], float)
    assert list(body["results"][0]) == [
        "trail_id", "name", "tagline", "score", "similarity", "matched_section", "snippet",
        "difficulty", "distance_km", "elevation_gain_m", "best_for", "dogs_allowed",
    ]  # fmt: skip
    assert body["results"][0]["trail_id"] == "summit"


@pytest.mark.anyio
@pytest.mark.parametrize(
    "body", [{}, {"query": ""}, {"query": "x", "k": 0}, {"query": "x", "k": 11}]
)
async def test_bad_requests_are_rejected(body: dict[str, object]) -> None:
    async with client() as c:
        assert (await c.post("/search", json=body)).status_code == 422


@pytest.mark.anyio
async def test_health_reports_the_index() -> None:
    async with client() as c:
        assert (await c.get("/health")).json() == {"status": "ok", "backend": "memory", "chunks": 4}


@pytest.mark.anyio
async def test_evaluation_scores_hits_and_pairs() -> None:
    expected = {q: sorted(ids)[0] for q, ids in QUERIES}

    async def perfect(query: str, k: int) -> SearchResponse:
        winner = expected.get(query) or next(w for q, w, _ in PAIRS if q == query)
        result = TrailResult(trail_id=winner, score=1, similarity=1, matched_section="Overview",
                             snippet="", **FACTS)  # type: ignore[arg-type]  # fmt: skip
        return SearchResponse(query=query, results=[result], took_ms=0)

    report = await evaluate(perfect)

    assert (report.hit1, report.hit3, report.pairs_ok) == (10, 10, 6)


@pytest.mark.anyio
async def test_the_request_id_is_forwarded_to_the_embedder() -> None:
    """Phase 4: one id ties the search log lines to the embedder's for the same request."""
    from trailmate_observability import REQUEST_ID_HEADER, RequestIdMiddleware

    from trailmate_search.embedder_client import EmbedderClient

    seen: list[str | None] = []

    def embedder(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get(REQUEST_ID_HEADER))
        if request.url.path == "/embed":
            return httpx.Response(200, json={"embeddings": [unit(1, 0, 0)]})
        return httpx.Response(200, json={"scores": [1.0, 0.5, 0.2]})

    client = EmbedderClient("http://embedder", transport=httpx.MockTransport(embedder))
    service = SearchService(client, repository(), candidates=3, rerank=True)

    async def app(scope, receive, send):  # type: ignore[no-untyped-def]
        response = await service.search("lake", 1)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": response.model_dump_json().encode()})

    transport = httpx.ASGITransport(app=RequestIdMiddleware(app))
    async with httpx.AsyncClient(transport=transport, base_url="http://search") as c:
        await c.post("/search", headers={REQUEST_ID_HEADER: "abcdef0123456789"})
    assert seen == ["abcdef0123456789", "abcdef0123456789"]  # /embed, then /rerank
