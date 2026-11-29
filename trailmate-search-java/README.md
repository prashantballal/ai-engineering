# trailmate-search-java

The TrailMate search service again, in Java: Spring Boot + Gradle + Spring Data JPA + OpenFeign.
It has the **same HTTP contract** as the Python service in [`../trailmate-search`](../trailmate-search),
so a client can't tell which one it is talking to. It just listens on a different port (8003).

What it does on `POST /search`:

1. Asks **trailmate-embedder** for the query's vector (`POST /embed`).
2. Fetches the 15 nearest chunks from **Postgres + pgvector** (cosine distance, `<=>`).
3. Asks the embedder's cross-encoder to re-score those chunks (`POST /rerank`).
4. Keeps the best chunk of each trail and returns the top `k` trails.

For how this differs from the Python version, and where it's only syntax, see
[`docs/phase-2/PYTHON_VS_JAVA.md`](../docs/phase-2/PYTHON_VS_JAVA.md).

## Prerequisites

- **Java 21** (a JDK, not just a JRE). Check with `java -version`.
- **Nothing else for the tests.** Gradle isn't installed separately: `./gradlew` (the
  "Gradle wrapper") downloads the right Gradle version, then the libraries, into `~/.gradle`
  the first time it runs. That needs internet access once and takes a minute or two.
- **To run the service for real** you also need what the Python service needs:
  - Docker, for the Postgres + pgvector container in [`../infra`](../infra);
  - the trails loaded into it (`uv run trailmate-ingest --target postgres`);
  - trailmate-embedder running on port 8001 (`uv run trailmate-embedder`).

## Run the tests

The tests need no database, no Docker and no embedder. They use mocks and test "slices".

```bash
cd trailmate-search-java
./gradlew test            # macOS / Linux
.\gradlew.bat test        # Windows PowerShell (in cmd: gradlew.bat test)
```

Each test is printed as it passes, and the run ends with a total:

```
Tests: 26 run, 26 passed, 0 failed, 0 skipped
BUILD SUCCESSFUL
```

The HTML report is at `build/reports/tests/test/index.html`.

## Run it against the docker-compose Postgres

1. **Start Postgres + pgvector** (once; from the repo root). It listens on `127.0.0.1:5433`.
   On its first start it creates the tables from `infra/postgres/init/001_schema.sql`.

   ```bash
   cp infra/.env.example infra/.env        # then set your own POSTGRES_PASSWORD in it
   docker compose -f infra/docker-compose.yml --env-file infra/.env up -d
   ```

2. **Load the trails and start the embedder**, the same as for the Python service
   (`trailmate-ingest --target postgres`, then `trailmate-embedder` on port 8001).

3. **Start this service.** The password comes from the environment, never from a file in
   the repo. These commands read it from `infra/.env` without printing it:

   macOS / Linux:
   ```bash
   cd trailmate-search-java
   set -a; source ../infra/.env; set +a      # exports POSTGRES_PASSWORD
   ./gradlew bootRun
   ```

   Windows PowerShell:
   ```powershell
   cd trailmate-search-java
   Get-Content ..\infra\.env | Where-Object { $_ -match '^POSTGRES_PASSWORD=' } |
     ForEach-Object { $env:POSTGRES_PASSWORD = $_.Split('=', 2)[1] }
   .\gradlew.bat bootRun
   ```

   It's ready when the log shows `Tomcat started on port 8003`. Stop it with Ctrl+C.

### Environment variables

| Variable | Default | What it is |
|---|---|---|
| `SERVER_PORT` | `8003` | HTTP port (the Python service uses 8002) |
| `EMBEDDER_URL` | `http://127.0.0.1:8001` | trailmate-embedder |
| `SPRING_DATASOURCE_URL` | `jdbc:postgresql://127.0.0.1:5433/trailmate` | the database, as a JDBC URL |
| `SPRING_DATASOURCE_USERNAME` | `trailmate` | database user |
| `SPRING_DATASOURCE_PASSWORD` | the value of `POSTGRES_PASSWORD` | database password. There is no default: one of the two must be set |
| `TRAILMATE_SEARCH_RERANK` | `true` | `false` ranks by vector similarity only |
| `TRAILMATE_SEARCH_CANDIDATES` | `15` | chunks fetched before keeping the best one per trail |

All of them are read in [`src/main/resources/application.properties`](src/main/resources/application.properties).

## Try it

> The responses below show the **shape** of the contract. The numbers come from the Python service and the controller tests; this Java service has not yet been run against a real pgvector database.

```bash
curl -s http://127.0.0.1:8003/health
# {"status":"ok","backend":"pgvector","chunks":<number of chunks>}

curl -s -X POST http://127.0.0.1:8003/search \
  -H 'Content-Type: application/json' \
  -H 'X-Request-ID: demo-1' \
  -d '{"query": "easy walk past old ruins", "k": 3}'
```

The answer has the same shape as the Python service's:

```json
{"query": "easy walk past old ruins",
 "results": [{"trail_id": "old-mill-loop", "name": "Old Mill Loop", "tagline": "...",
              "score": 8.2173, "similarity": 0.4792, "matched_section": "Overview",
              "snippet": "...", "difficulty": "Easy", "distance_km": 2.5,
              "elevation_gain_m": 20.0, "best_for": "...", "dogs_allowed": "Yes, on leash"}],
 "took_ms": 131.2}
```

An invalid body (empty `query`, `k` outside 1..10, not JSON) gets **HTTP 422**, like FastAPI.

Each request gets an id: the `X-Request-ID` you send, or a new one. It comes back in the
response header, is passed on to the embedder, and appears as `request_id` in every log line
of that request. The service logs one line per search, with metadata only (never the query text):

```
{"ts":"...","level":"INFO","request_id":"demo-1","logger":"SearchService","msg":"search k=3 candidates=15 results=3 took_ms=131.2 top_trail=old-mill-loop"}
```

## Project layout

All the Java code is under `src/main/java/com/iterforge/trailmate/search/`. Python paths are
relative to `trailmate-search/src/trailmate_search/`.

| Java class | What it does | Python file |
|---|---|---|
| `TrailmateSearchJavaApplication` | `main()`: starts Spring | `__init__.py` (`main`) |
| `api/SearchRequest` | request body + validation rules (records + Bean Validation) | `models.py` (`SearchRequest`) |
| `api/SearchResponse`, `api/TrailResult` | response body | `models.py` (`SearchResponse`, `TrailResult`) |
| `api/SearchController` | `POST /search`, `GET /health` | `api.py` |
| `api/ApiExceptionHandler` | invalid body → 422 instead of Spring's 400 | built into FastAPI |
| `service/SearchService` | embed → nearest → rerank → best per trail | `service.py` |
| `service/Retrieval`, `service/ChunkHit` | `bestChunkPerTrail`, `rescored`, the hit record | `retrieval.py` |
| `service/SearchProperties` | `trailmate.search.rerank` / `.candidates` | `config.py` |
| `data/TrailChunkRepository` | the native pgvector query + `count()` | `repository.py` (`PgvectorRepository`, `NEAREST_SQL`) |
| `data/ChunkRow` | one row of that query (interface projection) | the row tuple in `repository.py` |
| `data/TrailChunk` | JPA entity for `trail_chunks` (no `embedding` field) | — (psycopg has no entities) |
| `embedder/EmbedderClient` | declarative Feign client: `/embed`, `/rerank` | `embedder_client.py` |
| `embedder/FeignConfig` | switches Feign on | — (httpx needs no setup) |
| `requestid/RequestIdFilter` | `X-Request-ID` in, MDC, echo out | — (new; Phase 4 needs it) |
| `requestid/RequestIdForwarder` | sends `X-Request-ID` on to the embedder | — (new) |
| `src/main/resources/application.properties` | every setting, from env vars | `config.py` (`Settings`) |

Tests, under `src/test/java/com/iterforge/trailmate/search/` (Python: `tests/test_search.py`):

| Test | Kind | What it checks |
|---|---|---|
| `service/RetrievalTest` | plain JUnit | best chunk per trail, top `k` in score order, rescoring |
| `service/SearchServiceTest` | JUnit + Mockito | rerank on and off, the reranker changes the order, 15 candidates, vector text format |
| `api/SearchControllerTest` | `@WebMvcTest` slice + MockMvc | exact JSON names and order, 422s, default `k`, `/health` |
| `requestid/RequestIdFilterTest` | plain JUnit + Spring's servlet mocks | header echoed or generated, MDC cleared, Feign forwarding |
| `TrailmateSearchJavaApplicationTests` | `@SpringBootTest` without the database | the whole app wired up; real Feign HTTP to a stub embedder on 127.0.0.1 |

The Python service also has an in-memory backend (`SEARCH_BACKEND=memory`). This one doesn't:
it reads from pgvector only, so `/health` always reports `"backend":"pgvector"`.
