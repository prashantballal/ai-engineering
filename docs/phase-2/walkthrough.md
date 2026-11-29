# Phase 2 live walkthrough: TrailMate vector search (5–7 minutes)

**Goal of the demo** (from the PDF's deliverables): show an embedder returning **real vectors**, a search service returning **similarity-ranked trails**, a chunking approach you can **defend**, retrieval **validated** against the test queries and the near-duplicate pairs, and a **Java service with the same contract**, plus what genuinely differed between the two.

## Before you present (10 minutes earlier)

The commands below are for the Mac (zsh), from the repo root `ai-engineering/`. The PowerShell versions of every command are in [RUN-ON-WINDOWS.md, Step 11](RUN-ON-WINDOWS.md#step-11-the-demo-commands). Installing, starting and stopping everything is in [RUN-ON-MAC.md](RUN-ON-MAC.md) and [RUN-ON-WINDOWS.md](RUN-ON-WINDOWS.md).

```bash
cd trailmate-embedder && uv run trailmate-embedder                       # terminal 1 → Application startup complete
cd trailmate-search && SEARCH_BACKEND=memory uv run trailmate-search      # terminal 2 (or pgvector, if Docker is set up)
curl -s http://127.0.0.1:8002/health                                     # terminal 3 → "chunks":51
curl -s -X POST http://127.0.0.1:8002/search -H 'content-type: application/json' -d '{"query":"warm up"}' > /dev/null
```

- Make the terminal font big. Use a dark theme. Clear the screen between steps.
- **Warm up first.** The first query pays about 400 ms while PyTorch warms up; after that a search takes 30–85 ms (measured on the Mac).
- **Decide beforehand whether you'll show pgvector live.** It has never been run on the build Mac (no Docker) or on Windows. If you haven't rehearsed [Step 9](RUN-ON-MAC.md#step-9-pgvector-with-docker) yourself, demo the memory backend and **say so** (step 7 below has the sentence).
- Have [BUILD-GUIDE.md](BUILD-GUIDE.md), [RETRIEVAL_NOTES.md](RETRIEVAL_NOTES.md) and [PYTHON_VS_JAVA.md](PYTHON_VS_JAVA.md) open for deep questions.

## The script

### 1. The shape: four pieces (≈30 s)

Show the diagram in [BUILD-GUIDE → The big picture](BUILD-GUIDE.md#the-big-picture).

**Say:** "Four pieces. An embedder that owns the models. An ingest job that turns 16 trail write-ups into 51 chunks. A search service, in Python, with two storage backends. And the same search service again in Java. Search is two stages: vectors find 15 candidates fast, a cross-encoder reranks them, and we return the best chunk per trail."

### 2. The embedder: real vectors, no external calls (≈45 s)

```bash
curl -s http://127.0.0.1:8001/health
curl -s -X POST http://127.0.0.1:8001/embed -H 'content-type: application/json' \
  -d '{"texts":["easy lake walk"],"input_type":"query"}' | head -c 300
```

**Point at:** `"dimensions":384`, `all-MiniLM-L6-v2`, and a vector of real numbers (it starts `-0.0525, 0.009, …`).

**Say:** "This is a local sentence-transformers model, with no API key and no network once it's downloaded. Vectors are normalized to length 1, so cosine similarity is a plain dot product, in numpy and in pgvector alike. The route is a plain `def`, not `async def`, because encoding is CPU work and would otherwise block the event loop."

### 3. Chunking: an approach you can defend (≈60 s)

```bash
(cd trailmate-ingest && uv run trailmate-ingest --dry-run | head -8)
grep -m 2 'old-mill-loop' data/index/chunks.jsonl | cut -c 1-400
```

**Point at:** `16 trails -> 51 chunks`, then the embedded text of Old Mill Loop's chunks: `Old Mill Loop — Overview: …` and `Old Mill Loop — Details: Easy difficulty. 2.5 km, a short hike. 20 m of elevation gain, flat. … dog-friendly.`

**Say:** "One chunk per `##` section, because each section already has one topic and none is long enough to need cutting, so no overlap either. Every chunk starts with the trail and section name, so the vector remembers which trail it came from. That's what keeps the near-duplicate trails apart. And the Details table is rewritten in words, because 'Distance 2.1 km' isn't close to 'short' in vector space, but 'a short hike' is. The raw numbers still go into columns, so answers can quote them exactly."

### 4. A search: trails, not chunks (≈45 s)

```bash
curl -s -X POST http://127.0.0.1:8002/search -H 'content-type: application/json' \
  -d '{"query":"easy walk past old ruins","k":3}' | python3 -m json.tool
```

**Point at:**
- Three **different** trails: Old Mill Loop first (`score` 8.2173, `similarity` 0.4792), then Hidden Spring and Willow Creek.
- `matched_section` and `snippet`: *why* each trail came back.
- The facts (`distance_km`, `dogs_allowed`) riding along.
- Willow Creek has the **higher** similarity (0.3703 vs 0.3571) but the **lower** score: the reranker overruled the vectors.

**Say:** "We fetch 15 chunks and keep the best one per trail. Otherwise three sections of the same trail could fill the results. `score` ranks; `similarity` is the cosine, kept because it's interpretable."

### 5. Validation: the test queries and the near-duplicate pairs (≈75 s)

```bash
(cd trailmate-search && uv run trailmate-search-eval --url http://127.0.0.1:8002 | tail -12)
(cd trailmate-search && RERANK=false uv run trailmate-search-eval | tail -1)
```

**Point at:** `hit@1 10/10 · hit@3 10/10 · near-duplicate pairs 5/6`, then without rerank: `hit@1 6/10 · hit@3 10/10 · near-duplicate pairs 4/6`.

**Say:** "This turns `test_queries.md` into numbers. hit@1 asks whether an expected trail is first. The pair checks are stricter: for each near-duplicate pair, the query written for one twin must rank it above the other. Vectors alone got 6 out of 10, because a single vector can't hold 'waterfall but *not* crowded'. A cross-encoder reads the query and the passage together, so it can. It costs about 40 ms for 15 passages. I measured three embedding models, two chunk texts and three scoring strategies before choosing this. The whole log is in RETRIEVAL_NOTES."

### 6. The one honest miss (≈30 s)

Point at the `NO` row: `quiet version of the popular waterfall hike | cascade-falls-extension | cascade-falls-loop | 2 vs 1`.

**Say:** "It should return the Extension, the quiet one. The reranker reads 'the popular waterfall hike' as the Loop, which literally *is* the popular one. The request is genuinely ambiguous, so I didn't tune retrieval to win this one query. Retrieval ranks; asking the user is the agent's job in Phase 3."

### 7. Java: the same contract (≈60 s)

```bash
(cd trailmate-search-java && ./gradlew test -q 2>&1 | tail -3)
```

**Point at:** `Tests: 26 run, 26 passed`. Then open [SearchControllerTest.java](../../trailmate-search-java/src/test/java/com/iterforge/trailmate/search/api/SearchControllerTest.java) at `searchReturnsTheExactContract`: it compares the response **as a string**, so every field name and its order are pinned.

If pgvector is running (rehearsed), also run:
```bash
curl -s http://127.0.0.1:8003/health
(cd trailmate-search && uv run trailmate-search-eval --url http://127.0.0.1:8003 | tail -1)
```

**Say:** "Same contract, same SQL, same policy. What genuinely differed: concurrency, one event loop versus a thread per request; who builds the objects, `create_app` versus the Spring container; and sending the vector, because JDBC has no vector type, so Java passes it as text and casts it in SQL. Validation, configuration and JSON naming were just syntax. The notes are in PYTHON_VS_JAVA.md."

**If you're not showing pgvector, say this plainly:** "The Java service reads only from pgvector, and Docker wasn't available on the build machine, so it hasn't run against a real database yet. Its SQL is covered by mocks, and the run steps are written down. That's the one open item."

### 8. Optional: the database (≈30 s, only if rehearsed)

```bash
docker compose -f infra/docker-compose.yml exec postgres psql -U trailmate -d trailmate \
  -c 'SELECT trail_id, section FROM trail_chunks LIMIT 3;'
```

**Say:** "The schema lives in one SQL file that Postgres runs on first start. No service changes it, not even Hibernate: `ddl-auto` is `none`."

## Likely questions and short answers

| Question | Answer |
|---|---|
| *Why not keyword search?* | Users and write-ups use different words ("quiet" vs "fewer visitors"). Vectors compare meaning. Keyword search could be a third stage later (hybrid search), but it wasn't needed to reach 10/10. |
| *Why `all-MiniLM-L6-v2`?* | 384 dimensions, ~90 MB, fast on a CPU, no query prefix. With rerank it tied with `bge-small-en-v1.5` (both 10/10 · 5/6). Switching is one setting plus a re-ingest. |
| *Why not rerank everything instead of 15 candidates?* | A cross-encoder scores each pair separately: ~40 ms for 15, so it grows linearly. With thousands of chunks only a fast first stage scales. |
| *Why one chunk per section, and no overlap?* | Sections are short and single-topic, and their boundaries never cut a sentence. Overlap would only duplicate text. A sentence split exists above 1,500 characters as a safety net. |
| *What does the label in each chunk do?* | It puts the trail's name inside the vector. Without it, similar sentences from look-alike trails become almost identical vectors. |
| *What's the difference between `score` and `similarity`?* | `score` is what ranks (the rerank logit, unbounded). `similarity` is the cosine of the best chunk (at most 1). |
| *Is 10 queries enough?* | It's a small yardstick, so the pair checks add four extra queries in other words. More queries would be the next step. |
| *Did you test pgvector?* | Not live: no Docker on the build machine. The memory backend reads the same vectors and does the same maths, and the SQL is unit-tested with fakes. The steps to close it are in BUILD-GUIDE → "Closing the pgvector check". |
| *Why does the Java service need a native query?* | JPQL knows neither `<=>` nor the `vector` type. And JDBC can't send a vector, so it goes as text and `CAST(:query AS vector)` converts it. |
| *Why 422 from Spring?* | Spring's default for validation is 400; FastAPI's is 422. A `@RestControllerAdvice` maps it, so clients can't tell the services apart. |
| *Would Java be faster?* | For CPU-heavy work under concurrent load, the JVM uses every core in one process and stays more predictable. Here the heavy work (models, vector search) runs in the embedder and Postgres, so both services mostly wait on I/O. |
| *What happens if you change the embedding model?* | If the size changes, the `vector(384)` column must change (a reviewed schema change) and everything must be re-ingested. Old and new vectors aren't comparable. |
| *Will the agent's close-call flag catch the ambiguous query?* | Not by itself. The measured gap is about 3.7 (Loop 2.28, Extension −1.39) against a margin of 1.0. The agent asks only if the model notices the ambiguity. |
