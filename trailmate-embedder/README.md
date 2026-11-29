# trailmate-embedder (Phase 2)

A small FastAPI service that owns the two ML models in the search path:

| Endpoint | Does | Model |
|---|---|---|
| `POST /embed` `{texts, input_type: query\|document}` | text → 384-number unit vectors | `sentence-transformers/all-MiniLM-L6-v2` |
| `POST /rerank` `{query, documents}` | a relevance score per (query, passage) pair | `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| `GET /health` | model names and dimensions | |

Why a separate service: models load once (about 2 s and 200 MB), and both the ingest job and the search service share the same vectors. Swapping models is one setting.

## Run

```bash
cd trailmate-embedder
uv run trailmate-embedder           # http://127.0.0.1:8001, docs at /docs (first run downloads the models)
curl -s localhost:8001/embed -H 'content-type: application/json' \
     -d '{"texts":["easy lake walk"],"input_type":"query"}' | head -c 200
```

Settings use the `EMBEDDER_` prefix (env or `.env`): `EMBEDDER_MODEL`, `EMBEDDER_RERANKER`, `EMBEDDER_MAX_TEXTS` (64), `EMBEDDER_QUERY_PREFIX` / `EMBEDDER_DOCUMENT_PREFIX` (for models like e5 that need them), `EMBEDDER_LOG_LEVEL`, `EMBEDDER_LOG_JSON`.

## Design notes

- `/embed` and `/rerank` are plain `def` routes: encoding is CPU work, so FastAPI runs it in its thread pool and the event loop stays free.
- Vectors are normalized (`normalize_embeddings=True`), so cosine similarity is a dot product.
- **Phase 4:** JSON logs with the caller's `X-Request-ID`. It logs `embed` (count, input type, ms) and `rerank` (documents, ms), never the text.

## Test

```bash
uv run pytest -q                       # fakes only, no model download
RUN_MODEL_TESTS=1 uv run pytest -q     # also loads the real models
uv run ruff check . && uv run mypy src
```
