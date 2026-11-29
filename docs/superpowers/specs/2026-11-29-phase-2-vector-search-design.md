# Phase 2 design: TrailMate vector search (as built)

- **Date:** 2026-11-29
- **Source brief:** `Training Module/Phase 2 - Applied Vector Search.pdf` (IterForge training program, Phase 2 of 4)
- **Status:** as-built. This document records what was built and why, after the fact. It isn't a plan to approve.
- **Companions:** [BUILD-GUIDE.md](../../phase-2/BUILD-GUIDE.md) (day by day), [RETRIEVAL_NOTES.md](../../phase-2/RETRIEVAL_NOTES.md) (experiments), [PYTHON_VS_JAVA.md](../../phase-2/PYTHON_VS_JAVA.md) (comparison), [RUN-ON-MAC.md](../../phase-2/RUN-ON-MAC.md), [RUN-ON-WINDOWS.md](../../phase-2/RUN-ON-WINDOWS.md), [walkthrough.md](../../phase-2/walkthrough.md).

## 1. Intent and why

Phase 1 answered with templates and a model that had no data. Phase 2 gives TrailMate **real data and semantic search** over it: a question and a trail write-up rarely share the same words, so the system compares meaning (vectors) rather than wording.

The brief asks for this in two halves:

- **Days 1–4, Python:** an embedding service, a similarity search service, and your own chunking and retrieval design, validated against provided test queries, including near-duplicate trails.
- **Days 5–6, Java:** rebuild the search service with Spring Boot, guided, as a deliberate architectural pattern (search services are often JVM services in production), then write down where the two implementations genuinely differ.

The trainee's goals, as in Phase 1: meet the Definition of Done, master the technologies, and give a live walkthrough.

## 2. Goals

From the PDF's Definition of Done:

1. `trailmate-embedder` returns real vectors with no external dependencies.
2. `trailmate-search` (Python) returns real, similarity-ranked results.
3. The ingestion and chunking approach is documented and defensible.
4. Retrieval is validated against the provided test queries, including the near-duplicate pairs.
5. `trailmate-search-java` reproduces the same contract as the Python service.
6. Written notes compare the two implementations: what genuinely differed, and what was just syntax.

Added by the build:

7. Retrieval quality is **measured**, not eyeballed: a repeatable harness reporting hit@1, hit@3 and pair checks.
8. Everything except the database path runs on a machine **without Docker**.

## 3. Non-goals

- Answering questions or generating text from the results (RAG). Phase 3's agent consumes `/search`.
- Hybrid (keyword + vector) search, query rewriting, metadata filters (e.g. "dogs allowed" as a SQL filter).
- Large-scale concerns: sharding, index tuning beyond defaults, batch re-embedding pipelines.
- Authentication, rate limiting, deployment.
- A web UI. `curl` and the evaluation script are the interface.
- Tuning retrieval to win every test query (see 10.1).

## 4. Anti-goals (failures even if everything "works")

- A service creates or alters the schema. The schema is one reviewed SQL file; no ORM manages it.
- A secret in the repo. Passwords come from `${POSTGRES_PASSWORD}`, generated locally into a git-ignored `infra/.env`.
- User query text in logs. Logs carry lengths, counts, ids and timings only.
- A default test suite that needs a model download, a running service or a database.
- Two services that disagree on the contract while claiming it's the same one.
- Claiming something was verified when it wasn't (pgvector, Windows).

## 5. Constraints

| Area | Constraint |
|---|---|
| Tools (fixed by the PDF) | uv, sentence-transformers, FastAPI, PostgreSQL + pgvector, Spring Boot + Gradle, Spring Data JPA, a Feign client, pytest / ruff / mypy, Docker Compose |
| Data | The provided package, used as-is: 16 trail markdown files, `test_queries.md`, an optional chunking guide ([data/phase-2/](../../../data/phase-2/)) |
| Machine | Apple silicon Mac, macOS 27.0.1, uv 0.13.7, Python 3.14, OpenJDK 21. **No Docker.** A Windows laptop is the second target, never used to test. |
| Versions | all-MiniLM-L6-v2 (384-d), cross-encoder ms-marco-MiniLM-L-6-v2, pgvector image `0.8.7-pg17`, Spring Boot 4.2.0, Spring Cloud 2026.0.0, Gradle 9.9.2 (wrapper), Java 21 toolchain |
| Org policy | No hard-coded secrets (`${VAR}` placeholders). The ORM never changes the schema (`ddl-auto=none`). Don't connect to non-local databases. Work on a branch. |
| Network | Every service binds to `127.0.0.1`. Postgres publishes on `127.0.0.1:5433`. Models download once from Hugging Face, then run offline. |

## 6. Approaches considered

### 6.1 Where the model runs

| # | Approach | Trade-offs | Verdict |
|---|---|---|---|
| 1 | **A separate embedder service** used by ingest and both search services | One model in memory; identical vectors everywhere; swapping the model is one setting. Costs an HTTP hop (a few ms). | **Picked** |
| 2 | The model as a library inside each service | No hop, but three copies in memory, and Java can't load a sentence-transformers model easily | Rejected |
| 3 | A hosted embedding API | Breaks "no external dependencies" | Out of scope |

### 6.2 Chunking unit

| # | Approach | Verdict |
|---|---|---|
| 1 | **One chunk per `##` section, labelled `"<Trail> — <Section>: "`, no overlap**, sentence split above 1,500 chars | **Picked.** Sections are short and single-topic; the label keeps near-duplicates apart. |
| 2 | Fixed-size character or token windows with overlap | Rejected: cuts sentences, mixes topics, duplicates text |
| 3 | One chunk per trail | Rejected: blurs a long doc's sections into one vector |

### 6.3 How a trail is scored from its chunks

Measured with the harness ([RETRIEVAL_NOTES.md](../../phase-2/RETRIEVAL_NOTES.md)):

| # | Approach | Result (MiniLM, described chunks) | Verdict |
|---|---|---|---|
| 1 | Best chunk per trail by cosine (max) | hit@1 6/10 | Kept as the dedupe step, not enough alone |
| 2 | Mean of the top two chunks | hit@1 4/10 | Rejected: punishes trails with one great section |
| 3 | **15 vector candidates → cross-encoder rerank → best chunk per trail** | **hit@1 10/10, pairs 5/6** | **Picked** |

The embedding model was compared too (MiniLM, bge-small, e5-small). With rerank, MiniLM and bge-small tie, so MiniLM stays: smaller, no query prefix.

### 6.4 Storage when Docker isn't available

| # | Approach | Verdict |
|---|---|---|
| 1 | **Two backends behind one `ChunkRepository` protocol:** pgvector, and numpy over a JSONL index written by the same ingest | **Picked.** Everything except the SQL runs on the build machine, with identical vectors. |
| 2 | pgvector only | Rejected: nothing runnable on the build machine |
| 3 | A local Postgres installed with Homebrew | Possible, but would diverge from the compose setup both machines are meant to use |

### 6.5 Java data access and HTTP client

| Choice | Picked | Alternative | Why |
|---|---|---|---|
| Vector query | JPA **native** query, vector sent as text with `CAST(:query AS vector)` | Hibernate's vector type support; `JdbcClient` | JPQL can't express `<=>`; no extra library; JPA is part of the exercise (`JdbcClient` would honestly be simpler) |
| Row mapping | Interface projection `ChunkRow` | `Object[]` by index | Named, typed getters |
| Embedder client | OpenFeign interface | `RestClient` | The PDF suggests Feign; declarative contrast with httpx is the lesson |

## 7. Design

### 7.1 Repo layout (Phase 2 parts)

```
ai-engineering/
├── data/phase-2/                trails/*.md (16), test_queries.md, CHUNKING_AND_RETRIEVAL_GUIDE.md
├── data/index/                  generated by ingest --target jsonl: chunks.jsonl, trails.json
├── infra/
│   ├── docker-compose.yml       pgvector/pgvector:0.8.7-pg17 on 127.0.0.1:5433
│   ├── .env.example             comments only; your own POSTGRES_PASSWORD goes in infra/.env
│   └── postgres/init/001_schema.sql
├── trailmate-embedder/          FastAPI :8001 — /embed, /rerank, /health
├── trailmate-ingest/            CLI — parse → chunk → embed → load (jsonl | postgres)
├── trailmate-search/            FastAPI :8002 — /search, /health; trailmate-search-eval
├── trailmate-search-java/       Spring Boot :8003 — /search, /health
└── docs/phase-2/                BUILD-GUIDE, RUN-ON-MAC/WINDOWS, walkthrough, RETRIEVAL_NOTES, PYTHON_VS_JAVA
```

The embedder and Python search also depend on `trailmate-observability` (added in Phase 4) for JSON logs and request ids.

### 7.2 Schema

[001_schema.sql](../../../infra/postgres/init/001_schema.sql), run by Postgres on the volume's first start, owned by no service:

| Table | Columns | Notes |
|---|---|---|
| `trails` | `trail_id` PK (file name), `name`, `tagline`, `difficulty`, `distance_km`, `elevation_gain_m`, `best_for`, `dogs_allowed` | Facts from the Details section, quotable exactly |
| `trail_chunks` | `id`, `trail_id` FK (cascade), `section`, `position`, `content`, `embedded_text`, `embedding vector(384)`; unique (`trail_id`, `section`) | `content` is shown; `embedded_text` (label + text) produced the vector and is what the reranker reads |
| index | `hnsw (embedding vector_cosine_ops)` | Irrelevant at 51 rows; there to practise the pattern |

### 7.3 Ingest

- **Parse:** `# Title`, `*tagline*`, `## Section` blocks, and `- Key: Value` facts in Details.
- **Chunk:** one per section; tagline prepended to Overview; Details replaced by a sentence in words (short / medium length / long; flat / gentle / moderate / steep; dog-friendly / no dogs allowed); label `"<Trail> — <Section>: "`; split on sentences above 1,500 chars. 16 trails → 51 chunks.
- **Embed:** `POST /embed`, `input_type: "document"`, batches of 32.
- **Load:** Postgres in one transaction (upsert trail, delete its chunks, insert new ones: idempotent), or JSONL files. Ingest writes data only, never schema.

### 7.4 Search pipeline

```
query ─▶ /embed (input_type=query) ─▶ nearest max(15, k) chunks by cosine
      ─▶ /rerank (cross-encoder over embedded_text)      [RERANK=true, default]
      ─▶ best chunk per trail ─▶ top k trails
```

`score` is the rerank score (or the cosine when `RERANK=false`); `similarity` is always the cosine. Both rounded to 4 places; `took_ms` to 1.

### 7.5 Evaluation

[evaluate.py](../../../trailmate-search/src/trailmate_search/evaluate.py): the 10 queries from `test_queries.md` with their accepted trails (hit@1, hit@3, `k=3`), and 6 pair queries (2 from the data, 4 rephrasings; `k=10`; the intended twin must rank above the other). In-process, or `--url` against any service with the contract (Python or Java).

### 7.6 Configuration

| Service | Mechanism | Variables |
|---|---|---|
| embedder | pydantic-settings, prefix `EMBEDDER_` | `EMBEDDER_MODEL`, `EMBEDDER_RERANKER`, `EMBEDDER_PORT`, `EMBEDDER_MAX_TEXTS` (64), `EMBEDDER_QUERY_PREFIX`, `EMBEDDER_DOCUMENT_PREFIX`, `EMBEDDER_LOG_JSON` |
| ingest | CLI flags, env fallback | `--embedder-url`/`EMBEDDER_URL`, `--database-url`/`DATABASE_URL`, `--target`, `--dry-run` |
| search (Python) | pydantic-settings, no prefix | `SEARCH_BACKEND` (`pgvector`\|`memory`), `DATABASE_URL`, `RERANK`, `CANDIDATES` (15), `EMBEDDER_URL`, `PORT` (8002) |
| search (Java) | `application.properties`, every value `${ENV:default}` | `SERVER_PORT` (8003), `EMBEDDER_URL`, `SPRING_DATASOURCE_URL`, `POSTGRES_PASSWORD`/`SPRING_DATASOURCE_PASSWORD` (no default), `TRAILMATE_SEARCH_RERANK`, `TRAILMATE_SEARCH_CANDIDATES`; `ddl-auto=none`; Jackson `SNAKE_CASE` |
| Postgres | compose | `POSTGRES_PASSWORD` from `infra/.env`, required (`${POSTGRES_PASSWORD:?…}`) |

### 7.7 Testing

| Service | Default suite | Opt-in |
|---|---|---|
| embedder | 12 tests with a hash-based fake embedder and a word-overlap fake reranker | 2 real-model tests, `RUN_MODEL_TESTS=1` |
| ingest | 13 tests over the real data files (parse, chunk, 51 chunks, JSONL round-trip, CLI) | — |
| search (Python) | 14 tests: retrieval policy, in-memory cosine, rerank ordering, contract, 422s, health, evaluation, request-id forwarding | — |
| search (Java) | 26 tests: JUnit, Mockito, `@WebMvcTest` slice (exact JSON string), full context with a stub embedder over real HTTP, database excluded | — |

No test touches a real database. That's the documented gap (section 9).

## 8. API contract

Both search services implement exactly this. The Java service's `SearchControllerTest` pins the JSON byte for byte.

### `POST /search`

Request:

| Field | Type | Rule | Default |
|---|---|---|---|
| `query` | string | 1–500 characters | required |
| `k` | integer | 1–10, distinct trails to return | 3 |

Response `200`, fields in this order:

```json
{
  "query": "easy walk past old ruins",
  "results": [
    {
      "trail_id": "old-mill-loop",
      "name": "Old Mill Loop",
      "tagline": "A flat, easy loop past the ruins of a 19th-century mill, dog-friendly throughout.",
      "score": 8.2173,
      "similarity": 0.4792,
      "matched_section": "Overview",
      "snippet": "A flat, easy loop past the ruins ... ",
      "difficulty": "Easy",
      "distance_km": 2.5,
      "elevation_gain_m": 20.0,
      "best_for": "Dogs, casual walks, a bit of local history",
      "dogs_allowed": "Yes, on leash"
    }
  ],
  "took_ms": 84.3
}
```

| Field | Meaning |
|---|---|
| `score` | Ranking score: cross-encoder logit (unbounded) with rerank on; the cosine with rerank off. 4 decimals. |
| `similarity` | Cosine similarity of the trail's best chunk, at most 1. 4 decimals. |
| `matched_section`, `snippet` | The best chunk's section name and its text as written (not the labelled text) |
| facts | From `trails`; any may be `null` |
| `took_ms` | Server-side time for the whole search, 1 decimal |

Errors: an invalid body (missing or empty `query`, `query` over 500 chars, `k` outside 1–10, wrong type, not JSON) → **422** with `{"detail": [...]}`. The detail's exact shape differs between FastAPI and Spring; nothing depends on it. An embedder failure → 500.

### `GET /health`

`{"status": "ok", "backend": "memory" | "pgvector", "chunks": <int>}`. The Java service always reports `pgvector`.

### Embedder (internal)

| Endpoint | Request | Response |
|---|---|---|
| `POST /embed` | `{"texts": [str, 1–64 items, each 1–8000 chars], "input_type": "query" \| "document"}` | `{"model", "dimensions", "embeddings": [[float]]}`, unit vectors |
| `POST /rerank` | `{"query": str (1–2000), "documents": [str, 1–64 items]}` | `{"model", "scores": [float]}`, same order as `documents` |
| `GET /health` | — | `{"status", "model", "dimensions", "reranker"}` |

### Request ids (Phase 4 addition)

An incoming `X-Request-ID` (or a generated one) is echoed, forwarded on both embedder calls, and logged as `request_id` by all three services.

## 9. Verification status and acceptance

| Day | Done when | Status |
|---|---|---|
| 1 | `/embed` returns 384-d unit vectors for arbitrary text; tests pass without a download | ✅ live and tested |
| 2 | `/search` returns similarity-ranked distinct trails; 422 at the boundary | ✅ memory backend live · ⏳ pgvector backend never run |
| 3 | 16 trails → 51 labelled chunks, loaded and searchable | ✅ JSONL target live · ⏳ Postgres target never run |
| 4 | The harness shows hit@1 10/10, hit@3 10/10, pairs 5/6 (vs 6/10, 10/10, 4/6 without rerank); changes and reasons recorded | ✅ re-measured 2026-11-29 |
| 5 | Spring Boot basics practised and mapped to Python | ✅ as exercises in the build guide; no practice project kept in the repo |
| 6 | Java service with the same contract; comparison notes written | ✅ 26/26 tests, PYTHON_VS_JAVA.md · ⏳ never run against a database |

**Not verified anywhere:** Postgres + pgvector, both services' SQL paths, idempotence of the Postgres load, and the whole Windows guide. Closing steps: [BUILD-GUIDE → Closing the pgvector check](../../phase-2/BUILD-GUIDE.md#closing-the-pgvector-check).

Measured timings (Mac, CPU): rerank about 40 ms for 15 passages; the first query embed about 400 ms, later searches 30–85 ms end to end.

## 10. Left open

### 10.1 Known retrieval miss

"quiet version of the popular waterfall hike" ranks Cascade Falls Loop (2.28) above the Extension (−1.39). Judged genuinely ambiguous and left to Phase 3's agent. Note: the gap (~3.7) is larger than the agent's `CLOSE_CALL_MARGIN` (1.0), so the agent's close-call flag does **not** fire on this query. If the agent should ask here, either the margin or the disambiguation rule needs another look in Phase 3.

### 10.2 Open items

- **Run pgvector once** (Python and Java), compare the evaluation with the memory backend, and record the result.
- **Rehearse the Windows guide** on the laptop and correct it from what you see.
- **A Java memory backend**, so the Java service can be demonstrated without Docker.
- **More evaluation queries.** Ten queries plus six pair checks is a small yardstick; rephrasings of every query would guard against over-fitting.
- **Metadata filters** (`dogs_allowed`, `distance_km` as SQL predicates) instead of relying on described facts alone.
- **A larger dataset** to make the HNSW index and `hnsw.ef_search` meaningful.
- **Changing the embedding model's dimensions** requires a reviewed schema change to `vector(N)` plus a full re-ingest; no migration tooling exists yet for that.

### 10.3 Left to the builder

- Exact thresholds in `describe_details` (4 km, 10 km; 50, 200, 600 m).
- `CANDIDATES` (15), batch size (32), `max_chars` (1,500).
- The error body's exact shape in each framework.
