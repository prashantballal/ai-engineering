# trailmate-search (Phase 2)

`POST /search {query, k=1..10}` returns the k best-matching trails, each with its score, the matched section, a snippet, and the trail's facts.

```
query ─▶ embedder /embed ─▶ 15 nearest chunks (pgvector <=> cosine, HNSW index)
      ─▶ embedder /rerank (cross-encoder re-scores the 15)
      ─▶ keep the best chunk per trail ─▶ top k
```

Two interchangeable backends behind one `ChunkRepository` protocol:

| `SEARCH_BACKEND` | Storage | Use |
|---|---|---|
| `pgvector` (default) | Postgres + pgvector, `infra/docker-compose.yml` | the real thing |
| `memory` | numpy over `data/index/chunks.jsonl` | machines without Docker/pgvector, and tests |

## Run

```bash
# 1. the embedder on :8001 (see trailmate-embedder), and an index:
cd trailmate-ingest && uv run trailmate-ingest --target jsonl && cd ..
# 2. search
cd trailmate-search
SEARCH_BACKEND=memory uv run trailmate-search        # http://127.0.0.1:8002
curl -s localhost:8002/search -H 'content-type: application/json' -d '{"query":"quiet lake walk with my dog"}'
# pgvector instead:  DATABASE_URL=postgresql://trailmate:${POSTGRES_PASSWORD}@127.0.0.1:5433/trailmate uv run trailmate-search
```

## Validate retrieval

```bash
uv run trailmate-search-eval --url http://127.0.0.1:8002
```

This prints hit@1 and hit@3 for the 10 queries in `data/phase-2/test_queries.md`, plus the near-duplicate pair checks. Measured: **10/10 hit@1** and **5/6 pairs** with rerank, against 6/10 and 4/6 without (`RERANK=false`). [RETRIEVAL_NOTES.md](../docs/phase-2/RETRIEVAL_NOTES.md) has the experiments behind these choices.

## Phase 4

JSON logs. The incoming `X-Request-ID` is forwarded on both embedder calls, so one id joins agent, search and embedder lines. The `search` log line has `query_chars`, `k`, result ids and `took_ms`, never the query text.

## Test

```bash
uv run pytest -q && uv run ruff check . && uv run mypy src
```

The Java port with the same contract is in [trailmate-search-java](../trailmate-search-java/README.md).
