"""The HTTP contract, with a fake model: fast, and no download needed."""

import hashlib
import math
from contextlib import asynccontextmanager

import httpx
import pytest

from trailmate_embedder.api import create_app
from trailmate_embedder.config import Settings


class FakeEmbedder:
    """Deterministic 8-dimensional unit vectors derived from a hash of the text."""

    model_name = "fake-model"
    dimensions = 8

    def __init__(self, model_name: str = "fake-model") -> None:
        self.calls: list[list[str]] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts)
        vectors = []
        for text in texts:
            raw = [b - 128 for b in hashlib.sha256(text.encode()).digest()[: self.dimensions]]
            norm = math.sqrt(sum(x * x for x in raw)) or 1.0
            vectors.append([x / norm for x in raw])
        return vectors


class FakeReranker:
    """Scores a document by how many of the query's words it contains."""

    model_name = "fake-reranker"

    def score(self, query: str, documents: list[str]) -> list[float]:
        words = set(query.lower().split())
        return [float(len(words & set(d.lower().split()))) for d in documents]


@asynccontextmanager
async def client(settings: Settings | None = None):
    fake = FakeEmbedder()
    app = create_app(settings or Settings(_env_file=None))
    app.state.embedder = fake  # ASGITransport does not run the lifespan
    app.state.reranker = FakeReranker()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c, fake


@pytest.mark.anyio
async def test_embed_returns_one_unit_vector_per_text() -> None:
    async with client() as (c, _):
        body = (await c.post("/embed", json={"texts": ["easy lake hike", "steep summit"]})).json()

    assert body["model"] == "fake-model" and body["dimensions"] == 8
    assert len(body["embeddings"]) == 2
    for vector in body["embeddings"]:
        assert len(vector) == 8
        assert math.isclose(sum(x * x for x in vector), 1.0, rel_tol=1e-6)


@pytest.mark.anyio
async def test_same_text_same_vector() -> None:
    async with client() as (c, _):
        body = (await c.post("/embed", json={"texts": ["waterfall", "waterfall"]})).json()

    assert body["embeddings"][0] == body["embeddings"][1]


@pytest.mark.anyio
async def test_query_prefix_is_applied_only_to_queries() -> None:
    settings = Settings(_env_file=None, query_prefix="query: ", document_prefix="passage: ")
    async with client(settings) as (c, fake):
        await c.post("/embed", json={"texts": ["a"], "input_type": "query"})
        await c.post("/embed", json={"texts": ["b"]})

    assert fake.calls == [["query: a"], ["passage: b"]]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "body",
    [{}, {"texts": []}, {"texts": [""]}, {"texts": ["x"], "input_type": "other"}],
)
async def test_bad_requests_are_rejected(body: dict) -> None:
    async with client() as (c, _):
        assert (await c.post("/embed", json=body)).status_code == 422


@pytest.mark.anyio
async def test_batch_limit() -> None:
    async with client(Settings(_env_file=None, max_texts=2)) as (c, _):
        response = await c.post("/embed", json={"texts": ["a", "b", "c"]})

    assert response.status_code == 422


@pytest.mark.anyio
async def test_health_names_the_model() -> None:
    async with client() as (c, _):
        assert (await c.get("/health")).json() == {
            "status": "ok",
            "model": "fake-model",
            "dimensions": 8,
            "reranker": "fake-reranker",
        }


@pytest.mark.anyio
async def test_rerank_scores_each_document_in_order() -> None:
    async with client() as (c, _):
        body = (
            await c.post(
                "/rerank",
                json={
                    "query": "quiet waterfall",
                    "documents": ["busy beach", "quiet waterfall view"],
                },
            )
        ).json()

    assert body == {"model": "fake-reranker", "scores": [0.0, 2.0]}


@pytest.mark.anyio
async def test_rerank_needs_documents() -> None:
    async with client() as (c, _):
        response = await c.post("/rerank", json={"query": "x", "documents": []})

    assert response.status_code == 422


@pytest.mark.anyio
async def test_embed_logs_metadata_under_the_callers_request_id(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Phase 4: the embedder's lines join the agent's and search's under one id."""
    import json

    async with client() as (c, _):
        r = await c.post(
            "/embed",
            json={"texts": ["private words"], "input_type": "query"},
            headers={"X-Request-ID": "abcdef0123456789"},
        )
    assert r.headers["X-Request-ID"] == "abcdef0123456789"
    records = [json.loads(x) for x in capsys.readouterr().out.splitlines() if x.startswith("{")]
    embed = next(rec for rec in records if rec["event"] == "embed")
    assert embed["request_id"] == "abcdef0123456789"
    assert embed["texts"] == 1 and embed["input_type"] == "query"
    assert "private words" not in json.dumps(records)  # metadata only, never the text
