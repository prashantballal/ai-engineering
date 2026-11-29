# Python vs Java: the same search service, twice

`trailmate-search` (Python: FastAPI, psycopg, httpx) and `trailmate-search-java` (Spring Boot,
JPA, OpenFeign) implement the **same HTTP contract and the same algorithm**: embed the query,
take the 15 nearest chunks, rerank them, keep the best chunk per trail, and return the top `k`.
These notes separate the places where the two **genuinely work differently** from the
places where it's **the same idea with different syntax**.

## At a glance

| Topic | Python (`trailmate-search`) | Java (`trailmate-search-java`) | Genuinely different? |
|---|---|---|---|
| Concurrency | `async` handlers on one event loop (uvicorn) | one thread per request (Tomcat); optional virtual threads | **Yes** |
| Dependency injection | `Depends(...)` + objects built by hand in `create_app` | beans created and wired by the Spring container | **Yes**, in who builds the objects |
| Validation | pydantic `Field(...)` | Bean Validation `@Size`, `@Min`, `@Max` + `@Valid` | Mostly syntax; **422 vs 400 default** |
| Data access | psycopg + `register_vector` (sends numpy arrays as vectors) | JPA native query + vector passed as text and `CAST(... AS vector)` | **Yes** |
| HTTP client | httpx, written by hand | Feign interface, implementation generated | **Yes** (imperative vs declarative) |
| Configuration | pydantic-settings `Settings` class | `application.properties` + relaxed binding + `@ConfigurationProperties` | Mostly syntax |
| JSON names | snake_case because the fields are snake_case | camelCase fields + Jackson `SNAKE_CASE` strategy | Syntax, but a real trap |
| Tests | pytest + hand-written fakes | JUnit + Mockito + Spring test slices | Different tools, same ideas |
| Build | uv + `pyproject.toml` + `uv.lock` | Gradle wrapper + `build.gradle` + Spring BOMs | Different tools, same ideas |
| Startup and memory | fast and small | slower and larger; better throughput under sustained CPU load | **Yes** |

---

## 1. Concurrency model: event loop vs thread per request

This is the biggest real difference.

**Python.** The route is `async def search(...)`. Uvicorn runs **one event loop on one thread**.
Each `await` (the embedder call, the database query) hands the loop back, so it can work
on other requests while this one waits. One process can hold thousands of waiting requests.
The catch: anything slow that *doesn't* `await` (CPU work, or a blocking library call) stops
**every** request in that process. That's why the embedder defines its `/embed` route as a
plain `def`: FastAPI runs those in a thread pool. And it's why `PgvectorRepository` uses
psycopg's *async* pool, not the blocking one.

**Java (Spring MVC).** The controller is an ordinary blocking method. Tomcat gives **each
request its own thread** from a pool (200 by default), and that thread simply blocks during
the Feign call and the JDBC query. There is no `async`/`await` to get wrong. Blocking is
normal, and a slow request ties up only its own thread. The cost is that a platform thread
is an OS thread with ~1 MB of stack, so the pool size caps how many requests can wait at once.

**Virtual threads** (`spring.threads.virtual.enabled=true`, Java 21+). Each request then runs
on a *virtual* thread: a cheap JVM-managed thread that, when it blocks on I/O, gets parked
and frees its OS "carrier" thread for others. You keep the simple blocking code and get
event-loop-like scalability for I/O waits. Caveats:
- Other limits stay. The JDBC pool (HikariCP, 10 connections by default) still caps
  concurrent queries.
- On Java 21, a virtual thread that blocks inside a `synchronized` block "pins" its
  carrier thread. JDK 24 removed most of that.

The setting is in `application.properties` and is off by default. It needs no code changes.

| | uvicorn + async | Spring MVC, platform threads | Spring MVC, virtual threads |
|---|---|---|---|
| Code style | `async`/`await` everywhere | plain blocking calls | plain blocking calls |
| Waiting on I/O | `await` frees the loop | the thread blocks | the virtual thread parks; the carrier is freed |
| Effect of a blocking call | stalls the whole process | stalls one request | stalls one request |
| Use of several CPU cores | one core per process, so run more workers | all cores, in one process | all cores, in one process |

## 2. Dependency injection: `Depends` vs Spring beans

**Python.** `create_app` builds the objects by hand: `EmbedderClient(...)`, the repository,
`SearchService(embedder, repository, candidates, rerank)`. It stores them on `app.state`, and
`Depends(get_service)` hands the service to the route. You can see and follow the wiring.

**Java.** Classes are annotated (`@Service`, `@RestController`, `@Component`) or are Spring Data
or Feign interfaces. At startup the container finds them, creates **one instance (a "bean")**
of each, and passes them to constructors by type: `SearchController(SearchService)` and
`SearchService(EmbedderClient, TrailChunkRepository, SearchProperties)`. Nobody calls those
constructors in the app code. The tests call them directly (`new SearchService(mock, mock, props)`),
which is why constructor injection is preferred.

The **idea** is the same: declare what you need, let something else supply it. The
**difference** is that Spring owns the whole object graph and its lifecycle (startup, shutdown,
the connection pool). FastAPI only resolves dependencies per request.

## 3. Validation: pydantic vs Bean Validation (and 422 vs 400)

Mostly syntax:

| Rule | pydantic | Bean Validation |
|---|---|---|
| query is 1..500 chars | `Field(min_length=1, max_length=500)` | `@NotNull @Size(min = 1, max = 500)` |
| k is 1..10 | `Field(ge=1, le=10)` | `@Min(1) @Max(10)` |
| k defaults to 3 | `= 3` | `Integer k` + a compact constructor that sets 3 when it's `null` |
| when the rules run | always, when the model is built | only where `@Valid` is written (the controller parameter) |

The real difference is the **status code**. FastAPI answers a bad body with **422
Unprocessable Content**. Spring answers **400 Bad Request**. The contract says 422, so
`ApiExceptionHandler` (`@RestControllerAdvice`) maps the two relevant exceptions to 422:
- `MethodArgumentNotValidException`: a rule failed;
- `HttpMessageNotReadableException`: the body isn't JSON, or a field has the wrong type.

The error bodies are similar, not identical (`{"detail":[{"loc":[...],"msg":"..."}]}`), because
nothing in the contract depends on the exact error text.

A small detail: pydantic counts `max_length` in Unicode code points, and `@Size` counts
UTF-16 chars. They differ only for characters outside the Basic Multilingual Plane (e.g. emoji).

## 4. Data access: psycopg + pgvector vs JPA native query + a string cast

Genuinely different, because **neither JDBC nor JPA knows the `vector` type**.

| | Python | Java |
|---|---|---|
| Query | `NEAREST_SQL`, plain SQL | the same SQL in `@Query(nativeQuery = true)` |
| Sending the vector | `register_vector_async(conn)` teaches psycopg to send a numpy array as a `vector` | the vector is formatted as text `'[0.1,0.2,...]'` and `CAST(:query AS vector)` converts it in Postgres |
| Reading rows | a tuple, zipped into a `ChunkHit` | an interface projection (`ChunkRow`), whose getters match the column aliases |
| `count()` | hand-written `SELECT count(*)` | inherited from `JpaRepository` via the `TrailChunk` entity |
| Pool | `psycopg_pool.AsyncConnectionPool` | HikariCP, configured by Spring Boot |
| Schema | never touched | `ddl-auto=none`: Hibernate never creates or alters tables |

Why a **native** query: JPQL, JPA's portable query language, only knows standard operators. It
can't express `<=>` (pgvector's cosine distance) or the `vector` type. So the query is
PostgreSQL SQL, sent unchanged.

Two Java-only details, both commented in `TrailChunkRepository`:
- The aliases are **double-quoted** (`AS "trailId"`). Postgres folds unquoted names to lower
  case, and the projection getter `getTrailId()` needs `trailId`.
- The `REAL` columns are cast to `double precision` so they match the `Double` getters.

The `TrailChunk` entity leaves out the `embedding` column on purpose. JPA would need a
custom type for it, and only the native query uses it. With one native query and a
`count()`, JPA adds little over plain JDBC (`JdbcClient`) here. It's used because learning
JPA is part of the exercise.

## 5. HTTP client: httpx vs a declarative Feign client

**Python** (imperative): you write the code that sends the request.
```python
response = await self._client.post("/embed", json={"texts": [text], "input_type": "query"})
response.raise_for_status()
return response.json()["embeddings"][0]
```

**Java** (declarative): you describe the endpoint, and Feign generates the code.
```java
@FeignClient(name = "embedder", url = "${trailmate.embedder-url}")
public interface EmbedderClient {
    @PostMapping("/embed") EmbedResponse embed(@RequestBody EmbedRequest request);
}
```
The request and response bodies are typed records, not dicts. A non-2xx status throws
`FeignException`, much like `raise_for_status()`. Cross-cutting behaviour goes into
**interceptors**, not into every call: `RequestIdForwarder` adds `X-Request-ID` to every
embedder call. With httpx you would pass `headers=` on each call or use an event hook.

Feign is **blocking**. That fits the thread-per-request model (section 1). The Python
client has to be async, or it would block the event loop.

## 6. Configuration: pydantic-settings vs `application.properties`

Mostly syntax. Both read environment variables over defaults.

| | Python | Java |
|---|---|---|
| Where the defaults live | fields of `Settings` in `config.py` | `application.properties` |
| How env vars are matched | the field name, case-insensitive (`EMBEDDER_URL` → `embedder_url`) | **relaxed binding**: `TRAILMATE_SEARCH_RERANK` → `trailmate.search.rerank`, `SERVER_PORT` → `server.port`; or explicit `${EMBEDDER_URL:default}` |
| Typed access | `settings.candidates` | `SearchProperties` record (`@ConfigurationProperties("trailmate.search")`) |
| `.env` file | read automatically | not read. Export the variables first (see the README) |

This project writes every setting as `${ENV_VAR:default}` in `application.properties`, so a
beginner can see where each one comes from, even when relaxed binding would find it anyway.
The database password has **no default** (`${SPRING_DATASOURCE_PASSWORD:${POSTGRES_PASSWORD}}`),
so a secret never ends up in the repo.

## 7. JSON naming: snake_case by default vs a Jackson naming strategy

Syntax, but a classic trap. Python fields are already `trail_id`, so the JSON is too. Java
convention is `trailId`, and Jackson writes field names unchanged by default. The fix is one
line:

```properties
spring.jackson.property-naming-strategy=SNAKE_CASE
```

It applies everywhere Spring's Jackson is used: our responses, and the Feign bodies sent to the
embedder (`inputType` goes over the wire as `input_type`). The full-context test checks the exact
bytes Feign sends. Field **order** comes from the record component order, and
`SearchControllerTest` compares the whole JSON string to pin it down.

Spring Boot 4 uses **Jackson 3** (package `tools.jackson`, not `com.fasterxml.jackson`). Many
online examples still show Jackson 2.

## 8. Tests: pytest + fakes vs JUnit + Mockito + slices

Same strategy: test the policy without infrastructure, and the HTTP contract without a database.

| Python | Java |
|---|---|
| `FakeEmbedder`, a small hand-written class | `@Mock EmbedderClient`, a Mockito mock: `when(...).thenReturn(...)`, `verify(...)` |
| `InMemoryRepository` as the fake database | `@Mock TrailChunkRepository` returning `ChunkRow` objects |
| `httpx.ASGITransport(app)`: calls the app in-process | `@WebMvcTest` + `MockMvc`: starts only the web layer and calls it in-process |
| `@pytest.mark.parametrize` | `@ParameterizedTest @ValueSource` |
| `app.state.service = ...` to swap the service | `@MockitoBean SearchService` replaces the bean in the test context |

A **slice** (`@WebMvcTest`) starts only the controllers, advice, filters and Jackson. No
database, Feign or service beans are created, so it starts in well under a second. The
Spring Initializr project came with a `@SpringBootTest contextLoads()` test that needed a
live Postgres. It was **replaced** by `TrailmateSearchJavaApplicationTests`, which:
- starts the whole application with the database auto-configuration excluded;
- mocks the repository;
- points the real Feign client at a stub HTTP server on 127.0.0.1.

## 9. Build: uv vs Gradle

| | uv | Gradle |
|---|---|---|
| Project file | `pyproject.toml` | `build.gradle` (+ `settings.gradle`) |
| Lock / versions | `uv.lock` | Spring Boot and Spring Cloud **BOMs** pin consistent versions. No lock file by default |
| Getting the tool | install uv once | the **wrapper** (`./gradlew`, `gradlew.bat`) downloads the pinned Gradle version itself |
| Run tests | `uv run pytest` | `./gradlew test` |
| Run the app | `uv run trailmate-search` | `./gradlew bootRun`, or `./gradlew bootJar` then `java -jar build/libs/*.jar` |
| Compile step | none | yes: type errors fail the build before any test runs |

## 10. Startup time, memory, and behaviour under load

Measured here: the whole Spring context (everything except the database) started in about
**2.2 s** inside the test JVM. The web-only slice started in about **0.3 s**. The Python service
wasn't timed side by side, so the rest of this section gives typical figures, not measurements.

| | FastAPI on uvicorn (one worker) | Spring Boot on the JVM |
|---|---|---|
| Startup | typically well under a second (imports) | typically 2–5 s (classpath scan, Hibernate, Feign proxies) |
| Memory at rest | tens of MB | typically 150–300 MB for heap + metaspace + thread stacks |
| First requests | about as fast as later ones | slower until the JIT compiler has optimised the hot code ("warm-up") |
| Sustained CPU-bound work | one core per process, so run several workers (processes) | one process uses every core; the JIT keeps hot code fast |

**Under high concurrent CPU-bound load, the JVM behaves more predictably.** In standard
CPython, only one thread runs Python bytecode at a time (the GIL). On an async event loop,
any CPU-heavy step delays every other request in the process. So latency rises and
spreads as load grows, unless you add worker processes (each with its own memory). The JVM
runs request threads truly in parallel on all cores. After warm-up, JIT-compiled code keeps a
steady per-request cost, so latency degrades more gradually and evenly.

For **this** service the effect is small. Its expensive work (the embedding model, the
cross-encoder, the vector search) runs in *other* processes: the embedder and Postgres. The
search service mostly waits on I/O, and both models handle waiting well. The JVM's advantage
would show if CPU-heavy work moved *into* the service. The JVM's costs show where fast startup
and a small footprint matter (scale-to-zero, many small containers). Spring Boot's
AOT / GraalVM native-image support exists for that case, but isn't used here.

## What stayed exactly the same

- The contract: request and response shapes, field order, the 422 rules, `/health`.
- The SQL: `<=>`, `similarity = 1 - distance`, the join with `trails`, `ORDER BY` distance, `LIMIT max(candidates, k)`.
- The policy: rerank scores become `score`, `similarity` keeps the cosine value, best chunk per
  trail, sort by score, take `k`.
- Rounding: `score` and `similarity` to 4 places, `took_ms` to 1. Java uses `HALF_EVEN`
  rounding, like Python's `round()`.
- The shared schema in `infra/postgres/init/001_schema.sql`, which neither service changes.

Two features are only in one version. Python has an in-memory backend (`SEARCH_BACKEND=memory`)
and an evaluation script. Java has request-id correlation, which Phase 4 needs.
