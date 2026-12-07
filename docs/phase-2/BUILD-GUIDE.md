# Phase 2 build guide: TrailMate vector search, step by step

This guide explains **everything that was built for Phase 2, day by day as the Phase 2 PDF lays it out**, and why each decision was made. It's written so you can rebuild the project from scratch, explain every part of it in the walkthrough, and answer hard questions about it.

## How to use this guide

1. **Read the day's "Read first" links**, in the table at the top of each day.
2. **Read that day's section here** with the code open next to it.
   - Each day has the same parts: goal → steps with the real code → decisions and why → how to verify (real output) → pitfalls → try it yourself → check your understanding.
3. **The code is the final state.** Phase 2 has no per-day diffs (Phase 1 had them). Where a later day changed something, this guide says what it looked like before.
4. **Do the "Try it yourself" exercises** on a copy of a service folder. That's where mastery comes from.
5. **Answer "Check your understanding" out loud** before opening the answers. Those are the questions you'll get in the walkthrough.

To install and run everything, use [RUN-ON-MAC.md](RUN-ON-MAC.md) or [RUN-ON-WINDOWS.md](RUN-ON-WINDOWS.md). For the demo script, use [walkthrough.md](walkthrough.md).

**Phase 2 thesis:** *meaning, not wording.* A question and a trail write-up rarely share the same words, so you compare **vectors** instead of keywords. Then you check, with real test queries, that the system actually tells similar trails apart. You build the search service twice, in Python and in Java, and write down where the two genuinely differ.

> **What was verified, and what wasn't.** The embedder, the ingest job (JSONL target), the Python search service (memory backend) and the evaluation ran live on the build Mac, and the Java tests pass (26/26). **Docker isn't installed on that Mac**, so Postgres + pgvector, `ingest --target postgres`, the Python service's pgvector backend and the Java service against a real database have **never run**. Their SQL is unit-tested with fakes and mocks only. [Closing the pgvector check](#closing-the-pgvector-check) is the 15-minute job that closes that gap.

## Contents

- [The big picture](#the-big-picture): architecture, the life of a search, glossary
- [Day 1: embedding service](#day-1-embedding-service)
- [Day 2: vector search service (Python)](#day-2-vector-search-service-python)
- [Day 3: data ingestion and chunking](#day-3-data-ingestion-and-chunking)
- [Day 4: retrieval tuning and validation](#day-4-retrieval-tuning-and-validation)
- [Day 5: Java fundamentals (guided)](#day-5-java-fundamentals-guided)
- [Day 6: Java search service (guided build)](#day-6-java-search-service-guided-build)
- [Definition of Done: evidence](#definition-of-done-evidence)
- [Appendix: cheat sheet, closing the pgvector check, mastery drill](#appendix)

---

## The big picture

```mermaid
graph LR
    md["data/phase-2/trails/*.md"] -->|"parse, chunk"| ingest["trailmate-ingest"]
    ingest -->|"POST /embed (documents)"| emb["trailmate-embedder :8001"]
    ingest -->|"target jsonl"| jsonl["data/index/chunks.jsonl + trails.json"]
    ingest -->|"target postgres"| pg[("Postgres + pgvector :5433")]
    client["curl / eval / Phase 3 agent"] -->|"POST /search"| py["trailmate-search :8002"]
    client -->|"POST /search"| java["trailmate-search-java :8003"]
    py -->|"/embed, /rerank"| emb
    java -->|"Feign: /embed, /rerank"| emb
    py -->|"SEARCH_BACKEND=memory"| jsonl
    py -->|"SEARCH_BACKEND=pgvector"| pg
    java -->|"JPA native query"| pg
```

(`--target jsonl` and `--target postgres` are the two options of the ingest command. The diagram writes them without the dashes, because two dashes in a label confuse the diagram renderer.)

Four pieces, matching the PDF's list:

| Piece | Language | Port | Job |
|---|---|---|---|
| [trailmate-embedder](../../trailmate-embedder/README.md) | Python, FastAPI | 8001 | Owns the two models: text → vector (`/embed`), and (query, passage) → relevance score (`/rerank`) |
| [trailmate-ingest](../../trailmate-ingest/README.md) | Python, a CLI | — | Trail markdown → chunks → vectors → Postgres or a JSONL file |
| [trailmate-search](../../trailmate-search/README.md) | Python, FastAPI | 8002 | `POST /search`: the k best trails for a query, plus the evaluation harness |
| [trailmate-search-java](../../trailmate-search-java/README.md) | Java 21, Spring Boot | 8003 | The same `POST /search` contract, reading from pgvector |

**The life of one search** ("easy walk past old ruins", `k=3`):

1. FastAPI validates the body (`query` 1–500 chars, `k` 1–10, default 3). A bad body gets **422** before any work.
2. `SearchService` asks the embedder for the query's vector: `POST /embed {"texts": [...], "input_type": "query"}` → a list of 384 numbers (a vector scaled to length 1).
3. The repository fetches the **15 nearest chunks** by cosine similarity (numpy over the JSONL index, or `ORDER BY embedding <=> query LIMIT 15` in pgvector).
4. The embedder's **cross-encoder** re-scores those 15 (query, chunk) pairs: `POST /rerank`. About 40 ms.
5. `best_chunk_per_trail` keeps the highest-scoring chunk of each trail, best first, and takes the top 3.
6. The response lists 3 **distinct trails**, each with `score` (rerank), `similarity` (cosine), the section that matched, its text, and the trail's facts.

**Glossary**

| Term | Meaning here |
|---|---|
| Embedding | A fixed-length list of numbers (a vector) for a text. Texts with similar meaning get nearby vectors. |
| Dimensions | The vector's length. `all-MiniLM-L6-v2` gives 384, and the database column is `vector(384)`. |
| Normalized | Every vector scaled to length 1, so cosine similarity is just the dot product. |
| Cosine similarity / distance | Similarity is 1 for the same direction and about 0 for unrelated. pgvector's `<=>` returns the *distance*, `1 - similarity`. |
| Bi-encoder | Embeds the query and each chunk **separately**, then compares vectors. Fast, and chunk vectors are computed once at ingest. |
| Cross-encoder (reranker) | Reads the query and one chunk **together** and outputs a relevance score. More accurate, too slow to run over everything. |
| Chunk | One searchable unit. Here: one `##` section of one trail, labelled with the trail and section names. |
| Candidates | The chunks fetched by vector search before reranking: 15. |
| hit@1 / hit@3 | Did an expected trail rank first / anywhere in the top 3? |
| Near-duplicate pair | Two trails that look alike on purpose (Cascade Falls Loop vs Extension; Old Mill Loop vs Willow Creek Wander). |
| HNSW | pgvector's approximate nearest-neighbour index: a layered graph that finds close vectors without scanning every row. |
| Backend | Where the search service reads vectors: `memory` (JSONL + numpy) or `pgvector` (Postgres). |
| Bean (Java) | An object Spring creates once and injects wherever it's needed. |
| Feign client (Java) | An interface describing HTTP endpoints; Spring Cloud OpenFeign generates the code that calls them. |

---

## Day 1: embedding service

| | |
|---|---|
| **PDF task** | Build a small service that wraps a local embedding model and exposes it over HTTP. No database, no external calls: it should do one thing well. |
| **Deliverable** | A standalone service returning real vectors for arbitrary text input ✅ |
| **Read first** | [Sentence Transformers docs](https://sbert.net/) · [all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [FastAPI: concurrency and async/await](https://fastapi.tiangolo.com/async/) · [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) |

### 1.1 Create the project with uv

The same recipe as Phase 1 ([BUILD-GUIDE 1.1](../phase-1/BUILD-GUIDE.md#11-create-the-project-with-uv)):

```bash
uv init --package --python 3.14 --vcs none trailmate-embedder
cd trailmate-embedder
uv add fastapi "uvicorn[standard]" pydantic-settings sentence-transformers
uv add --dev pytest anyio httpx ruff mypy
```

- `sentence-transformers` pulls in PyTorch and Hugging Face's libraries. That's the biggest download of the phase (PyTorch alone is about 127 MB on Windows).
- `[project.scripts] trailmate-embedder = "trailmate_embedder:main"` gives you a real command. `main()` reads the settings and calls `uvicorn.run(...)` on `127.0.0.1:8001`.
- The `trailmate-observability` dependency you'll see in [pyproject.toml](../../trailmate-embedder/pyproject.toml) was added in **Phase 4** (JSON logs and request ids). It's a workspace dependency (the repo root's `pyproject.toml` makes the six Python services one uv workspace, with one `.venv` and one `uv.lock`), so the whole repo must be present for `uv sync` to work.

### 1.2 The model behind a tiny interface

[model.py](../../trailmate-embedder/src/trailmate_embedder/model.py) hides the model behind a `Protocol`, so tests can swap in a fake:

```python
class Embedder(Protocol):
    model_name: str
    dimensions: int
    def embed(self, texts: list[str]) -> list[list[float]]: ...

class SentenceTransformerEmbedder:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer  # slow import: only when used
        self._model = SentenceTransformer(model_name)
        self.model_name = model_name
        self.dimensions = self._model.get_sentence_embedding_dimension()

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, batch_size=32, normalize_embeddings=True)
        return [[float(x) for x in vector] for vector in vectors]
```

Three ideas to own:

1. **`normalize_embeddings=True`.** Every vector has length 1. Then cosine similarity = dot product, which is what both the numpy backend (`matrix @ query`) and pgvector's cosine operator rely on.
2. **The import lives inside `__init__`.** Importing `sentence_transformers` takes seconds (it loads PyTorch). Tests that use a fake never pay for it.
3. **`float(x)`** turns numpy's `float32` into plain Python floats, which JSON can serialize.

The same file has a `Reranker` protocol and `CrossEncoderReranker` (`cross-encoder/ms-marco-MiniLM-L-6-v2`). It wasn't part of Day 1. It joined on Day 4, when the experiments showed a second stage was needed, and it lives here because this service is the one that owns models.

### 1.3 The settings

[config.py](../../trailmate-embedder/src/trailmate_embedder/config.py) uses pydantic-settings with an **`EMBEDDER_` prefix**:

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EMBEDDER_", env_file=".env", extra="ignore")
    model: str = "sentence-transformers/all-MiniLM-L6-v2"   # 384 dimensions, ~90 MB
    reranker: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    host: str = "127.0.0.1"
    port: int = 8001
    max_texts: int = 64            # per request
    query_prefix: str = ""         # e5 / bge want "query: " style prefixes; MiniLM doesn't
    document_prefix: str = ""
```

- **Why the prefix?** The search service also has a setting called `embedder_url`. Without a prefix, one shell variable could configure two services by accident. So the embedder reads `EMBEDDER_MODEL`, `EMBEDDER_PORT`, and so on. (The search service uses no prefix: `SEARCH_BACKEND`, `DATABASE_URL`, `RERANK`.)
- **Query vs document prefixes.** Some models are trained to see `query: ` before questions and `passage: ` before documents. The API carries `input_type` from day one, so switching to such a model is a setting, not a code change.

### 1.4 The API

[api.py](../../trailmate-embedder/src/trailmate_embedder/api.py) follows Phase 1's pattern: an app factory, models loaded once in the lifespan, and a dependency for each model.

```python
class EmbedRequest(BaseModel):
    texts: list[Annotated[str, Field(min_length=1, max_length=8000)]] = Field(min_length=1)
    input_type: Literal["query", "document"] = "document"

@asynccontextmanager
async def lifespan(app):
    app.state.embedder = load_embedder(settings.model)    # loaded once, at startup
    app.state.reranker = load_reranker(settings.reranker)
    yield

# A plain `def`, not `async def`: encoding is CPU work, and FastAPI runs sync routes in a
# thread pool, so a long batch never blocks the event loop.
@app.post("/embed")
def embed(body: EmbedRequest, embedder: EmbedderDep) -> EmbedResponse:
    if len(body.texts) > settings.max_texts:
        raise HTTPException(422, f"at most {settings.max_texts} texts per request")
    prefix = settings.query_prefix if body.input_type == "query" else settings.document_prefix
    vectors = embedder.embed([prefix + text for text in body.texts])
    return EmbedResponse(model=embedder.model_name, dimensions=embedder.dimensions, embeddings=vectors)
```

- **`def`, not `async def`, is the key line of the day.** An `async def` route runs *on* the event loop. `model.encode(...)` is CPU work with no `await`, so it would freeze every other request until it finished. A plain `def` route runs in FastAPI's thread pool instead.
- **A batch endpoint** (`texts: list[str]`), not one text per call. Ingest sends 51 chunks in two calls of 32, not 51 calls.
- **Limits at the boundary:** at least one text, none empty, each at most 8,000 characters, at most 64 per request. All give 422.
- **`GET /health`** returns the model names and dimensions, so a client can check it's talking to the model it expects.
- **The log line is metadata only:** `embed` with the number of texts, the input type and the milliseconds, never the text (a Phase 4 addition, tested by `test_embed_logs_metadata_under_the_callers_request_id`).

### 1.5 Tests without a model

[test_api.py](../../trailmate-embedder/tests/test_api.py) uses a `FakeEmbedder` that turns a SHA-256 hash of the text into an 8-number unit vector. It's deterministic, needs no download, and still lets you check the real properties:

- one unit vector per text (`sum(x*x) ≈ 1`)
- the same text gives the same vector
- the query prefix goes only on queries
- 422 for `{}`, `[]`, `[""]` and an unknown `input_type`, and for too many texts
- the real models load only with `RUN_MODEL_TESTS=1` ([test_model.py](../../trailmate-embedder/tests/test_model.py)): "an easy walk around a lake" must be closer to "a gentle stroll by a pond" than to "a steep rocky summit scramble"

As in Phase 1, `ASGITransport` doesn't run the lifespan, so the test sets `app.state.embedder = fake` itself.

### Day 1: decisions and why

| Decision | Why | Alternative considered |
|---|---|---|
| A separate embedder service | Models load once (about 2 s, 200 MB). Ingest and both search services share **exactly** the same vectors. Swapping the model is one setting. | Load the model inside each service: three copies in memory, and a risk of mismatched vectors |
| `all-MiniLM-L6-v2` | 384 dimensions, ~90 MB, fast on a laptop CPU, no prefixes needed. Day 4 confirmed it ties with bge-small once reranking is on. | `bge-small-en-v1.5`, `e5-small-v2` (both tested on Day 4) |
| Normalized vectors | Cosine = dot product, everywhere | Normalize in each consumer: easy to forget once |
| Sync `def` routes | CPU work runs in the thread pool, not on the event loop | `async def` + `run_in_threadpool`: the same effect, more code |
| `input_type` in the API now | Switching to an e5/bge-style model needs no API change | Add it later: breaks every client |
| `EMBEDDER_` env prefix | No collisions with the search service's settings | No prefix |

### Day 1: how to verify

```bash
cd trailmate-embedder
uv run pytest -q                          # → 12 passed, 2 skipped (the 2 real-model tests)
uv run trailmate-embedder                 # :8001; the first start downloads both models
curl -s http://127.0.0.1:8001/health
curl -s -X POST http://127.0.0.1:8001/embed -H 'content-type: application/json' \
  -d '{"texts":["easy lake walk"],"input_type":"query"}' | head -c 200
```

Real output:

```text
{"status":"ok","model":"sentence-transformers/all-MiniLM-L6-v2","dimensions":384,"reranker":"cross-encoder/ms-marco-MiniLM-L-6-v2"}
```

The `/embed` answer, summarized: model `sentence-transformers/all-MiniLM-L6-v2`, `dimensions` 384, one vector of 384 numbers starting `[-0.0525, 0.009, 0.029, 0.0386, 0.0313, …]`, and the sum of its squares is `1.0`.

And the reranker (added on Day 4), which reads query and passage together:

```bash
curl -s -X POST http://127.0.0.1:8001/rerank -H 'content-type: application/json' \
  -d '{"query":"a waterfall hike without the crowds","documents":["Waterfall views without the crowds","The waterfall platform gets crowded"]}'
```

```text
{"model":"cross-encoder/ms-marco-MiniLM-L-6-v2","scores":[6.6741862297058105,1.4675875902175903]}
```

Rerank scores are unbounded logits, not 0–1. Only their order matters.

### Day 1: pitfalls

- **The first start needs the internet.** sentence-transformers downloads the models from Hugging Face into `~/.cache/huggingface/hub`. After that, `HF_HUB_OFFLINE=1` keeps it offline.
- **CPU work in `async def`** stalls every request in the process. Use `def` for model calls.
- **A query embedded differently from the documents** (another model, no normalization, the wrong prefix) gives quietly bad results, not an error.
- **Changing the model can change the dimensions.** A 768-dimension model needs a new `vector(768)` column and a full re-ingest.
- **The first query is slow** (about 400 ms) while PyTorch warms up. Later ones take a few milliseconds.

### Day 1: try it yourself

1. Embed "dog-friendly" and "Dogs Allowed: Yes" and compute their cosine (a dot product, since both are normalized). Then compare "short" with "2.1 km". Keep the numbers: they explain a Day 3 decision.
2. Start the embedder with `EMBEDDER_MODEL=BAAI/bge-small-en-v1.5`. What does `/health` report? Why can you switch without touching the database?
3. Change `embed` to `async def` and send 10 parallel requests of 64 long texts with `xargs -P 10`. Watch `/health` latency during the run, then change it back.
4. Add `GET /similarity?a=...&b=...` that returns the cosine of two texts. Write the test first, with the fake embedder.

### Day 1: check your understanding

1. Why are the vectors normalized, and what does that make cosine similarity equal to?
2. Why is `/embed` a plain `def` route?
3. Why is the embedder its own service instead of a library inside search?
4. What is `input_type` for, if MiniLM ignores it?
5. How do the API tests run without downloading a model?

<details><summary>Answers</summary>

1. So every vector has length 1. Cosine similarity is then just the dot product, which is what numpy (`matrix @ query`) and pgvector's cosine distance compute.
2. Encoding is CPU work with no `await`. In an `async def` route it would block the event loop and every other request. FastAPI runs a plain `def` route in its thread pool.
3. The model loads once, and every producer and consumer of vectors (ingest, Python search, Java search) gets exactly the same vectors. Changing the model is one setting in one place.
4. Models like e5 and bge expect different prefixes on queries and documents. The API carries the information already, so switching models needs no client change.
5. `FakeEmbedder` turns a hash of the text into a deterministic unit vector, and the test puts it on `app.state` directly because `ASGITransport` doesn't run the lifespan.

</details>

---

## Day 2: vector search service (Python)

| | |
|---|---|
| **PDF task** | Design a table for trail records, including a place to store an embedding. Build a search endpoint that embeds an incoming query, via Day 1's service, and returns the closest matches by similarity. Decide what a sensible response shape looks like. |
| **Deliverable** | A working Python search service, callable directly, returning similarity-ranked results ✅ |
| **Read first** | [pgvector README](https://github.com/pgvector/pgvector) (operators, HNSW) · [pgvector-python](https://github.com/pgvector/pgvector-python) (psycopg 3) · [psycopg 3 docs](https://www.psycopg.org/psycopg3/docs/) · [Docker Compose overview](https://docs.docker.com/compose/) |

### 2.1 The schema: two tables

[001_schema.sql](../../infra/postgres/init/001_schema.sql) is the **single owner** of the schema. Ingest writes to it, and both search services only read.

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS trails (           -- the facts, so answers can quote them exactly
    trail_id TEXT PRIMARY KEY, name TEXT NOT NULL, tagline TEXT NOT NULL DEFAULT '',
    difficulty TEXT, distance_km REAL, elevation_gain_m REAL, best_for TEXT, dogs_allowed TEXT
);

CREATE TABLE IF NOT EXISTS trail_chunks (     -- one row per "## Section" of a trail
    id BIGSERIAL PRIMARY KEY,
    trail_id TEXT NOT NULL REFERENCES trails (trail_id) ON DELETE CASCADE,
    section TEXT NOT NULL, position INTEGER NOT NULL,
    content TEXT NOT NULL,                    -- the section text as written
    embedded_text TEXT NOT NULL,              -- exactly what was embedded (label + text)
    embedding vector(384) NOT NULL,
    UNIQUE (trail_id, section)
);

CREATE INDEX IF NOT EXISTS trail_chunks_embedding_hnsw
    ON trail_chunks USING hnsw (embedding vector_cosine_ops);
```

What to understand:

- **Facts and chunks are separate.** A trail has several chunks but one set of facts. The facts are columns, so a later agent can quote "2.5 km" exactly instead of paraphrasing a vector match.
- **`content` vs `embedded_text`.** `content` is what you show a user. `embedded_text` is what produced the vector, and it's what the reranker reads. Keeping both makes every result explainable.
- **`vector(384)`** must match the model's dimensions. pgvector rejects a vector of the wrong length on insert.
- **The HNSW index with `vector_cosine_ops`** serves `ORDER BY embedding <=> query`. At 51 rows a full scan is just as fast. The index is there to practise the real pattern.
- **`IF NOT EXISTS` everywhere**, so running the script twice is safe.

[docker-compose.yml](../../infra/docker-compose.yml) runs `pgvector/pgvector:0.8.7-pg17` on **`127.0.0.1:5433`** (so it never collides with a Postgres on 5432) and mounts `postgres/init/`, which Postgres runs **on the first start only**. The password is `${POSTGRES_PASSWORD:?…}` from your own `infra/.env`: compose refuses to start without it.

### 2.2 Two backends behind one interface

[repository.py](../../trailmate-search/src/trailmate_search/repository.py) defines what search needs from storage, and nothing more:

```python
class ChunkRepository(Protocol):
    async def nearest(self, vector: list[float], limit: int) -> list[ChunkHit]: ...
    async def count(self) -> int: ...
    async def close(self) -> None: ...
```

**`PgvectorRepository`**, the real one:

```python
NEAREST_SQL = """
SELECT c.trail_id, c.section, c.content, c.embedded_text,
       1 - (c.embedding <=> %(query)s) AS similarity,
       t.name, t.tagline, t.difficulty, t.distance_km, t.elevation_gain_m,
       t.best_for, t.dogs_allowed
FROM trail_chunks AS c
JOIN trails AS t ON t.trail_id = c.trail_id
ORDER BY c.embedding <=> %(query)s
LIMIT %(limit)s
"""
```

- `<=>` is cosine **distance**, so `similarity = 1 - distance`, and `ORDER BY` the distance ascending puts the closest first. Ordering by the raw operator (not by the computed `similarity`) is what lets the HNSW index be used.
- It uses psycopg's **async** pool, `AsyncConnectionPool`, with `register_vector_async` in its `configure` hook, so a numpy array is sent as a `vector`. A blocking driver would stall the event loop on every query.

**`InMemoryRepository`**, the same maths in numpy over `data/index/chunks.jsonl`:

```python
async def nearest(self, vector, limit):
    scores = self._matrix @ np.array(vector, dtype=np.float32)   # unit vectors: dot = cosine
    order = np.argsort(-scores)[:limit]
    return [self._hit(int(i), float(scores[i])) for i in order]
```

It exists because the build machine has no Docker. It reads the **identical vectors** that ingest would put in Postgres, so the retrieval logic, the evaluation and the demo all run without a database. If the index is missing, it tells you how to build it: run `uv run trailmate-ingest --target jsonl` first.

`SEARCH_BACKEND=pgvector` (the default) needs `DATABASE_URL`. `SEARCH_BACKEND=memory` reads `data/index/`. [api.py](../../trailmate-search/src/trailmate_search/api.py) picks one in `open_repository`.

### 2.3 The search policy

[service.py](../../trailmate-search/src/trailmate_search/service.py) is the whole algorithm:

```python
async def search(self, query: str, k: int) -> SearchResponse:
    vector = await self._embedder.embed_query(query)
    hits = await self._repository.nearest(vector, max(self._candidates, k))   # 15 candidates
    if self._rerank and hits:                                                  # Day 4
        scores = await self._embedder.rerank(query, [hit.embedded_text for hit in hits])
        hits = rescored(hits, scores)
    results = [TrailResult(..., score=round(hit.score, 4), similarity=round(hit.similarity, 4), ...)
               for hit in best_chunk_per_trail(hits, k)]
```

And [retrieval.py](../../trailmate-search/src/trailmate_search/retrieval.py) holds the policy as pure functions:

```python
def best_chunk_per_trail(hits: list[ChunkHit], k: int) -> list[ChunkHit]:
    best: dict[str, ChunkHit] = {}
    for hit in sorted(hits, key=lambda h: h.score, reverse=True):
        best.setdefault(hit.trail_id, hit)   # the first one seen is the highest-scoring
    return list(best.values())[:k]
```

- **Why 15 candidates for 3 trails?** One trail's Overview, Details and Trail Notes can all match a query. If you fetched only 3 chunks, they might all be the same trail. Fetching more, then keeping one per trail, gives you 3 *alternatives*.
- **On Day 2 the service was single-stage:** embed → nearest → best per trail, with `score` equal to `similarity`. The `rerank` branch came from the Day 4 experiments, and `RERANK=false` still gives you the Day 2 behaviour.
- [embedder_client.py](../../trailmate-search/src/trailmate_search/embedder_client.py) is an `httpx.AsyncClient` with a 30 s timeout. It sends `input_type: "query"` for the query, and `raise_for_status()` turns an embedder failure into a 500 rather than empty results.

### 2.4 The response shape

[models.py](../../trailmate-search/src/trailmate_search/models.py) is the contract that the Java service copies field for field:

```python
class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    k: int = Field(default=3, ge=1, le=10)      # distinct trails to return

class TrailResult(BaseModel):
    trail_id: str
    name: str
    tagline: str
    score: float             # the ranking score: the reranker's, or `similarity` if reranking is off
    similarity: float        # cosine similarity of the best-matching chunk: 1 = same meaning
    matched_section: str     # which section of the trail matched best
    snippet: str             # that section's text
    difficulty: str | None
    distance_km: float | None
    elevation_gain_m: float | None
    best_for: str | None
    dogs_allowed: str | None

class SearchResponse(BaseModel):
    query: str
    results: list[TrailResult]
    took_ms: float
```

The judgment calls in that shape:

- **Trails, not chunks.** The caller (later, the Phase 3 agent) wants alternatives to offer. Chunks are an internal detail.
- **Two numbers.** `score` ranks. `similarity` is kept because it's interpretable (cosine, at most 1) and tells you how close the best match really was, even after reranking.
- **`matched_section` and `snippet`** explain *why* a trail came back.
- **The facts ride along**, so a client never needs a second call to show "Easy, 2.5 km".
- **`took_ms`** makes latency visible in every response.
- **The log line has no query text.** It logs `query_chars`, `k`, the result ids and `took_ms`. The query is the user's words.

### Day 2: decisions and why

| Decision | Why | Alternative considered |
|---|---|---|
| `trails` + `trail_chunks` tables | One set of facts per trail, many chunks; facts quotable exactly | One table with facts copied onto every chunk |
| Schema in one reviewed SQL file, run by Postgres on first start | One owner; no service ever changes it | An ORM managing the schema: not allowed here, and it hides the schema |
| HNSW cosine index | The production pattern; sub-linear search at real sizes | IVFFlat (needs training data to build lists); no index (fine at 51 rows) |
| A `ChunkRepository` protocol with two backends | Runs and tests without Docker; the same vectors either way | pgvector only: nothing runnable on the build machine |
| Async psycopg pool | No blocking calls on the event loop | psycopg's sync connection: stalls every request |
| Fetch `max(15, k)`, keep the best chunk per trail | Distinct trails, not three sections of one | Return top-k chunks: hides alternatives |
| `score` *and* `similarity` | Ranking plus an interpretable closeness | One number: you lose one of the two meanings |
| `k` 1–10, default 3; `query` ≤ 500 chars | Bounded work per request; 422 at the boundary | Unbounded `k` |

### Day 2: how to verify

To search, you need rows. The quickest way is Day 3's ingest into the JSONL index (the code in the repo is the final state, so this works now):

```bash
cd trailmate-ingest && uv run trailmate-ingest --target jsonl && cd ..    # embedder running on :8001
cd trailmate-search
uv run pytest -q                                   # → 14 passed
SEARCH_BACKEND=memory uv run trailmate-search      # :8002
curl -s http://127.0.0.1:8002/health
curl -s -X POST http://127.0.0.1:8002/search -H 'content-type: application/json' \
  -d '{"query":"easy walk past old ruins","k":3}'
```

Real output (`/health`, then the search, shortened):

```text
{"status":"ok","backend":"memory","chunks":51}
```

```json
{
  "query": "easy walk past old ruins",
  "results": [
    {"trail_id": "old-mill-loop", "name": "Old Mill Loop",
     "tagline": "A flat, easy loop past the ruins of a 19th-century mill, dog-friendly throughout.",
     "score": 8.2173, "similarity": 0.4792, "matched_section": "Overview",
     "snippet": "A flat, easy loop past the ruins of a 19th-century mill, dog-friendly throughout. Old Mill Loop is a flat, easy walk ...",
     "difficulty": "Easy", "distance_km": 2.5, "elevation_gain_m": 20.0,
     "best_for": "Dogs, casual walks, a bit of local history", "dogs_allowed": "Yes, on leash"},
    {"trail_id": "hidden-spring-trail", "score": -4.9229, "similarity": 0.3571, "matched_section": "Overview", "...": "..."},
    {"trail_id": "willow-creek-wander", "score": -5.0316, "similarity": 0.3703, "matched_section": "Overview", "...": "..."}
  ],
  "took_ms": 84.3
}
```

Notice that Willow Creek has a *higher* similarity than Hidden Spring but a *lower* score. That's the reranker overruling the vectors, and it's the reason `score` and `similarity` are separate fields.

Validation, real output:

```text
POST {"query":"","k":3}  → 422
POST {"query":"x","k":11} → {"detail":[{"type":"less_than_equal","loc":["body","k"],"msg":"Input should be less than or equal to 10","input":11,"ctx":{"le":10}}]}
```

**pgvector: not verified.** The pgvector backend has never run on the build machine (no Docker). Its commands are in [Closing the pgvector check](#closing-the-pgvector-check).

### Day 2: pitfalls

- **`<=>` is a distance, not a similarity.** Lower is closer. Sort ascending, and compute `1 - distance` for display.
- **Ordering by a computed alias** (`ORDER BY similarity DESC`) gives the same rows but can't use the HNSW index. Order by the operator expression.
- **The init script runs only on a fresh volume.** Change `001_schema.sql` and restart: nothing happens. `docker compose … down -v` deletes the data so it runs again.
- **A sync database driver in async code** freezes the event loop. Use `AsyncConnectionPool`.
- **A password with `@`, `/` or `:` breaks `DATABASE_URL`** unless URL-encoded. The generator commands in the run guides make a hex password, which never needs encoding.

### Day 2: try it yourself

1. Add `min_similarity: float | None` to `SearchRequest` and drop hits below it. Write the test first, with `InMemoryRepository`.
2. Set `CANDIDATES=3` and search "easy walk past old ruins" with `RERANK=false`. How many distinct trails come back, and why?
3. Write the SQL for "the 5 chunks most similar to the Old Mill Loop Overview chunk" (a self-join on `trail_chunks`). Run it once pgvector is up.
4. Run `EXPLAIN` on `NEAREST_SQL` with 51 rows. Does Postgres use the HNSW index? Try `SET enable_seqscan = off` and compare.

### Day 2: check your understanding

1. Why are facts and chunks in separate tables?
2. What does `<=>` return, and why does the SQL order by it rather than by `similarity`?
3. Why does the service fetch 15 chunks to return 3 trails?
4. What is the difference between `score` and `similarity` in a result?
5. Why does an in-memory backend exist, and what makes its results trustworthy?

<details><summary>Answers</summary>

1. A trail has one set of facts and several chunks. Facts as columns can be quoted exactly and aren't duplicated onto every chunk.
2. Cosine distance (`1 - cosine similarity`). Ordering by the operator expression lets Postgres use the HNSW index; ordering by a computed column alias may not.
3. Several chunks of one trail often match the same query. Fetching more and keeping the best chunk per trail returns distinct alternatives.
4. `score` is what ranks: the reranker's score, or the cosine when reranking is off. `similarity` is always the cosine of the best chunk, at most 1, kept because it's interpretable.
5. The build machine has no Docker. It reads the same vectors from the same embedder and does the same maths (dot product of unit vectors), so retrieval quality is identical. What it can't prove is the SQL path, which is unit-tested with fakes and still needs one live run.

</details>

---

## Day 3: data ingestion and chunking

| | |
|---|---|
| **PDF task** | Use the provided sample trail data rather than writing your own. Design your own approach to chunking the documents and loading them into your search service. |
| **Deliverable** | Real trail data loaded and searchable, using an approach you can explain and defend ✅ |
| **Read first** | [CHUNKING_AND_RETRIEVAL_GUIDE.md](../../data/phase-2/CHUNKING_AND_RETRIEVAL_GUIDE.md) (optional, not a spec) · the trail files in [data/phase-2/trails/](../../data/phase-2/trails/) · [Sentence Transformers docs](https://sbert.net/) (semantic search) |

### 3.1 Read the data first

Before designing anything, read a few trail files. Every file has the same shape:

```markdown
# Old Mill Loop

*A flat, easy loop past the ruins of a 19th-century mill, dog-friendly throughout.*

## Overview
Old Mill Loop is a flat, easy walk that circles past the stone ruins of a 19th-century mill ...

## Details
- Difficulty: Easy
- Distance: 2.5 km
- Elevation Gain: 20 m
- Best For: Dogs, casual walks, a bit of local history
- Dogs Allowed: Yes, on leash

## Trail Notes
The trail surface is flat and well-maintained the entire way ...
```

The dataset's deliberate traps:

- **14 normal trails** with Overview, Details and Trail Notes.
- **One short doc**, `meadowbrook-path.md`, whose Trail Notes is 149 characters.
- **One long doc**, `thunder-gorge-trail.md`, with six sections: Overview, Details, Water Crossings, Trail Notes, Safety Notes, Best Season.
- **Two near-duplicate pairs:** Cascade Falls Loop vs Cascade Falls Extension, and Willow Creek Wander vs Old Mill Loop.

### 3.2 Parse

[parse.py](../../trailmate-ingest/src/trailmate_ingest/parse.py) turns a file into a `Trail(trail_id, name, tagline, sections, facts)` with four small regexes: `# Title`, `*tagline*`, `## Section`, and `- Key: Value` facts in Details. `trail_id` is the file name without `.md`. `trail.number("Distance")` turns "2.5 km" into `2.5`.

### 3.3 Chunk: one labelled chunk per section

[chunking.py](../../trailmate-ingest/src/trailmate_ingest/chunking.py):

```python
def label(trail: Trail, section: str) -> str:
    return f"{trail.name} — {section}: "

def chunk_trail(trail: Trail, max_chars: int = 1500) -> list[Chunk]:
    chunks = []
    for section in trail.sections:
        content = section.text
        if section.name == "Details" and trail.facts:
            content = describe_details(trail)                 # Day 4 tuning: facts as words
        if section.name == "Overview" and trail.tagline:
            content = f"{trail.tagline} {content}"            # the tagline is a summary: keep it
        for i, piece in enumerate(_split(content, max_chars)):
            name = section.name if i == 0 else f"{section.name} (part {i + 1})"
            chunks.append(Chunk(trail.trail_id, name, section.position, piece,
                                label(trail, name) + piece))
    return chunks
```

The four decisions, and the reason for each:

1. **The unit is a `##` section.** Each section already has one topic (overview, facts, notes, safety). The longest is about 550 characters, far below what MiniLM reads, so nothing needs cutting.
2. **Every chunk is labelled `"<Trail> — <Section>: "`.** "Dogs are welcome on a leash" without a label could belong to any trail. With the label, the trail's identity is *inside* the vector. That's what keeps near-duplicates apart.
3. **No overlap.** Overlap protects sentences cut at a chunk boundary. Section boundaries never cut a sentence, so overlap would only duplicate text.
4. **A safety net for long sections.** Above 1,500 characters, `_split` cuts on sentence ends and labels the pieces "(part 2)", and so on. No current file reaches it; `test_an_oversized_section_is_split_on_sentences` proves it works.

Two more choices came from Day 4's measurements, and are explained there: the **tagline goes into Overview**, and **the Details facts are rewritten as words** (`describe_details`).

Here is what is actually embedded for Old Mill Loop (real, from `data/index/chunks.jsonl`):

```text
Overview    | Old Mill Loop — Overview: A flat, easy loop past the ruins of a 19th-century mill, dog-friendly throughout. Old Mill Loop is a flat, easy walk that circles past the stone ruins ...
Details     | Old Mill Loop — Details: Easy difficulty. 2.5 km, a short hike. 20 m of elevation gain, flat. Best for Dogs, casual walks, a bit of local history. Dogs: Yes, on leash, dog-friendly.
Trail Notes | Old Mill Loop — Trail Notes: The trail surface is flat and well-maintained the entire way, making it accessible for strollers as well as dogs. ...
```

### 3.4 Embed and load

- [embedding.py](../../trailmate-ingest/src/trailmate_ingest/embedding.py) posts `embedded_text` to the embedder in batches of 32, with `input_type: "document"`. 51 chunks = 2 calls.
- [load.py](../../trailmate-ingest/src/trailmate_ingest/load.py) has two targets:

```python
def load_postgres(database_url, trails, chunks, vectors):
    with psycopg.connect(database_url) as conn:
        register_vector(conn)                         # send numpy arrays as `vector`
        with conn.transaction(), conn.cursor() as cur:
            for trail in trails:
                cur.execute(UPSERT_TRAIL, trail_row(trail))       # INSERT ... ON CONFLICT DO UPDATE
                cur.execute(DELETE_CHUNKS, {"trail_id": trail.trail_id})
            for chunk, vector in zip(chunks, vectors, strict=True):
                ...
                cur.execute(INSERT_CHUNK, row)
```

- **Idempotent.** Upsert each trail, delete its old chunks, insert the new ones, all in **one transaction**. Run it twice and you get the same 51 rows. If it fails halfway, nothing changes.
- **`zip(..., strict=True)`** fails loudly if the embedder returned the wrong number of vectors, instead of silently pairing the wrong vector with a chunk.
- **`--target jsonl`** writes `data/index/trails.json` and `chunks.jsonl` (one JSON object per chunk, with its vector), for the memory backend.

This is a **data** load into tables that already exist. Ingest never creates or changes a table; the schema stays with `001_schema.sql`.

[cli.py](../../trailmate-ingest/src/trailmate_ingest/cli.py) wires it together: `--dry-run` (parse and chunk, embed nothing), `--target jsonl|postgres`, `--embedder-url` (or `EMBEDDER_URL`), `--database-url` (or `DATABASE_URL`).

### Day 3: decisions and why

| Decision | Why | Alternative considered |
|---|---|---|
| One chunk per `##` section | Sections are short and single-topic; boundaries never cut a sentence | Fixed-size character windows: cut sentences, mix topics |
| `"<Trail> — <Section>: "` label in the embedded text | The vector remembers which trail it came from; near-duplicates stay apart | Store the name only as metadata: the vector forgets it |
| No overlap | Nothing is cut, so overlap only duplicates | 10–20% overlap: useful for long documents, not here |
| Tagline into Overview | It's a one-line summary with the trail's key words | Its own chunk: too short to be a useful unit |
| Facts as columns *and* as words | Columns for exact quoting; words for embedding | Embed the raw `- Key: Value` list (see Day 4) |
| Sentence split above 1,500 chars | A safety net for future longer docs | No limit: one giant chunk would blur its topics |
| Idempotent load in one transaction | Safe to re-run after any data change | Append: duplicates on every run |

### Day 3: how to verify

```bash
cd trailmate-ingest
uv run pytest -q                       # → 13 passed (includes test_whole_dataset_gives_51_chunks)
uv run trailmate-ingest --dry-run      # parse and chunk, embed nothing
uv run trailmate-ingest --target jsonl # needs the embedder on :8001
```

Real `--dry-run` output (first lines):

```text
16 trails -> 51 chunks
  blackrock-summit         Overview          317 chars
  blackrock-summit         Details           212 chars
  blackrock-summit         Trail Notes       518 chars
  cascade-falls-extension  Overview          398 chars
  ...
  meadowbrook-path         Overview          234 chars
  meadowbrook-path         Details           156 chars
  meadowbrook-path         Trail Notes       149 chars
```

Why 51: 15 trails × 3 sections = 45, plus Thunder Gorge's 6 = 51.

`--target jsonl` prints `embedded 51 chunks in …s` and the two file paths. `--target postgres` has **not been run** (no Docker on the build machine).

### Day 3: pitfalls

- **Splitting by character count** on structured docs cuts sentences and mixes topics. Use the structure you're given.
- **Embedding the chunk without its label.** Similar sentences in look-alike trails then become indistinguishable vectors.
- **Re-ingesting by appending.** You get duplicate chunks, and the same trail fills every result slot.
- **Changing the embedding model without re-ingesting.** Old vectors and new query vectors live in different spaces. The results are garbage, and nothing errors.

### Day 3: try it yourself

1. Remove the label (embed `piece` only), re-ingest to a different `--out` folder, and run the evaluation against it. Which pair checks break?
2. Make `chunk_trail` produce one chunk per *trail* (all sections joined). How many chunks, and what happens to hit@1?
3. Lower `max_chars` to 300 and look at `--dry-run`. Which sections split, and do the labels still make sense?
4. Add a 17th trail file of your own and re-ingest. Which tests need updating, and why is that a good thing?

### Day 3: check your understanding

1. Why sections, and not fixed-size chunks?
2. What breaks without the "Trail — Section:" label?
3. Why no overlap?
4. How is the load idempotent, and why does it matter?
5. Why are there exactly 51 chunks?

<details><summary>Answers</summary>

1. Each section already has one topic and is short, so it's a natural unit of meaning. Fixed-size windows would cut sentences and mix topics.
2. A chunk's vector no longer carries which trail it describes. Similar sentences in near-duplicate trails become almost the same vector, so retrieval can't tell the twins apart.
3. Overlap protects sentences cut at a boundary. Section boundaries never cut a sentence, so overlap would only duplicate text.
4. Each trail is upserted, its chunks deleted and re-inserted, all in one transaction. Re-running gives the same rows, and a failure halfway changes nothing. You can re-ingest after any change without cleanup.
5. 15 trails have 3 sections each (45), and Thunder Gorge has 6. No section exceeds 1,500 characters, so nothing is split.

</details>

---

## Day 4: retrieval tuning and validation

| | |
|---|---|
| **PDF task** | Validate your search results against the provided test queries. Pay attention to the near-duplicate pairs: can your retrieval tell them apart? Adjust chunking or retrieval if results don't hold up, and note what you changed and why. |
| **Deliverable** | A Python vector search system you trust, with results validated against real queries ✅ |
| **Read first** | [test_queries.md](../../data/phase-2/test_queries.md) · [ms-marco-MiniLM-L-6-v2 model card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2) · [Sentence Transformers docs](https://sbert.net/) (cross-encoders, retrieve and rerank) · [RETRIEVAL_NOTES.md](RETRIEVAL_NOTES.md) (the experiment log) |

### 4.1 Turn the test queries into a harness

"Looks right" isn't validation. [evaluate.py](../../trailmate-search/src/trailmate_search/evaluate.py) turns `test_queries.md` into numbers:

```python
QUERIES = [  # the 10 queries in test_queries.md, with the trails that count as a hit
    ("Something short and dog-friendly, totally flat", {"willow-creek-wander", "old-mill-loop"}),
    ("A waterfall hike but not too crowded", {"cascade-falls-extension"}),
    ...
]
PAIRS = [   # (query, the trail that should win, its near-duplicate twin)
    ("A waterfall hike but not too crowded", "cascade-falls-extension", "cascade-falls-loop"),
    ("quiet version of the popular waterfall hike", "cascade-falls-extension", "cascade-falls-loop"),
    ("easy walk past old ruins", "old-mill-loop", "willow-creek-wander"),
    ("short flat dog walk along a creek", "willow-creek-wander", "old-mill-loop"),
    ...
]
```

- **hit@1:** is an expected trail first? **hit@3:** is one in the top 3? Several queries accept more than one trail, as `test_queries.md` says.
- **Pair checks** are the sharper test. Each pair query asks for `k=10` and passes only if the right twin ranks **above** the other. Two come straight from `test_queries.md`; the other four ask the same thing in different words, and one goes the other way (Willow Creek must win "along a creek").
- It runs **in-process** (`uv run trailmate-search-eval`: embedder + JSONL index, no server) or **against a running service** (`--url http://127.0.0.1:8002`). The `--url` mode works against the Java service too, since the contract is the same.

### 4.2 The first measurement, and why it failed

The Day 2 system (vector only, best chunk per trail) scored **hit@1 6/10**. The misses had two causes:

1. **Bi-encoders blur negation and contrast.** "A waterfall hike *but not too crowded*" is one vector. It can't hold "waterfall AND NOT crowded", so the busier Cascade Falls **Loop** won.
2. **Numbers don't embed.** "Something short and dog-friendly, totally flat" isn't close to "Distance: 2.1 km" or "Dogs Allowed: Yes" in vector space.

### 4.3 What was tried

Three variables, measured with the harness ([RETRIEVAL_NOTES.md](RETRIEVAL_NOTES.md) has every number):

| Variable | Options |
|---|---|
| Embedding model (all 384-d) | `all-MiniLM-L6-v2`, `bge-small-en-v1.5`, `e5-small-v2` |
| Chunk text | **as-written**, or **described** (Details rewritten as words) |
| How a trail is scored from its chunks | **max** (best chunk), **mean-top2**, **rerank** (cross-encoder over 15 candidates, then best chunk) |

The key rows from RETRIEVAL_NOTES (hit@1 · pairs; hit@3 was 10/10 in all of them):

| Model + chunks | max | mean-top2 | **rerank** |
|---|---|---|---|
| MiniLM, as-written | 6/10 · 5/6 | 7/10 · 4/6 | 8/10 · 4/6 |
| MiniLM, described | 6/10 · 3/6 | 4/10 · 4/6 | **10/10 · 5/6** |
| bge-small, described | 8/10 · 5/6 | 8/10 · 5/6 | **10/10 · 5/6** |

(The "MiniLM, described, max" cell is the shipped setup with `RERANK=false`. Re-measured on 2026-11-29 it gives 6/10 · **4/6**, not 3/6: see the `RERANK=false` output below.)

What the numbers taught:

1. **The second stage matters most.** A cross-encoder reads query and chunk together, so it understands "not too crowded". Rerank is the only setting that reached 10/10.
2. **Describing facts in words helps only together with rerank.** On its own it didn't improve hit@1, and RETRIEVAL_NOTES recorded worse pairs: shared words ("easy, short, dog-friendly") make the twins look more alike.
3. **Averaging chunks hurts.** Mean-top2 punishes a trail whose one great section matches while its others don't. Best chunk per trail stays.
4. **Pick the model last.** With rerank and described chunks, MiniLM and bge tie. MiniLM stays: smaller, faster, no query prefix.

### 4.4 What changed in the code

Two changes came out of Day 4:

**1. Facts as words** ([chunking.py](../../trailmate-ingest/src/trailmate_ingest/chunking.py)), using the words a hiker would type:

```python
def describe_details(trail: Trail) -> str:
    ...
    length = "short" if distance < 4 else "medium length" if distance <= 10 else "long"
    climb = ("flat" if gain < 50 else "gentle climbing" if gain < 200
             else "moderate climbing" if gain < 600 else "steep, a big climb")
    friendly = "dog-friendly" if dogs.lower().startswith("yes") else "no dogs allowed"
```

The raw numbers still go to the `trails` columns for display.

**2. A second stage: cross-encoder rerank.** The embedder gained `POST /rerank` and `CrossEncoderReranker`; the search service gained `EmbedderClient.rerank`, `rescored`, and the `RERANK` setting (default `true`):

```python
def rescored(hits: list[ChunkHit], scores: list[float]) -> list[ChunkHit]:
    """The same hits, with the reranker's scores as their ranking scores."""
    return [replace(hit, score=score) for hit, score in zip(hits, scores, strict=True)]
```

The reranker reads **`embedded_text`**, the labelled version, so it also sees which trail and section a chunk belongs to. The cost is about **40 ms** for 15 passages on a laptop CPU.

### 4.5 The remaining miss, and why it's left alone

"quiet version of the popular waterfall hike" should return Cascade Falls **Extension**. The reranker reads "popular waterfall hike" as the Loop, which literally *is* the popular one. Both readings are reasonable, so the request is genuinely ambiguous.

The choice was **not** to over-fit retrieval to one test query. Retrieval ranks; resolving ambiguity is a job for the Phase 3 agent, which can ask the user. Be precise about this in the walkthrough: on this query the Loop scored 2.28 and the Extension −1.39 (measured), a gap of about 3.7. That's *not* a close call by the agent's `CLOSE_CALL_MARGIN` of 1.0, so the agent's flag won't fire. The agent only asks if the model itself notices the ambiguity.

### Day 4: decisions and why

| Decision | Why | Alternative considered |
|---|---|---|
| A measured harness (hit@1, hit@3, pairs) | Changes are judged by numbers, and every experiment is repeatable | Eyeballing results |
| Pair checks with `k=10` and "rank above the twin" | Tests the dataset's hardest property directly | Only hit@k: a twin in 2nd place still "hits" |
| Two-stage retrieval: 15 vector candidates → cross-encoder | Rerank fixes negation and contrast; vectors keep it fast | Cross-encoder over all 51 chunks: fine here, but doesn't scale |
| Facts as words, plus rerank | 10/10 only with both | Either one alone |
| Best chunk per trail (max) | Mean-top2 measured worse | Mean-top2; sum |
| Keep MiniLM | Ties with bge, smaller, no prefix | bge-small (switch = one setting + re-ingest) |
| Leave the "popular waterfall" miss | Genuinely ambiguous; fixing it would over-fit one query | Add a rule for "quiet" or "popular" |

### Day 4: how to verify

```bash
cd trailmate-search
uv run trailmate-search-eval --url http://127.0.0.1:8002      # against the running service
RERANK=false uv run trailmate-search-eval                     # in-process, vector only (Day 2 behaviour)
```

Real output, with rerank (the default):

```text
| # | Query | Top 3 (score) | hit@1 | hit@3 |
| --- | --- | --- | --- | --- |
| 2 | Something short and dog-friendly, totally flat | old-mill-loop (1.52), meadowbrook-path (0.94), hidden-spring-trail (-3.01) | yes | yes |
...
| 9 | A waterfall hike but not too crowded | cascade-falls-extension (3.59), cascade-falls-loop (2.00), thunder-gorge-trail (0.22) | yes | yes |
| 10 | Steep climb with a big payoff view, I don't mind exposure | blackrock-summit (-1.47), ridgeline-overlook (-1.69), eagles-perch-trail (-2.07) | yes | yes |

| Pair query | Should win | Twin | Ranks | OK |
| --- | --- | --- | --- | --- |
| A waterfall hike but not too crowded | cascade-falls-extension | cascade-falls-loop | 1 vs 2 | yes |
| quiet version of the popular waterfall hike | cascade-falls-extension | cascade-falls-loop | 2 vs 1 | NO |
| longer waterfall hike that continues past the falls | cascade-falls-extension | cascade-falls-loop | 1 vs 2 | yes |
| flat dog-friendly walk with some history | old-mill-loop | willow-creek-wander | 1 vs 2 | yes |
| easy walk past old ruins | old-mill-loop | willow-creek-wander | 1 vs 3 | yes |
| short flat dog walk along a creek | willow-creek-wander | old-mill-loop | 1 vs 2 | yes |

hit@1 10/10 · hit@3 10/10 · near-duplicate pairs 5/6
```

Real output, `RERANK=false` (the rows that changed, plus the last line):

```text
| 2 | Something short and dog-friendly, totally flat | hidden-spring-trail (0.39), old-mill-loop (0.37), eagles-perch-trail (0.36) | NO | yes |
| 3 | Looking for a hard scramble with a waterfall | cascade-falls-loop (0.49), blackrock-summit (0.46), thunder-gorge-trail (0.43) | NO | yes |
| 9 | A waterfall hike but not too crowded | cascade-falls-loop (0.56), thunder-gorge-trail (0.54), cascade-falls-extension (0.52) | NO | yes |
| 10 | Steep climb with a big payoff view, I don't mind exposure | ridgeline-overlook (0.48), sunset-bluff-trail (0.45), blackrock-summit (0.45) | NO | yes |
| A waterfall hike but not too crowded | cascade-falls-extension | cascade-falls-loop | 3 vs 1 | NO |

hit@1 6/10 · hit@3 10/10 · near-duplicate pairs 4/6
```

Look at query 9 in both runs: vector-only puts the crowded Loop first; the reranker puts the Extension first. That one row is the case for two-stage retrieval.

### Day 4: pitfalls

- **Tuning on the test set alone.** Ten queries are a small yardstick. The four extra pair queries, written in different words, are a guard against over-fitting; more would be better.
- **Reading a rerank score as a probability.** It's an unbounded logit; only the order matters.
- **Comparing `score` across modes.** With `RERANK=false`, `score` is a cosine (0–1). With rerank, it's a logit (roughly −10 to +10).
- **The reranker reading unlabelled text.** It then can't tell twins apart either. Send `embedded_text`.

### Day 4: try it yourself

1. Change `candidates` to 5, then 30, with `CANDIDATES=…`, and re-run the evaluation. Where does quality stop improving, and what does `took_ms` do?
2. Write three new pair queries of your own for each pair. Do they pass? Add them to `PAIRS` only if the expected answer is unambiguous.
3. Try `EMBEDDER_MODEL=BAAI/bge-small-en-v1.5` (both 384-d): re-ingest to JSONL, restart search, evaluate. Do you get the RETRIEVAL_NOTES numbers?
4. Add MRR (mean reciprocal rank) to `Report`. Which queries does it reward that hit@3 can't tell apart?

### Day 4: check your understanding

1. Bi-encoder vs cross-encoder: which is fast, which is accurate, and how does the pipeline use each?
2. Why did "Something short and dog-friendly" miss before Day 4?
3. Why can describing the facts in words make the pairs *worse* without rerank?
4. What do the pair checks catch that hit@3 doesn't?
5. Why is the "quiet version of the popular waterfall hike" miss left unfixed?

<details><summary>Answers</summary>

1. The bi-encoder (MiniLM) embeds query and chunks separately, so chunk vectors are precomputed and search is fast. The cross-encoder reads each (query, chunk) pair together, which is accurate but slow. So vectors pick 15 candidates, and the cross-encoder re-orders only those.
2. "2.1 km" and "Dogs Allowed: Yes" aren't near "short" and "dog-friendly" in vector space. Numbers and key-value facts embed poorly.
3. The new words ("easy, short, flat, dog-friendly") are shared by both twins, which makes their vectors more alike. Only the cross-encoder, reading the whole query against each chunk, can then pick out the distinguishing details.
4. Whether the *right twin* beats the other. hit@3 counts a hit even when the wrong twin is first and the right one second.
5. It's genuinely ambiguous ("the quiet trail" vs "the popular trail, but quiet"). A fix tuned to that sentence would over-fit one test query. Retrieval returns both; the Phase 3 agent can ask.

</details>

---

## Day 5: Java fundamentals (guided)

| | |
|---|---|
| **PDF task** | Set up a minimal Spring Boot project with Gradle, following along rather than guessing. Practise the basic shape (a controller, a service, a repository) with small exercises, not the real endpoint yet. Connect each piece back to its Python equivalent. |
| **Deliverable** | Comfort with the basic pieces of a Spring Boot project, ahead of building the real thing ✅ (the exercises below; no separate practice project is kept in the repo) |
| **Read first** | [Spring Initializr](https://start.spring.io/) · [Building a RESTful web service](https://spring.io/guides/gs/rest-service/) · [Accessing data with JPA](https://spring.io/guides/gs/accessing-data-jpa/) · [The Gradle wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) · [Java records](https://docs.oracle.com/en/java/javase/21/language/records.html) |

This day teaches with the pieces of [trailmate-search-java](../../trailmate-search-java/README.md) that are plain Spring Boot, and with small exercises you build yourself. Day 6 adds the parts specific to search.

### 5.1 A project from Spring Initializr

The skeleton came from [start.spring.io](https://start.spring.io/): **Gradle - Groovy**, **Java 21**, **Spring Boot 4.2.0**, group `com.iterforge.trailmate`. The dependencies in [build.gradle](../../trailmate-search-java/build.gradle) are what you pick there: Spring Web, Spring Data JPA, Validation, OpenFeign, PostgreSQL Driver.

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}
java { toolchain { languageVersion = JavaLanguageVersion.of(21) } }
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'
    runtimeOnly 'org.postgresql:postgresql'
    ...
}
```

Map each piece to what you know:

| Java / Gradle | Python / uv | Note |
|---|---|---|
| `build.gradle` | `pyproject.toml` | Declares dependencies and tasks |
| **Starters** (`spring-boot-starter-webmvc`) | `fastapi` + `uvicorn` | A starter is a curated bundle: here Spring MVC + embedded Tomcat + Jackson |
| Spring Boot plugin + **BOMs** | `uv.lock` | The BOM picks compatible versions of every library; there's no lock file by default |
| `./gradlew` (**the wrapper**) | installing uv | A script plus a small jar that downloads exactly Gradle 9.9.2 the first time. You never install Gradle. |
| `toolchain { languageVersion = 21 }` | `requires-python = ">=3.14"` | Gradle compiles with a JDK 21 it finds on your machine |
| `./gradlew test` / `bootRun` | `uv run pytest` / `uv run …` | |

The project also adds a **test listener** to `build.gradle` that prints one total line (`Tests: 26 run, 26 passed, …`), and loads Mockito as a Java agent to avoid a JDK warning.

### 5.2 The application class and beans

[TrailmateSearchJavaApplication.java](../../trailmate-search-java/src/main/java/com/iterforge/trailmate/search/TrailmateSearchJavaApplication.java):

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class TrailmateSearchJavaApplication {
    public static void main(String[] args) {
        SpringApplication.run(TrailmateSearchJavaApplication.class, args);
    }
}
```

`@SpringBootApplication` turns on **component scanning**: at startup Spring finds every class in this package (and below) marked `@RestController`, `@Service`, `@Component` or `@Configuration`, creates **one instance (a bean)** of each, and passes them to each other's constructors by type.

In Python you did that wiring by hand in `create_app` and handed objects out with `Depends(...)`. In Spring, the container owns the whole object graph. That's the first *real* difference, not just syntax.

### 5.3 The three-layer shape

Spring projects are usually split into three layers, and the Python service already has the same split:

| Layer | Annotation | Job | Python equivalent |
|---|---|---|---|
| Controller | `@RestController` | HTTP in and out, validation | the route functions in `api.py` |
| Service | `@Service` | The business logic | `SearchService` in `service.py` |
| Repository | an interface extending `JpaRepository` | Database access | `PgvectorRepository` in `repository.py` |

The controller gets the service through its **constructor** (constructor injection):

```java
@RestController
public class SearchController {
    private final SearchService service;
    public SearchController(SearchService service) {   // Spring passes the bean in
        this.service = service;
    }
    @GetMapping("/health")
    public Health health() {
        return new Health("ok", "pgvector", service.countChunks());
    }
    public record Health(String status, String backend, long chunks) {}
}
```

Constructor injection, not `@Autowired` on a field, means a test can just write `new SearchController(mockService)`. The fields are `final`, so a controller can never exist without its service.

### 5.4 Records: Java's data classes

```java
public record SearchRequest(
        @NotNull @Size(min = 1, max = 500) String query,
        @Min(1) @Max(10) Integer k) {
    public SearchRequest {             // the "compact constructor": runs before the fields are set
        if (k == null) { k = 3; }      // pydantic: k: int = Field(default=3, ...)
    }
}
```

A `record` is an immutable data class. The compiler writes the constructor, the accessors (`query()`, `k()`), `equals`, `hashCode` and `toString`. It's the Java version of a frozen `@dataclass` or a pydantic model. The annotations are **Bean Validation** rules, checked wherever `@Valid` appears (Day 6).

`Integer` (boxed, can be `null`), not `int`, is what makes "missing" detectable, so the default can be filled in.

### 5.5 Configuration

[application.properties](../../trailmate-search-java/src/main/resources/application.properties) holds every setting as `${ENV_VAR:default}`:

```properties
server.port=${SERVER_PORT:8003}
trailmate.embedder-url=${EMBEDDER_URL:http://127.0.0.1:8001}
spring.datasource.password=${SPRING_DATASOURCE_PASSWORD:${POSTGRES_PASSWORD}}   # no default: a secret
spring.jpa.hibernate.ddl-auto=none
```

Typed access is a record with `@ConfigurationProperties`, the Java version of a pydantic-settings class:

```java
@ConfigurationProperties("trailmate.search")
public record SearchProperties(@DefaultValue("true") boolean rerank,
                               @DefaultValue("15") int candidates) {}
```

**Relaxed binding** maps `TRAILMATE_SEARCH_RERANK` to `trailmate.search.rerank` automatically. Spring does **not** read a `.env` file, so you export variables first (the run guides show how).

**`ddl-auto=none`** is non-negotiable here: Hibernate never creates, changes or even checks a table. The schema belongs to `001_schema.sql`, and changes to it go through review.

### 5.6 A first test

The cheapest test needs no Spring at all. [RetrievalTest.java](../../trailmate-search-java/src/test/java/com/iterforge/trailmate/search/service/RetrievalTest.java) tests pure functions with JUnit 5, just as pytest tests `retrieval.py`. A **slice** test (`@WebMvcTest`) starts only the web layer and calls it with `MockMvc`, the Java version of `httpx.ASGITransport`. Day 6 covers both.

### Day 5: decisions and why

| Decision | Why | Alternative considered |
|---|---|---|
| Gradle (Groovy DSL) with the wrapper | The PDF's tool; the wrapper pins Gradle 9.9.2, so nobody installs it | Maven; Gradle Kotlin DSL (both fine) |
| Java 21 toolchain | Current LTS; records, text blocks, virtual threads | Java 17 (no virtual threads); 25 (newer than the brief needs) |
| Constructor injection | Testable with plain `new`; immutable fields | Field `@Autowired`: needs Spring or reflection in tests |
| Records for every data shape | Immutable, short, like pydantic models | Classes with getters and setters |
| Every setting as `${ENV:default}` | A beginner can see where each value comes from | Rely on relaxed binding only (works, but invisible) |
| `ddl-auto=none` | The reviewed SQL file owns the schema | Any mode that lets Hibernate write the schema: not allowed |

### Day 5: how to verify

```bash
java -version                       # → openjdk version "21.x"
cd trailmate-search-java
./gradlew --version                 # first run downloads Gradle 9.9.2 into ~/.gradle
./gradlew clean test                # Windows PowerShell: .\gradlew.bat clean test
```

Measured on the build Mac:

```text
Tests: 26 run, 26 passed, 0 failed, 0 skipped
BUILD SUCCESSFUL
```

The HTML report is at `build/reports/tests/test/index.html`.

### Day 5: pitfalls

- **No JDK 21 on the machine.** The build declares a toolchain but no auto-download plugin, so Gradle stops with an error that it can't find a Java installation matching language version 21. Install a JDK 21.
- **A JRE instead of a JDK.** You need the compiler (`javac`).
- **Running `gradle` instead of `./gradlew`.** A different Gradle version may not understand the build. Always use the wrapper.
- **Jackson 3.** Spring Boot 4 uses package `tools.jackson`, not `com.fasterxml.jackson`. Many online examples still show Jackson 2.
- **`@EnableFeignClients` on the application class** breaks the `@WebMvcTest` slices. Put it on its own `@Configuration` class (Day 6).

### Day 5: try it yourself

These are the PDF's "small exercises, not the real endpoint". Do them in a fresh Initializr project (Spring Web only), not in the real service.

1. **Controller:** `GET /hello?name=…` returns `{"greeting":"Hello, …"}` from a record. Test it with `@WebMvcTest` + `MockMvc`.
2. **Service:** move the greeting logic into a `@Service GreetingService`, inject it through the constructor, and test the service with plain JUnit and `new`.
3. **Validation:** make `name` required, 1–20 characters, with `@Size` and `@Validated`. What status do you get by default? (Day 6 changes it.)
4. **Repository:** add Spring Data JPA, an in-memory H2 database and a `schema.sql` that creates a `hike` table. Write an `@Entity Hike(id, name, km)` and `HikeRepository extends JpaRepository<Hike, Long>`, add `List<Hike> findByKmLessThan(double km)`, and test it with `@DataJpaTest`. Spring writes the query from the method name. Keep the schema in the SQL file, as the real project does.
5. For each piece, write one line: "In Python this is…".

### Day 5: check your understanding

1. What does the Gradle wrapper do, and why commit it?
2. What is a bean, and who creates it?
3. Why constructor injection rather than field injection?
4. What does a Java `record` give you, and what's its Python equivalent?
5. Why `Integer k` and not `int k` in `SearchRequest`?

<details><summary>Answers</summary>

1. `gradlew` plus `gradle/wrapper/` download and run the exact Gradle version in `gradle-wrapper.properties` (9.9.2). Everyone builds with the same Gradle without installing it.
2. An object Spring's container creates once at startup (from `@Service`, `@RestController`, `@Component`, Spring Data and Feign interfaces) and passes to constructors that need it.
3. The dependencies are explicit and `final`, and a test can build the object with `new` and mocks, with no Spring context.
4. An immutable data class: constructor, accessors, `equals`, `hashCode`, `toString`, all generated. In Python it's a frozen `@dataclass` or a pydantic model.
5. A boxed `Integer` can be `null`, so the compact constructor can tell "not sent" apart and fill in 3. An `int` would silently be 0.

</details>

---

## Day 6: Java search service (guided build)

| | |
|---|---|
| **PDF task** | Reimplement the Python search service's contract in Spring Boot + pgvector. Call the embedder for the query vector (a Feign client is one reasonable way). Compare the finished Java service with the Python one: where did they genuinely differ, and where was it just syntax? |
| **Deliverable** | A working Java/Spring Boot search service with the same contract, plus written notes on where the two implementations diverged ✅ code, 26 tests, and [PYTHON_VS_JAVA.md](PYTHON_VS_JAVA.md) · ⏳ one run against a real pgvector |
| **Read first** | [Spring Cloud OpenFeign reference](https://docs.spring.io/spring-cloud-openfeign/reference/) · [Spring Data JPA reference](https://docs.spring.io/spring-data/jpa/reference/) (native queries, projections) · [Spring Boot testing](https://docs.spring.io/spring-boot/reference/testing/index.html) · [PYTHON_VS_JAVA.md](PYTHON_VS_JAVA.md) |

### 6.1 The contract, field for field

[TrailResult.java](../../trailmate-search-java/src/main/java/com/iterforge/trailmate/search/api/TrailResult.java) is a record whose components are in the **same order** as the pydantic model:

```java
public record TrailResult(String trailId, String name, String tagline, double score, double similarity,
        String matchedSection, String snippet, String difficulty, Double distanceKm,
        Double elevationGainM, String bestFor, String dogsAllowed) {}
```

- Java names are camelCase; the contract is snake_case. One line in `application.properties` fixes every name, for our responses *and* the Feign bodies sent to the embedder:
  ```properties
  spring.jackson.property-naming-strategy=SNAKE_CASE
  ```
- **Order:** Jackson writes record components in declaration order, so the component order *is* the JSON order.
- **`Double`, not `double`,** for facts that may be missing. They're written as JSON `null`, like `float | None`.

### 6.2 422, not 400

```java
@PostMapping("/search")
public SearchResponse search(@Valid @RequestBody SearchRequest body) {
    return service.search(body.query(), body.k());
}
```

`@Valid` runs the record's rules. Spring's default for a failure is **400**; FastAPI's is **422**, and the contract says 422. [ApiExceptionHandler.java](../../trailmate-search-java/src/main/java/com/iterforge/trailmate/search/api/ApiExceptionHandler.java), a `@RestControllerAdvice`, maps both cases:

```java
@ExceptionHandler(MethodArgumentNotValidException.class)      // a rule failed: empty query, k = 11
@ResponseStatus(HttpStatus.UNPROCESSABLE_CONTENT)
public Map<String, Object> invalidField(MethodArgumentNotValidException e) { ... }

@ExceptionHandler(HttpMessageNotReadableException.class)      // not JSON, or "k": "three"
@ResponseStatus(HttpStatus.UNPROCESSABLE_CONTENT)
public Map<String, Object> unreadableBody(HttpMessageNotReadableException e) { ... }
```

The error body loosely follows FastAPI's `{"detail": [{"loc": [...], "msg": "..."}]}`. Nothing in the contract depends on the exact error text.

### 6.3 pgvector from JPA: a native query

JPQL, JPA's portable query language, knows neither `<=>` nor the `vector` type. And JDBC has no `vector` type either. So [TrailChunkRepository.java](../../trailmate-search-java/src/main/java/com/iterforge/trailmate/search/data/TrailChunkRepository.java) uses a **native** query and passes the vector **as text**:

```java
@Query(value = """
        SELECT c.trail_id      AS "trailId",
               c.section       AS "section",
               c.embedded_text AS "embeddedText",
               1 - (c.embedding <=> CAST(:query AS vector)) AS "similarity",
               CAST(t.distance_km AS double precision)      AS "distanceKm",
               ...
        FROM trail_chunks AS c
        JOIN trails AS t ON t.trail_id = c.trail_id
        ORDER BY c.embedding <=> CAST(:query AS vector)
        LIMIT :limit
        """, nativeQuery = true)
List<ChunkRow> findNearest(@Param("query") String query, @Param("limit") int limit);
```

- **The vector as text:** `SearchService.toVectorLiteral` formats it as pgvector's text form, `[0.1,0.2,...]`, and `CAST(:query AS vector)` converts it inside Postgres. (Python registers a pgvector adapter with psycopg instead.)
- **`ChunkRow` is an interface projection:** you write only getters, and Spring Data matches `getTrailId()` to the column aliased `"trailId"`.
- **The aliases are double-quoted.** Postgres folds unquoted names to lower case (`trailid`), and the getter would then return `null`.
- **`REAL` columns are cast to `double precision`** to match the `Double` getters.
- [TrailChunk.java](../../trailmate-search-java/src/main/java/com/iterforge/trailmate/search/data/TrailChunk.java) is a read-only `@Entity` for `trail_chunks` **without** the `embedding` column. JPA has no type for it, and only the native query needs it. The entity exists so `JpaRepository` can give you `count()` for `/health`.

### 6.4 The embedder through Feign

[EmbedderClient.java](../../trailmate-search-java/src/main/java/com/iterforge/trailmate/search/embedder/EmbedderClient.java) is an interface. OpenFeign generates the HTTP code at startup:

```java
@FeignClient(name = "embedder", url = "${trailmate.embedder-url}")
public interface EmbedderClient {
    @PostMapping("/embed")  EmbedResponse embed(@RequestBody EmbedRequest request);
    @PostMapping("/rerank") RerankResponse rerank(@RequestBody RerankRequest request);

    default List<Float> embedQuery(String text) {     // a default method: not an HTTP call
        return embed(new EmbedRequest(List.of(text), "query")).embeddings().get(0);
    }
    record EmbedRequest(List<String> texts, String inputType) {}   // inputType → "input_type"
    ...
}
```

- **Declarative vs imperative.** In Python you wrote the `post(...)` call. Here you describe the endpoint and Feign writes the call. A non-2xx answer throws `FeignException`, like `raise_for_status()`.
- [FeignConfig.java](../../trailmate-search-java/src/main/java/com/iterforge/trailmate/search/embedder/FeignConfig.java) holds `@EnableFeignClients` on its own `@Configuration` class, so the `@WebMvcTest` slices (which skip Feign) still start.
- Timeouts are 30 s, the same as the Python httpx client (`spring.cloud.openfeign.client.config.embedder.*-timeout`).
- **Feign is blocking.** That fits Spring MVC's thread per request. The Python client *must* be async, or it would block the event loop.

### 6.5 The service: the same algorithm

[SearchService.java](../../trailmate-search-java/src/main/java/com/iterforge/trailmate/search/service/SearchService.java) reads almost line for line like `service.py`:

```java
List<Float> vector = embedder.embedQuery(query);
int limit = Math.max(properties.candidates(), k);
List<ChunkHit> hits = repository.findNearest(toVectorLiteral(vector), limit).stream()
        .map(ChunkHit::from).toList();
if (properties.rerank() && !hits.isEmpty()) {
    List<String> documents = hits.stream().map(ChunkHit::embeddedText).toList();
    hits = Retrieval.rescored(hits, embedder.rerankScores(query, documents));
}
List<TrailResult> results = Retrieval.bestChunkPerTrail(hits, k).stream()
        .map(SearchService::toResult).toList();
```

- [Retrieval.java](../../trailmate-search-java/src/main/java/com/iterforge/trailmate/search/service/Retrieval.java) is `retrieval.py` in Java. `LinkedHashMap.putIfAbsent` is the `dict.setdefault` trick, and a size check replaces `zip(..., strict=True)`.
- **Rounding matches Python's `round()`:** `BigDecimal.setScale(places, RoundingMode.HALF_EVEN)` (banker's rounding), 4 places for scores, 1 for `took_ms`.
- **The log line is metadata only:** `search k=3 candidates=15 results=3 took_ms=… top_trail=…`.
- **Request ids** (a Phase 4 extra): `RequestIdFilter` takes or makes an `X-Request-ID`, puts it in the logging MDC and clears it afterwards; `RequestIdForwarder`, a Feign interceptor, sends it on to the embedder.

### 6.6 Tests: the same strategy, different tools

| Test | Kind | What it proves | Python twin |
|---|---|---|---|
| `RetrievalTest` | plain JUnit | best chunk per trail, top `k`, rescoring, count mismatch | `test_keeps_only_the_best_chunk_of_each_trail` |
| `SearchServiceTest` | JUnit + Mockito | rerank on/off, rerank changes the order, **15 candidates**, vector text `[1.0,0.0,0.0]`, rounding | `test_rerank_can_change_the_order` |
| `SearchControllerTest` | `@WebMvcTest` slice + MockMvc | the **exact JSON string** (names and order), nulls, default `k`, six 422 cases, a 501-char query | `test_search_endpoint_contract` |
| `RequestIdFilterTest` | JUnit + servlet mocks | id echoed, generated, sanitized; forwarded by Feign | `test_the_request_id_is_forwarded_to_the_embedder` |
| `TrailmateSearchJavaApplicationTests` | `@SpringBootTest`, database excluded | the whole app wires up; real Feign HTTP to a stub embedder on 127.0.0.1 | — |

The contract test compares the response **as a string**, so a renamed or reordered field fails it:

```java
String expected = """
        {"query":"easy walk past old ruins",\
        "results":[{"trail_id":"old-mill-loop","name":"Old Mill Loop","tagline":"Ruins and a creek",\
        "score":8.2173,"similarity":0.4792,"matched_section":"Overview",\
        ...
        "took_ms":131.2}""";
```

Spring Initializr's default `contextLoads()` test needed a live Postgres. It was **replaced** by the full-context test with the database auto-configuration excluded.

### 6.7 The comparison notes

The PDF's written deliverable is [PYTHON_VS_JAVA.md](PYTHON_VS_JAVA.md). Its verdicts, in one table:

| Genuinely different | Only syntax (same idea) |
|---|---|
| Concurrency: one event loop vs a thread per request (and virtual threads) | Validation rules (`Field(ge=1)` vs `@Min(1)`) |
| Who builds the objects: `create_app` vs the Spring container | Configuration (pydantic-settings vs `application.properties`) |
| Sending a vector: psycopg adapter vs text + `CAST` in a native query | JSON naming (snake_case fields vs a naming strategy) |
| HTTP client: imperative httpx vs declarative Feign | Tests (fakes vs mocks; ASGITransport vs MockMvc) |
| Startup time and memory at rest; behaviour under CPU load | Build tools (uv vs Gradle) |

What stayed exactly the same: the contract, the SQL, the policy (15 candidates → rerank → best per trail → top k), and the rounding. Python alone has the memory backend and the evaluation script; the Java service needs pgvector.

### Day 6: decisions and why

| Decision | Why | Alternative considered |
|---|---|---|
| Native query + text vector + `CAST` | JPQL and JDBC know no `vector` type; no extra library needed | Hibernate's vector module or a custom type: more moving parts |
| Interface projection (`ChunkRow`) | Rows map to getters with no entity for the join | Map `Object[]` by index: fragile |
| JPA at all, for one query | Learning JPA is part of the exercise | `JdbcClient`: honestly simpler here |
| Feign (declarative) | The PDF suggests it; one interface, typed records | `RestClient`: imperative, like httpx |
| `@RestControllerAdvice` → 422 | Same contract as FastAPI | Accept Spring's 400 (breaks the contract) |
| Its own port (8003) | Runs next to the Python service and the embedder | Reuse 8002 |
| No memory backend in Java | The point was the JPA + pgvector path | A port of `InMemoryRepository` (would make it demo-able without Docker) |

### Day 6: how to verify

```bash
cd trailmate-search-java
./gradlew clean test          # → Tests: 26 run, 26 passed, 0 failed, 0 skipped
```

**Running it for real needs pgvector**, which has **not been done** on the build Mac (no Docker). The steps are in [Closing the pgvector check](#closing-the-pgvector-check). Once it runs, this should give the same trails in the same order as the Python service:

```bash
curl -s http://127.0.0.1:8003/health          # expect {"status":"ok","backend":"pgvector","chunks":51}
uv run --directory trailmate-search trailmate-search-eval --url http://127.0.0.1:8003
```

(The JSON example in the Java README has the same numbers as the Python service's live answer above. It comes from the Python run and the contract test, not from a live Java run.)

### Day 6: pitfalls

- **Unquoted aliases** fold to lower case, and the projection getters quietly return `null`.
- **Letting Hibernate manage the schema.** Keep `ddl-auto=none`: the SQL file owns the schema, and changes to it go through review.
- **Forgetting the naming strategy:** the response says `trailId`, and the embedder gets `inputType` and rejects the request with 422.
- **Expecting Spring to read `.env`.** It doesn't. Export the variables, or `bootRun` fails to connect because the password is missing.
- **`gradlew.bat test` in PowerShell.** PowerShell doesn't run programs from the current folder by name: use `.\gradlew.bat test`.

### Day 6: try it yourself

1. Remove the double quotes from `AS "trailId"` and run the tests. Which test catches it, if any? (Hint: none of them hits a real database. What does that tell you about the gap?)
2. Change the naming strategy back to the default and run `SearchControllerTest`. Read the failure message.
3. Turn on `spring.threads.virtual.enabled=true` and run the tests again. What changes in the code? (Nothing: that's the point.)
4. Port `InMemoryRepository` to Java behind a `ChunkStore` interface, selected by a property, so the Java service can run without Docker. Write `SearchServiceTest` cases for it first.
5. Replace Feign with Spring's `RestClient` in a branch. Which tests change, and which don't?

### Day 6: check your understanding

1. Why does the Java repository use a native query, and how does the vector reach Postgres?
2. Why are the column aliases double-quoted?
3. How does the Java service return 422 instead of Spring's default?
4. What does Feign generate, and why is blocking fine here?
5. Name three genuine differences between the two services, and two that were only syntax.

<details><summary>Answers</summary>

1. JPQL can't express `<=>` or the `vector` type, so the SQL is sent unchanged with `nativeQuery = true`. JDBC has no vector type either, so the service formats the vector as `[0.1,...]` text and `CAST(:query AS vector)` converts it in Postgres.
2. Postgres folds unquoted identifiers to lower case. The projection getter `getTrailId()` needs a column named exactly `trailId`.
3. `ApiExceptionHandler`, a `@RestControllerAdvice`, catches `MethodArgumentNotValidException` (a rule failed) and `HttpMessageNotReadableException` (bad JSON or wrong type) and answers `UNPROCESSABLE_CONTENT`.
4. An implementation of the `EmbedderClient` interface, created as a bean at startup, that does the HTTP calls. Spring MVC gives each request its own thread, so a blocking call only holds that thread.
5. Genuine: the concurrency model, who builds the object graph, how the vector parameter is sent, imperative vs declarative HTTP, startup and memory. Syntax: validation annotations vs `Field`, configuration files, JSON naming, the test and build tools.

</details>

---

## Definition of Done: evidence

| PDF Definition of Done | Status | Evidence |
|---|---|---|
| `trailmate-embedder` returns real vectors with no external dependencies | ✅ | [api.py](../../trailmate-embedder/src/trailmate_embedder/api.py); live `/embed` (384-d, unit length) and `/rerank` above; 12 tests + 2 real-model tests. The models download once from Hugging Face, then run fully offline. |
| `trailmate-search` (Python) returns real, similarity-ranked results | ✅ memory backend · ⏳ pgvector backend | [service.py](../../trailmate-search/src/trailmate_search/service.py), [repository.py](../../trailmate-search/src/trailmate_search/repository.py); live search above; 14 tests. pgvector: unit-tested only, see [Closing the pgvector check](#closing-the-pgvector-check). |
| Your ingestion and chunking approach is documented and defensible | ✅ | [chunking.py](../../trailmate-ingest/src/trailmate_ingest/chunking.py) (docstring), [trailmate-ingest README](../../trailmate-ingest/README.md), Day 3 here; 13 tests including `test_whole_dataset_gives_51_chunks`. Postgres target not yet run. |
| Retrieval is validated against the provided test queries, including the near-duplicate pairs | ✅ | [evaluate.py](../../trailmate-search/src/trailmate_search/evaluate.py), [RETRIEVAL_NOTES.md](RETRIEVAL_NOTES.md); live: hit@1 10/10, hit@3 10/10, pairs 5/6 (6/10 and 4/6 with `RERANK=false`); the one miss explained |
| `trailmate-search-java` reproduces the same contract, built with guidance | ✅ code and tests · ⏳ one run against pgvector | [trailmate-search-java](../../trailmate-search-java/README.md); `./gradlew clean test` → 26/26; `SearchControllerTest` pins the exact JSON |
| Written notes compare the Python and Java implementations | ✅ | [PYTHON_VS_JAVA.md](PYTHON_VS_JAVA.md) |

Checks run on the build Mac: `ruff check` on all three Python services ("All checks passed!"), and strict `mypy` ("Success: no issues found" in 4, 6 and 9 source files).

---

## Appendix

### Cheat sheet

| Task | Command (from the folder named) |
|---|---|
| Install / update the environment | `uv sync --all-packages` (from anywhere in the repo: one shared `.venv` at the root) |
| Start the embedder | `trailmate-embedder/`: `uv run trailmate-embedder` (:8001) |
| Show the chunks | `trailmate-ingest/`: `uv run trailmate-ingest --dry-run` |
| Build the JSONL index | `trailmate-ingest/`: `uv run trailmate-ingest --target jsonl` |
| Load into pgvector | `trailmate-ingest/`: `DATABASE_URL=… uv run trailmate-ingest --target postgres` |
| Search (no Docker) | `trailmate-search/`: `SEARCH_BACKEND=memory uv run trailmate-search` (:8002) |
| Search (pgvector) | `trailmate-search/`: `DATABASE_URL=… uv run trailmate-search` |
| Evaluate | `trailmate-search/`: `uv run trailmate-search-eval --url http://127.0.0.1:8002` · `RERANK=false uv run trailmate-search-eval` |
| Start Postgres + pgvector | repo root: `docker compose -f infra/docker-compose.yml --env-file infra/.env up -d` |
| Java tests / run | `trailmate-search-java/`: `./gradlew clean test` · `./gradlew bootRun` (:8003) |
| Python tests and lint | each folder: `uv run pytest -q && uv run ruff check . && uv run mypy src` |
| Install and present | [RUN-ON-MAC.md](RUN-ON-MAC.md) · [RUN-ON-WINDOWS.md](RUN-ON-WINDOWS.md) · [walkthrough.md](walkthrough.md) |

### Closing the pgvector check

This closes every ⏳ above. It needs Docker (Docker Desktop or Colima on the Mac; Docker Desktop with WSL 2 on Windows). Mac commands are below; the PowerShell versions are in [RUN-ON-WINDOWS.md, Step 9](RUN-ON-WINDOWS.md#step-9-pgvector-with-docker).

```bash
cd ai-engineering
cp infra/.env.example infra/.env                                        # first time only
printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 16)" >> infra/.env  # your own value, never shown
docker compose -f infra/docker-compose.yml --env-file infra/.env up -d
docker compose -f infra/docker-compose.yml ps                           # STATUS: healthy

set -a; source infra/.env; set +a                                       # exports POSTGRES_PASSWORD
export DATABASE_URL="postgresql://trailmate:${POSTGRES_PASSWORD}@127.0.0.1:5433/trailmate"
(cd trailmate-ingest && uv run trailmate-ingest --target postgres)     # expect: loaded into Postgres
(cd trailmate-search && PORT=8012 uv run trailmate-search)              # pgvector on a spare port; own terminal
uv run --directory trailmate-search trailmate-search-eval --url http://127.0.0.1:8012
(cd trailmate-search-java && ./gradlew bootRun)                         # own terminal; :8003
uv run --directory trailmate-search trailmate-search-eval --url http://127.0.0.1:8003
```

Each terminal that starts a service needs the `set -a; source infra/.env; set +a` and `export DATABASE_URL=…` lines first.

What "closed" looks like:

- Both `/health` calls report `"backend":"pgvector","chunks":51`.
- Both evaluations print `hit@1 10/10 · hit@3 10/10 · near-duplicate pairs 5/6`. HNSW is approximate, but at 51 rows the ranking should match the memory backend.
- Running the Postgres ingest a second time still gives 51 chunks (idempotence).

If an evaluation differs, the first suspects are the vector format (Java's text literal), the alias quoting, and whether both indexes were built from the same embedder model.

### Mastery drill: questions to answer without notes

1. Draw the Phase 2 architecture from memory, with ports, and say which service owns which model.
2. Trace "A waterfall hike but not too crowded" through the system. Which trail does each stage put first, and why do they disagree?
3. Why are there two numbers on each result, and which one would you show a user?
4. A teammate wants to switch to a 768-dimension model. List every change, in order, including who reviews the schema change.
5. What does the label in `"Cascade Falls Loop — Trail Notes: …"` protect against? Prove it with an experiment.
6. Which parts of the system are verified live, and which only by unit tests? How would you close the gap?
7. Explain virtual threads to a Python developer in three sentences, using `async`/`await` as the comparison.
8. The agent's close-call margin is 1.0. Should "quiet version of the popular waterfall hike" trigger it? Look at the measured scores and argue both ways.

### What Phase 3 plugs into this

The Phase 3 agent calls `POST /search` as a tool, reads `score`, `matched_section` and the facts, and flags a close call when the top two scores are near each other, so ambiguity is resolved by asking, not by tuning retrieval. Request ids (Phase 4) flow from the agent through search to the embedder.
