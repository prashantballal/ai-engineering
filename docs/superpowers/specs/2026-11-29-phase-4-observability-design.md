# Phase 4 design: observability and instrumentation (as built)

- **Date:** 2026-11-29
- **Source brief:** `Phase 4 - Observability and Instrumentation.pdf` (IterForge training program, Phase 4 of 4), in the `Training Module` folder next to this repo
- **Status:** as-built record. Written after the build, describing what exists and why, including what is not yet verified.
- **Companion docs:** [BUILD-GUIDE.md](../../phase-4/BUILD-GUIDE.md) (the learning guide) · [RUN-ON-MAC.md](../../phase-4/RUN-ON-MAC.md) · [RUN-ON-WINDOWS.md](../../phase-4/RUN-ON-WINDOWS.md) · [WALKTHROUGH.md](../../phase-4/WALKTHROUGH.md) · [RETRO.md](../../phase-4/RETRO.md) · [the Phase 1 diff](../../phase-4/changes/phase-1-instrumentation.diff)

## 1. Intent and why

Phases 1–3 built a deterministic workflow (Phase 1), a retrieval service (Phase 2) and an agent that decides its own path (Phase 3). Phase 4 adds **no new behaviour**. It makes the existing system visible, so that for any one request you can answer:

- **What ran?** Every node, model call and tool call, in order, with timings.
- **What was decided, and why?** Which tool the agent chose, with what query, and the reason it gave.
- **What happened in every service?** One request id ties together the log lines of the agent, search and the embedder.

The PDF's argument is that this matters *more* for an agent than for a fixed workflow: there is no fixed path to reason about after the fact, so the record of the path has to be captured as it happens.

The trainee's goals are the same as in Phase 1: meet the Definition of Done, truly understand the tools (Langfuse, OpenTelemetry, structlog, ASGI middleware), and give a live walkthrough.

## 2. Goals

From the PDF's Definition of Done, plus the trainee's learning goals:

1. A local Langfuse instance (docker-compose) traces real requests across the full system: every node of the Phase 1 workflow and the Phase 3 agent as a span, every model call as a generation.
2. The agent's tool-calling decisions are reconstructable **from the trace alone**: which tool, with what arguments, and why.
3. Structured (JSON) logs in every Python service, correlated by one request id across service hops.
4. A live walkthrough of one interesting request (a tool call), showing its trace and its log trail, plus a short retro.
5. Everything above testable without Docker or a running Langfuse server.

## 3. Non-goals

- New features, prompts or routing changes in any service.
- Tracing inside search and the embedder. They log with the request id but send no spans.
- Tracing the Java search service. It gets log correlation only (an MDC filter and a Feign forwarder).
- Metrics and dashboards (Prometheus, Grafana), alerting, log shipping to a central store.
- Production deployment of Langfuse (TLS, backups, scaling, SSO).
- Evaluations, scores or datasets in Langfuse.

## 4. Anti-goals (failures even if everything "works")

- **Personal data or the canary in the trace store.** Langfuse records prompts and node inputs; without a mask it would hold exactly what the Phase 1 guardrails remove.
- **User or model text in logs.** The Phase 1 rule stands: logs carry ids, names, counts and timings only.
- **Instrumentation that changes behaviour.** No buffered streams, no failed requests when Langfuse is down or unconfigured, no different code paths when tracing is off.
- **A trace that shows steps but not decisions.** "The `tools` node ran" is not "the agent chose `search_trails` because …".
- **Four services with four slightly different logging setups.**
- **Secrets in the repo**, including in the compose file.

## 5. Constraints

- Python 3.14, uv, FastAPI, LangGraph, as in earlier phases.
- Langfuse Python SDK **5.2.0** (OpenTelemetry-based), structlog **26.1.0**.
- Langfuse **server v4, at least 4.59.0**: SDK v5 doesn't support older servers, and v3 is unsupported ([source](https://langfuse.com/docs/observability/sdk/upgrade-path/python-v4-to-v5)). The images default to tag `4` (latest v4); an override via `LANGFUSE_IMAGE_TAG` must be 4.59.0 or newer.
- **Docker is not installed on the build machine.** The Langfuse stack could be written and statically tested, but not started.
- Must run on macOS and Windows; services are started by hand, one per terminal.
- Org policy: secrets only as `${VAR}` from generated, git-ignored files; nothing listens beyond `127.0.0.1`.

## 6. Approaches considered

### 6.1 Where the instrumentation code lives

| Option | Verdict |
|---|---|
| Per-service code: each service writes its own logging setup and middleware | ❌ Fastest on day one; four copies drift (field names, id rules, access-log handling) |
| **A small shared package, `trailmate-observability`, used as an editable path dependency** | ✅ One implementation of logging, the request id and tracing. Changes reach every service at once. Each service still decides *what* to log. |
| An OpenTelemetry auto-instrumentation agent | ❌ Little code, but it traces HTTP and frameworks, not LangGraph decisions, and its log integration is a second system to learn |

### 6.2 Ids: how a request is identified

| Option | Verdict |
|---|---|
| Separate request id and trace id, linked by a tag | ❌ Two ids to copy; a search instead of a paste |
| **Trace id = request id** (both 32 lowercase hex). A caller's id is reused if it is 8–64 of `[A-Za-z0-9_-]`; a non-hex caller id is hashed into a stable trace id with `create_trace_id(seed=…)` | ✅ One string finds the logs and the trace. Callers (tests, the walkthrough) can choose the id. |
| W3C `traceparent` propagation between all services | ❌ for now. The right long-term answer, and it would let search and the embedder join the trace, but more moving parts than one header. Left as an open item. |

Propagation between services is a single `X-Request-ID` header, added per call with `outgoing_headers()` (agent → search → embedder; Java: Feign interceptor).

### 6.3 What to log

| Option | Verdict |
|---|---|
| Log messages and replies "for debugging" | ❌ A privacy leak into the most widely read, longest-kept data |
| **Event name + metadata fields** (decision, tool, counts, trail ids, `query_chars`, timings); text goes only to the masked trace | ✅ Queryable and safe; the trace holds the text behind a login |
| Log nothing per step, rely on traces | ❌ Search and the embedder have no traces; logs are what work without Docker |

### 6.4 Masking

| Option | Verdict |
|---|---|
| Rely on the input guardrail | ❌ Tracing records node inputs *before* the guardrail runs; the `receive` span held the raw email in the first test |
| A separate trace-only list of patterns | ❌ Two definitions of personal data that drift |
| **Langfuse's `mask=` hook, given at client construction, reusing Phase 1's `redact_pii` plus canary replacement, applied recursively** | ✅ One owner (Phase 1's guardrails) for what counts as personal data; every exported value is covered. Langfuse documents `mask=` as the legacy hook (`mask_otel_spans=` is recommended for new setups); it's kept because the tests show it covers every span the LangChain handler creates. |

### 6.5 How nodes become spans

| Option | Verdict |
|---|---|
| Decorate each node | ❌ More code, and model calls still need a handler for generations |
| **Langfuse's LangChain `CallbackHandler` in the graph run's `config`** | ✅ Every node, model call and tool node, with no code in the nodes |

### 6.6 Logging library

| Option | Verdict |
|---|---|
| stdlib `logging` with a JSON formatter | ❌ Works, but binding context per request is manual |
| structlog alone | ❌ Library lines (uvicorn, httpx) would stay plain text without the request id |
| **structlog + `ProcessorFormatter`, one root handler for both** | ✅ Every line, ours or a library's, is JSON with the same fields |

## 7. Design

### 7.1 Repo layout (Phase 4 parts)

```text
trailmate-observability/                 shared package (new)
  src/trailmate_observability/
    logs.py            configure_logging(service, level, json=True, stream=None), get_logger(name)
    request_id.py      RequestIdMiddleware (pure ASGI), current_request_id(), outgoing_headers()
    tracing.py         Tracing (from_env, request, flush, shutdown), RequestTrace
  scripts/log_trail.py one request's lines from several log files, in time order
  tests/               middleware + logs + in-memory spans, log_trail, make_env (9 tests)
infra/langfuse/
  docker-compose.yml   Langfuse v4 web and worker, Postgres 17, ClickHouse, Redis 7.4, MinIO
  make_env.py          generates .env (compose) and app.env (services); never overwrites
trailmate-workflow/    Phase 1: logging, middleware, tracing; guardrails/trace_mask.py; tests/test_tracing.py
trailmate-agent/       api.py, tracing.py (decision_record), tests/test_observability.py
trailmate-search/      logging, middleware, embedder_client forwards X-Request-ID
trailmate-embedder/    logging, middleware
```

### 7.2 Logging

- `configure_logging` installs one `StreamHandler` (stdout) on the root logger with a `ProcessorFormatter`. Shared processors: `merge_contextvars`, `service`, level, logger name, ISO UTC timestamp. stdlib records get them through `foreign_pre_chain`.
- uvicorn's handlers are cleared and propagate to the root; its access log is disabled in favour of the middleware's `http_request` line. `httpx`, `httpcore`, `opentelemetry` and `langfuse` log at WARNING.
- `json=False` (`LOG_JSON=false`; embedder `EMBEDDER_LOG_JSON=false`) switches to the console renderer.
- Events per service: `http_request` (all), `startup` with `tracing` (agent, workflow), `agent_step`, `tool_call`, `chat` (agent), `search` (search), `embed` and `rerank` (embedder). The Phase 1 workflow keeps its existing `log_request` line, now rendered as JSON with the request id.

### 7.3 Request id

- `RequestIdMiddleware` is pure ASGI. It reuses a safe incoming `X-Request-ID` (`[A-Za-z0-9_-]{8,64}`) or generates `uuid4().hex`, sets a `ContextVar`, binds structlog contextvars, echoes the header on `http.response.start`, logs `http_request` (method, path, status, duration_ms; `/health` at DEBUG) in `finally`, then clears the context and resets the `ContextVar` with its token.
- Pure ASGI rather than `BaseHTTPMiddleware`, so SSE responses are never buffered and the context set here is visible inside the endpoint and the graph.
- Routes use `current_request_id() or uuid.uuid4().hex` as the chat's id, so the response body, the SSE `start` event, the logs and the trace agree.

### 7.4 Tracing

- `Tracing.from_env(mask=…)` returns `Tracing(None)` unless `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are in the process environment; then it builds `Langfuse(public_key=…, mask=…)`. The SDK is imported only in that case.
- `request(request_id, session_id, name, tags)` opens `start_as_current_observation(name=name, as_type="agent", trace_context={"trace_id": …}, metadata={"request_id": …})` and `propagate_attributes(session_id, trace_name, tags, metadata)`, and yields a `RequestTrace` with:
  - `config = {"callbacks": [CallbackHandler(public_key=…)], "run_name": "graph", "metadata": {...}}`
  - `finish(output)`, which sets the root span's output.
- Session id: the conversation `thread_id` (agent); the request id (workflow, which has no threads).
- Both apps take `tracing=` in `create_app` for tests, and call `tracer.shutdown()` after the lifespan's `yield`. Streaming endpoints open the trace inside the SSE generator, so it stays open until `done`.
- Resulting tree: `chat` (root) → `graph` → one span per node; generations under the model-calling nodes.

### 7.5 Decisions in the trace

- Tool schemas (Phase 3) require a `reason` argument on both `search_trails` and `ask_clarifying_question`.
- `decision_record(final)` builds the agent's root output: `route`, `decisions` (computed by code from each model message), `tool_calls` (each call's name and arguments, including `reason`), `searches`, `blocked`, `fallback_used`, `response`.
- The workflow's root output is `ChatResponse.model_dump()`: route, the step trace with matched rule ids and guardrail verdicts.
- The `reason` and `query` go to the trace, not the logs, because they are model text.

### 7.6 Masking

`trace_mask(*, data, **_)` in `trailmate_workflow/guardrails/trace_mask.py` walks dicts, lists and tuples; replaces the canary with `[CANARY]` and runs `redact_pii` on every string; passes other types through. The agent re-exports it. It is passed at client construction.

### 7.7 Local Langfuse stack

- Six services; every secret `${VAR:?run make_env.py}`; all ports bound to `127.0.0.1` (3000 web, 3030 worker, 9090 MinIO); `TELEMETRY_ENABLED=false`; sign-up disabled.
- Headless initialization (`LANGFUSE_INIT_*`): organization `trailmate-org`, project `trailmate` with the generated API key pair, one login user with an `example.com` email.
- `make_env.py` writes `.env` (all compose secrets) and `app.env` (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`), mode 600, refuses to overwrite, prints no secret. Both files are git-ignored.

### 7.8 Testing

- Traces: the Langfuse client is built with OpenTelemetry's `InMemorySpanExporter` via a `TracerProvider` with `SimpleSpanProcessor`, a fresh public key per test, and a discard-port base URL. Tests drive the real apps through `httpx.ASGITransport` with scripted models and assert span names, trace id = request id, decisions and reasons on the root, session id, and no PII or canary in any span, on both `/chat` and `/chat/stream`.
- Logs: `configure_logging(stream=StringIO)` or `capsys`; assert every line is JSON with one request id and no message text.
- Middleware: valid id reused and echoed, missing or unsafe id replaced, no id leaks after a request.
- `make_env.py`: run on a copy in a temp folder; every compose variable present, app keys match, no overwrite.
- Counts on 2026-11-29: observability 9, agent 20, Phase 1 workflow 223 (+4 skipped live), search 14, embedder 12.

### 7.9 Documentation

The build guide, Mac and Windows run guides, walkthrough, retro, the Phase 1 diff, a Phase 4 section in the cheat sheet, and a Phase 4 section in [RUN-PHASES-2-4.md](../../RUN-PHASES-2-4.md).

## 8. Day-by-day acceptance

| Day (PDF) | Acceptance | Status |
|---|---|---|
| 1. Local observability stack | Compose stack and secret generator exist and are tested; nodes of the workflow and agent are spans in one trace keyed by the request id | ✅ in tests · ⏳ stack never started (no Docker) |
| 2. Tracing decisions, not just steps | Root span shows decisions and each tool call with query and reason; no PII or canary in any span | ✅ in tests · ⏳ in the UI |
| 3. Structured logging and correlation | JSON logs in four services; one id across agent → search → embedder | ✅ live (13-line trail, three services) |
| 4. Wrap-up | Walkthrough script and retro | ✅ written · logs part rehearsed · ⏳ trace part |

## 9. Bugs found during the build (and the design rule each produced)

1. **Raw email in the `receive` span** → mask at export, not only at the guardrail (7.6).
2. **Mask set after construction didn't reach handler spans** → pass `mask=` to `Langfuse(...)` (7.4).
3. **`CallbackHandler()` without `public_key` used a different or absent client**, visible only when two tests ran together → always pass the key (7.4).
4. **Two `chat` spans in one trace** → `run_name="graph"` (7.4).
5. **Stale search and embedder processes kept their ports after a restart**, so the trail stopped at the agent → run guides check port owners before trusting a restart.

## 10. Open items

- **Run the Langfuse stack for real.** Install Docker, `make_env.py`, `docker compose up`, send a request, and confirm the trace tree, the root output and masking in the UI. Nothing in the stack has been started on any machine.
- **SDK/server version.** SDK 5.2.0 needs a v4 server ≥ 4.59.0; the compose default tag `4` should satisfy that, but no server has been run yet to confirm it.
- **Windows.** The run guide is untested on real Windows (Docker Desktop on WSL 2, `Tee-Object` encoding, `make_env.py` line endings).
- **Non-hex request ids** get a derived trace id, so "paste the request id into Langfuse" only works for 32-hex ids. [WALKTHROUGH.md](../../phase-4/WALKTHROUGH.md) uses a non-hex example id and calls it the trace id; it should use a 32-hex id.
- **The model client's HTTP lines** (`HTTP Request: POST …`) appear at INFO in the agent's logs under a logger that `configure_logging`'s quiet list doesn't cover. Harmless (no user text), but noisy.
- **Search and the embedder are not traced.** W3C `traceparent` propagation would let their spans join the agent's trace under `tools`.
- **No log shipping or alerting.** The retro's "answered without searching" pattern (`decisions=['answer'] searches=0` on a trail request) is a natural first alert.
