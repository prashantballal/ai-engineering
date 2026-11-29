# Phase 2 retrieval notes: what was tried, what was measured, what was chosen

**Data:** 16 trail files in `data/phase-2/trails/`, 51 chunks.
**Yardstick:** the 10 queries in `data/phase-2/test_queries.md`, scored as hit@1 (the expected trail ranks first) and hit@3, plus **near-duplicate pairs**: 6 queries over the data's two look-alike pairs (Cascade Falls Loop vs Cascade Falls Extension, and Old Mill Loop vs Willow Creek Wander). Each query is written for one twin and must rank it above the other (see `PAIRS` in [evaluate.py](../../trailmate-search/src/trailmate_search/evaluate.py)).

Re-run any time: `uv run trailmate-search-eval --url http://127.0.0.1:8002`.

## Variables tested

| Variable | Options |
|---|---|
| Embedding model (all 384 dimensions) | `all-MiniLM-L6-v2`, `bge-small-en-v1.5`, `e5-small-v2` |
| Chunk text | **as-written**: section text with a "Trail — Section:" label. **described**: the same, plus the Details table rewritten as words (short/medium/long, flat/gentle/moderate/steep, dog-friendly) |
| Trail score from its chunks | **max** (best chunk), **mean-top2**, **rerank** (cross-encoder `ms-marco-MiniLM-L-6-v2` over 15 vector candidates, then best chunk) |

## Results

Single-stage (max), by model:

| Model | Chunks | hit@1 | hit@3 | pairs |
|---|---|---|---|---|
| all-MiniLM-L6-v2 | as-written | 6/10 | 10/10 | 5/6 |
| all-MiniLM-L6-v2 | described | 6/10 | 10/10 | 3/6 |
| bge-small-en-v1.5 | as-written | 8/10 | 10/10 | 4/6 |
| bge-small-en-v1.5 | described | 8/10 | 10/10 | 5/6 |
| e5-small-v2 | as-written | 7/10 | 9/10 | 4/6 |
| e5-small-v2 | described | 7/10 | 9/10 | 4/6 |

Scoring strategy (e5 dropped after it missed a hit@3):

| Model | Chunks | max | mean-top2 | **rerank** |
|---|---|---|---|---|
| MiniLM | as-written | 6/10 · 5/6 | 7/10 · 4/6 | 8/10 · 4/6 |
| MiniLM | described | 6/10 · 3/6 | 4/10 · 4/6 | **10/10 · 5/6** |
| bge-small | as-written | 8/10 · 4/6 | 6/10 · 4/6 | 8/10 · 4/6 |
| bge-small | described | 8/10 · 5/6 | 8/10 · 5/6 | **10/10 · 5/6** |

(hit@1 · pairs; hit@3 was 10/10 everywhere in this table.) These came from the experiment script. The shipped service re-measured on 2026-11-29 gives 10/10 · 5/6 with rerank and 6/10 · 4/6 with `RERANK=false`; the experiment script and the shipped chunker are not byte-identical, which likely explains 3/6 vs 4/6 (not investigated). Quote the shipped numbers.

## What we learned

1. **Bi-encoders blur negation and contrast.** "A waterfall hike but *not too crowded*" and "steep climb… *I don't mind* the effort" were the usual misses. A single vector for the query can't hold "waterfall AND NOT crowded". A **cross-encoder** reads query and passage together, so it can.
2. **Numbers don't embed.** "Something short and dog-friendly" missed because "2.1 km" and "Dogs: Yes" are not close to "short" and "dog-friendly" in vector space. Describing the facts in words helps **only together with rerank**. On its own it even hurt MiniLM's pairs (3/6), because the shared words ("easy, short, dog-friendly") make twins look more alike.
3. **Averaging chunks hurts.** Mean-top2 penalizes a trail whose one great section matches while its other sections don't. Taking the best chunk per trail is the right policy here.
4. **Pick the model last.** With rerank and described chunks, MiniLM and bge tie at 10/10 · 5/6. The second stage matters far more than the first-stage model.

## Chosen design

`all-MiniLM-L6-v2` + described chunks + 15 candidates → cross-encoder rerank → best chunk per trail.

- MiniLM over bge: the quality is the same in this setup, MiniLM is smaller and faster, and it needs no query prefix. Both are 384-d, so switching is `EMBEDDER_MODEL=BAAI/bge-small-en-v1.5` plus a re-ingest, with no schema change.
- Rerank costs about 40 ms for 15 passages on a laptop CPU (measured in the embedder's `rerank` log line).

## The remaining miss, and why it's left to the agent

"I want the quiet version of the popular waterfall hike" should return Cascade Falls **Extension**. The reranker reads "popular waterfall hike" as the Loop, which literally *is* the popular one. Both readings are reasonable: the request is genuinely ambiguous between "the quiet trail" and "the popular trail, but quiet". Rather than over-fit retrieval to one test query, we leave it to the agent. Measured: sent word for word, the reranker is confident and wrong (Loop 2.28 vs Extension −1.39, so no `close_call`). The agent's usual shorter rewrite, "quiet waterfall hike", gives a gap of 0.28, which is under the 1.0 margin and so is flagged `close_call: true`. Either way the agent can ask first (what `qwen3:4b-instruct` usually did live), or, given a close call, lay out both and ask. That's the job split: **retrieval ranks, the agent resolves ambiguity.**

## Postgres / pgvector specifics

- Schema in [infra/postgres/init/001_schema.sql](../../infra/postgres/init/001_schema.sql): `trails` (facts) and `trail_chunks` (`embedding vector(384)`), with an **HNSW** index using `vector_cosine_ops`.
- Query: `ORDER BY embedding <=> %(query)s LIMIT 15`. `<=>` is cosine *distance*, so similarity = `1 - distance`.
- At 51 rows an index is irrelevant (a sequential scan is instant). It's there because the build is practice for real sizes: HNSW gives sub-linear approximate search, with `hnsw.ef_search` trading recall for speed.
- **Not verified live on this machine:** pgvector wasn't installed (no Docker). The same retrieval logic ran over the `memory` backend, which reads identical vectors. The SQL path is unit-tested with fakes; run it with `infra/docker-compose.yml` to close that gap.
