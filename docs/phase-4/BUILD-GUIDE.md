# Phase 4 build guide: observability and instrumentation, step by step

This guide explains **everything that was built for Phase 4, in the order the PDF lays it out**, and why each decision was made. Phase 4 adds no new features. It makes the system you built in Phases 1–3 *visible*: every node, model call and tool call becomes part of a trace, and every log line carries the id of the request it belongs to.

Read it so you can rebuild the instrumentation yourself, explain every line in the walkthrough, and answer hard questions about it.

## How to use this guide

1. **Read a day's section here** with the code open next to it.
   - Each day has the same parts: goal → what was built, step by step (real code) → decisions and why → how to verify (real commands, real output) → pitfalls → try it yourself → check your understanding.
2. **See exactly what changed in the Phase 1 service:** [changes/phase-1-instrumentation.diff](changes/phase-1-instrumentation.diff). The shared package, the agent, search and the embedder were written with Phase 4 already in mind, so they have no separate diff. Their code is quoted here.
3. **Do the "Try it yourself" exercises** on a copy of the project. Most of them need no Docker: tests and log files are enough.
4. **Answer "Check your understanding" out loud** before opening the answers. Those are the questions you'll be asked in the walkthrough.
5. **To run it all**, use [RUN-ON-MAC.md](RUN-ON-MAC.md) or [RUN-ON-WINDOWS.md](RUN-ON-WINDOWS.md). To present it, use [WALKTHROUGH.md](WALKTHROUGH.md). The retro is [RETRO.md](RETRO.md).

**Phase 4 thesis:** *for any one request, you can answer "what ran, what was decided, and why" from the trace alone, and "what happened in every service" from one grep of the logs, without reading code and without storing anyone's personal data.*

> **Be clear about what was verified.** The log correlation was run live across three services. The traces were verified only with an in-memory OpenTelemetry exporter in tests. The Langfuse UI and Docker were **never run** on the build machine (neither is installed there). The [Definition of Done table](#definition-of-done-evidence) says exactly which claim rests on which evidence.

## Contents

- [The big picture](#the-big-picture): what's new, the life of one request, glossary
- [Day 1: local observability stack](#day-1-local-observability-stack)
- [Day 2: tracing decisions, not just steps](#day-2-tracing-decisions-not-just-steps)
- [Day 3: structured logging and correlation](#day-3-structured-logging-and-correlation)
- [Day 4: wrap-up](#day-4-wrap-up): the walkthrough request, the retro, the bugs found while building
- [Definition of Done: evidence](#definition-of-done-evidence)
- [Appendix: cheat sheet, the diff, mastery drill](#appendix)

---

## The big picture

```mermaid
graph LR;
    client[Client: chat UI / curl] -- "POST /chat (X-Request-ID optional)" --> agent[trailmate-agent :8010];
    agent -- "X-Request-ID" --> search[trailmate-search :8002];
    search -- "X-Request-ID" --> embedder[trailmate-embedder :8001];
    agent -- model calls --> llm[Ollama or LiteLLM];
    agent -. "spans (OTLP over HTTP)" .-> langfuse[Langfuse :3000];
    workflow[trailmate-workflow :8000, Phase 1] -. spans .-> langfuse;
    agent -- JSON lines --> logs[(logs/*.log)];
    search -- JSON lines --> logs;
    embedder -- JSON lines --> logs;
```

Two kinds of visibility, with different jobs:

| | Traces (Langfuse) | Logs (structlog JSON) |
|---|---|---|
| **Answers** | What ran, in what order, what the model was given and said, what was decided and why | What happened in each service, when, how long it took |
| **Holds text?** | Yes, masked: prompts, replies, tool arguments | Never. Metadata only: ids, counts, names, timings |
| **Who can see it** | People with a Langfuse login | Anyone with access to log files or a log store |
| **Which services** | The agent and the Phase 1 workflow | The agent, workflow, search and embedder |
| **The join key** | Trace id = request id | `request_id` field on every line |

**The life of one request** ("an easy waterfall walk where my dog is welcome", sent to the agent):

1. `RequestIdMiddleware` reads `X-Request-ID`. If it is 8–64 safe characters, it is reused; otherwise a new 32-hex id is made. The id is stored in a `ContextVar` and bound to structlog's context.
2. The `/chat` route builds the state with that id and opens `tracer.request(...)`. That starts a root span named `chat`, in a trace whose id is the request id.
3. `graph.ainvoke(state, config=trace.config)` runs. The config carries Langfuse's LangChain `CallbackHandler`, so the graph run becomes a span named `graph`, and each node becomes a span under it. Each model call becomes a *generation*.
4. The `agent` node decides to search. It logs `agent_step decision=search tool=search_trails`. The tool call's arguments (including its `reason`) go to the trace, not the log.
5. The `tools` node calls search with `outgoing_headers()`, which adds `X-Request-ID`. Search's middleware reuses the id, and search forwards it to the embedder the same way. Each service logs its own metadata lines with the same id.
6. The agent answers. The route logs one `chat` line (decisions, searches, nodes, total_ms) and calls `trace.finish(decision_record(final))`, which puts the decisions and tool calls on the root span.
7. The middleware echoes the id in the response header and logs `http_request` with status and duration.
8. Spans are sent in batches in the background. Every value passes through `trace_mask` first, so no email, card, phone number or canary leaves the process.

**Glossary**

| Term | Meaning here |
|---|---|
| Trace | Everything recorded for one request. Its id is the request id. |
| Observation | One entry in a trace. Langfuse has several types: span, generation, agent, tool, and more. |
| Span | A unit of work with a start, an end, an input and an output: a node, the graph run, the root. |
| Generation | An observation for one model call: model name, prompt, completion, token usage, latency. |
| Session | A group of traces. Here, one conversation thread (agent) or one request (workflow). |
| OpenTelemetry (OTel) | The open standard for traces. Langfuse's Python SDK is built on it (v3 and later; this repo uses v5). |
| Exporter | The part of OTel that sends finished spans somewhere: Langfuse's server, or memory in tests. |
| Mask | A function Langfuse runs on every input, output and metadata value before export. |
| structlog | A Python logging library that builds each line as a dict of fields, then renders it (JSON here). |
| Context variable | A `contextvars.ContextVar`: a value that follows the current async task, not the thread. |
| Request id | One id per incoming request, shared by every log line, every service hop, and the trace. |
| Log trail | All log lines for one request id, from every service, in time order. |

---

## Day 1: local observability stack

| | |
|---|---|
| **PDF task** | Get a local Langfuse instance running. Instrument the graph from Phases 1 and 3 so each node's work is traced as a span. |
| **Deliverable** | A real request, visibly traced node by node in the Langfuse UI. ⏳ The instrumentation is built and tested with an in-memory exporter; the UI has not been seen yet (no Docker on the build machine). |
| **Read first** | [Langfuse: tracing data model](https://langfuse.com/docs/observability/data-model) · [Langfuse Python SDK](https://langfuse.com/docs/observability/sdk/python/overview) · [Langfuse + LangChain](https://langfuse.com/integrations/frameworks/langchain) · [Self-host with Docker Compose](https://langfuse.com/self-hosting/deployment/docker-compose) · [OpenTelemetry concepts: traces](https://opentelemetry.io/docs/concepts/signals/traces/) |

### 1.1 One shared package, not code in each service

Four services needed the same three things: JSON logging, a request id, and (for two of them) tracing. They all got it from one small library, [trailmate-observability](../../trailmate-observability/):

| Module | What it gives every service |
|---|---|
| [logs.py](../../trailmate-observability/src/trailmate_observability/logs.py) | `configure_logging(service, level, json=True)`, `get_logger(name)` |
| [request_id.py](../../trailmate-observability/src/trailmate_observability/request_id.py) | `RequestIdMiddleware`, `current_request_id()`, `outgoing_headers()` |
| [tracing.py](../../trailmate-observability/src/trailmate_observability/tracing.py) | `Tracing`, `RequestTrace`: one Langfuse trace per request |
| [scripts/log_trail.py](../../trailmate-observability/scripts/log_trail.py) | Prints one request's log lines from several files, in time order |

Each service depends on it as a **workspace** dependency. The repo root's `pyproject.toml` lists all six Python services as members of one uv workspace (one `.venv`, one `uv.lock`), and the agent's `pyproject.toml` says:

```toml
dependencies = [ ..., "trailmate-observability", ... ]

[tool.uv.sources]
trailmate-observability = { workspace = true }
```

Workspace members are installed editable: a change in the shared package is picked up by every service at once, with no reinstall. The versions measured on the build machine: Langfuse Python SDK **5.2.0**, structlog **26.1.0**.

### 1.2 Langfuse in five minutes

Langfuse stores **traces**. A trace is a tree of **observations**. The two types you'll see most:

- A **span** is a unit of work: it has a name, a start and end time, an input and an output. Every graph node is a span.
- A **generation** is a span for one model call. On top of a span's fields it records the model name, the prompt (input), the completion (output) and token usage. That is what lets you read *what the model was given and what it said*.

There are more types (`agent`, `tool`, `chain`, `retriever`, …). They change how the UI shows an observation, not what it can hold. The root of each TrailMate trace is created with `as_type="agent"`.

**The SDK is OpenTelemetry underneath.** From v3 on (this repo runs v5.2.0), the Langfuse Python SDK creates real OTel spans and exports them over OTLP/HTTP to the Langfuse server. Two things follow from that, and both matter in this phase:

1. **Context propagation is OTel's.** "The current span" is tracked in context variables, so a span started in one function becomes the parent of spans started further down the same async call chain.
2. **You can swap the exporter.** The `Langfuse(...)` client accepts `tracer_provider=` and `span_exporter=`. In tests you hand it OTel's `InMemorySpanExporter`, and the spans land in a Python list instead of going over the network ([1.8](#18-testing-traces-without-a-server)).

### 1.3 The local Langfuse stack

[infra/langfuse/docker-compose.yml](../../infra/langfuse/docker-compose.yml) runs six containers:

| Container | Role |
|---|---|
| `langfuse-web` | The UI and the API your SDK sends to, on `127.0.0.1:3000` |
| `langfuse-worker` | Processes incoming events in the background |
| `postgres` | Users, projects, API keys, settings |
| `clickhouse` | The traces and observations themselves (a column store built for this volume) |
| `redis` | The queue between web and worker |
| `minio` | S3-compatible storage for raw event batches and media |

Three choices in that file are worth knowing:

```yaml
x-langfuse-env: &langfuse-env
  DATABASE_URL: postgresql://langfuse:${POSTGRES_PASSWORD:?run make_env.py}@postgres:5432/langfuse
  SALT: ${SALT:?run make_env.py}
  ...
  langfuse-web:
    image: docker.langfuse.com/langfuse/langfuse:${LANGFUSE_IMAGE_TAG:-4}
    ports: ["127.0.0.1:3000:3000"]
    environment:
      LANGFUSE_INIT_PROJECT_PUBLIC_KEY: ${LANGFUSE_PUBLIC_KEY:?run make_env.py}
      ...
```

- **Every secret is `${VAR:?message}`.** The `:?` makes compose refuse to start if the variable is missing, instead of quietly using an empty password. No secret is written in the file.
- **Every port binds to `127.0.0.1`.** Nothing is reachable from the network.
- **`LANGFUSE_INIT_*` does a headless first start.** On its first boot, Langfuse creates an organization, a `trailmate` project with your API key pair, and one login user. You never click through a setup screen, and the keys your services use are the ones you generated.
- **The server must be v4, at least 4.59.0.** The Python SDK v5 used here doesn't support older servers, and a v3 server is unsupported ([Langfuse's SDK upgrade notes](https://langfuse.com/docs/observability/sdk/upgrade-path/python-v4-to-v5)). The image tag defaults to `4`, which tracks the latest v4 release. If you pin `LANGFUSE_IMAGE_TAG`, pin 4.59.0 or newer.

The secrets come from [infra/langfuse/make_env.py](../../infra/langfuse/make_env.py), which you run once on your own machine:

```python
def main() -> None:
    env_file, app_file = HERE / ".env", HERE / "app.env"
    existing = [p.name for p in (env_file, app_file) if p.exists()]
    if existing:
        sys.exit(f"{', '.join(existing)} already exist in {HERE}; not overwriting.")
    public_key = "pk-lf-" + secrets.token_hex(16)
    ...
    compose = {
        "POSTGRES_PASSWORD": secrets.token_hex(16),
        ...
        "ENCRYPTION_KEY": secrets.token_hex(32),  # Langfuse requires exactly 64 hex characters
        ...
    }
    ...
    for path, values in ((env_file, compose), (app_file, app)):
        path.write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")
        path.chmod(0o600)  # readable by you only (ignored on Windows)
    print(f"Wrote {env_file} and {app_file} (secrets not shown).")
```

- **Two files.** `.env` holds everything compose needs. `app.env` holds only the three variables a TrailMate service needs: `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL`. A service never sees the database passwords.
- **It refuses to overwrite.** Postgres and ClickHouse store their passwords in their data volumes on first start. New passwords in `.env` would no longer match, and the stack would fail to log in to its own databases. To start over you must delete the volumes too (`down -v`).
- **Both files are git-ignored** (`.env` and `infra/langfuse/app.env` in the root `.gitignore`).
- **It never prints a secret.** It tells you where the login password is, not what it is.
- It's tested on a copy of itself in a temp folder ([test_make_env.py](../../trailmate-observability/tests/test_make_env.py)): every `${VAR:?}` in the compose file has a value, `ENCRYPTION_KEY` is 64 hex, the app keys match the compose keys, and a second run changes nothing.

### 1.4 `Tracing`: off by default, mask at construction

[tracing.py](../../trailmate-observability/src/trailmate_observability/tracing.py):

```python
class Tracing:
    def __init__(self, client: Langfuse | None, public_key: str | None = None) -> None:
        self.client = client
        self.public_key = public_key

    @classmethod
    def from_env(cls, mask: Mask | None = None) -> Tracing:
        if not (os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY")):
            return cls(None)
        from langfuse import Langfuse  # imported only when tracing is on

        public_key = os.environ["LANGFUSE_PUBLIC_KEY"]
        # The secret key and LANGFUSE_BASE_URL are read from the environment by the client.
        return cls(Langfuse(public_key=public_key, mask=mask), public_key)
```

Three ideas:

1. **Off unless both keys are set.** `Tracing(None)` makes every method a cheap no-op, and the Langfuse SDK isn't even imported. Tests, CI and a laptop without Docker all run exactly as before. That's also why `startup` logs `tracing=…`: it's the one place you can see which mode you're in.
2. **It reads the process environment, not a `.env` file.** Each service's `Settings` reads its own `.env`, but `from_env` uses `os.environ`. So the `LANGFUSE_*` variables must be exported in the terminal that starts the service ([RUN-ON-MAC.md](RUN-ON-MAC.md) shows how).
3. **The mask is given when the client is constructed.** Langfuse applies it to every value of every observation, *including* the ones the LangChain handler creates. Setting a mask on the client later did not reach those spans: that was a real bug while building (see [Day 4](#45-the-bugs-found-while-building)).
   - Langfuse's docs now call `mask=` the **legacy** masking hook and recommend `mask_otel_spans=` for new setups. This repo keeps `mask=` because its tests show it covers every span the LangChain handler creates, including the `receive` node's raw input. If you switch, rerun those tests: they are the proof.

### 1.5 One request = one trace whose id is the request id

```python
    @contextmanager
    def request(self, *, request_id: str, session_id: str, name: str,
                tags: list[str] | None = None) -> Iterator[RequestTrace]:
        if self.client is None:
            yield RequestTrace()
            return
        from langfuse import propagate_attributes
        from langfuse.langchain import CallbackHandler

        client = self.client
        with (
            client.start_as_current_observation(
                name=name,
                as_type="agent",
                trace_context={"trace_id": self.trace_id_for(request_id)},
                metadata={"request_id": request_id},
            ) as root,
            propagate_attributes(
                session_id=session_id,
                trace_name=name,
                tags=tags or [name],
                metadata={"request_id": request_id},
            ),
        ):
            config: dict[str, Any] = {
                "callbacks": [CallbackHandler(public_key=self.public_key)],
                "run_name": "graph",  # the root span is `name`; the graph run sits under it
                "metadata": {"request_id": request_id},
            }

            def finish(output: dict[str, Any]) -> None:
                root.update(output=output)

            yield RequestTrace(config, finish)
```

Read it piece by piece:

- **`start_as_current_observation(...)`** starts the root span *and makes it current* (OTel context). Anything started inside the `with` block, including the handler's spans, becomes its child.
- **`trace_context={"trace_id": ...}`** sets the trace id instead of letting OTel pick a random one. A W3C trace id is 32 lowercase hex characters, and so is a TrailMate-generated request id (`uuid4().hex`). So, normally, **the trace id is the request id**: paste one id into Langfuse's search and into `grep`.
- **`trace_id_for`** handles ids that are not 32 hex (a caller may send `X-Request-ID: my-test-1`):

  ```python
  _TRACE_ID = re.compile(r"[0-9a-f]{32}")

  def trace_id_for(self, request_id: str) -> str:
      if _TRACE_ID.fullmatch(request_id) or self.client is None:
          return request_id
      return self.client.create_trace_id(seed=request_id)  # stable for a custom id
  ```

  `create_trace_id(seed=...)` hashes the seed, so the same custom id always maps to the same trace id. But that trace id is *not* the request id. The request id is still in the root span's metadata. **When you want to find a trace by its id, send a 32-hex id.**
- **`propagate_attributes(...)`** sets trace-level attributes (session, trace name, tags, metadata) on every span created inside the block. The session id is the conversation's `thread_id` in the agent, so a multi-turn conversation's traces group under one session. The workflow has no threads, so it uses the request id.
- **`RequestTrace`** is what the route gets back: the `config` to pass to the graph, and `finish(output)` to record the outcome on the root span. When tracing is off, it's an empty config and a no-op `finish`, so the route code is the same either way.

### 1.6 Every node as a span: LangChain's `CallbackHandler`

LangGraph runs on LangChain's callback system. Every runnable (the graph, each node, each chat model call) fires `on_chain_start`, `on_llm_start`, `on_chain_end` and so on to every handler in `config["callbacks"]`. Langfuse's `CallbackHandler` turns those events into observations: chains into spans, chat model calls into generations.

Two details in that `config` were learned the hard way:

- **`CallbackHandler(public_key=self.public_key)`.** Langfuse keeps **one client per public key** in the process. A handler created without `public_key` looks for a default client. With exactly one client in the process, that usually works, which is why the bug hid. In the test suite, where each test builds its own client with its own key and its own in-memory exporter, a handler without the key sent spans to a different client, or to none. It only failed when **two tests ran together**. Passing the key ties the handler to *this* `Tracing`'s client.
- **`"run_name": "graph"`.** Without it, LangChain names the graph run after the graph, and the trace showed **two spans called `chat`**: the root and the graph run. Readers couldn't tell which one held the outcome. Now the tree reads `chat` → `graph` → nodes.

The resulting trace tree for the walkthrough request:

```text
chat                    (root, type agent; output = decision_record)
└── graph               (the LangGraph run)
    ├── receive
    ├── input_guardrail
    ├── agent           ── generation (the model call: prompt, tool call, tokens)
    ├── tools
    ├── agent           ── generation
    ├── output_guardrail
    └── respond
```

### 1.7 Wiring it into the services

**The agent** ([api.py](../../trailmate-agent/src/trailmate_agent/api.py)):

```python
def create_app(settings: Settings | None = None, tracing: Tracing | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging("trailmate-agent", settings.log_level, json=settings.log_json)
    tracer = tracing if tracing is not None else Tracing.from_env(mask=trace_mask)
    ...
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        ...
        log.info("startup", tier=settings.agent_tier, tracing=tracer.enabled)
        yield
        await search.close()
        tracer.shutdown()  # flush buffered spans

    @app.post("/chat")
    async def chat(body: ChatRequest, graph: GraphDep) -> ChatResponse:
        started, state = time.perf_counter(), start(body)
        with trace_for(state) as trace:
            final: AgentState = await graph.ainvoke(state, config=trace.config)
            trace.finish(finished(final, started))
        return ChatResponse.from_state(final)
```

- **`tracing=` is injectable**, exactly like Phase 1's `get_graph`. Tests pass a `Tracing` built on an in-memory exporter, or `Tracing(None)`.
- **`tracer.shutdown()` in the lifespan.** Spans are exported in batches on a background thread. Without a flush at shutdown, the last requests before Ctrl + C never reach Langfuse.

**Streaming** needs one extra thought. The trace must stay open until the last event is sent, so `with trace_for(state)` wraps the *generator*, not the route:

```python
    @app.post("/chat/stream")
    async def chat_stream(body: ChatRequest, graph: GraphDep) -> EventSourceResponse:
        started, state = time.perf_counter(), start(body)

        async def events() -> AsyncIterator[dict[str, str]]:
            with trace_for(state) as trace:
                done = lambda final: trace.finish(finished(final, started))  # noqa: E731
                async for event in chat_events(graph, state, done, config=trace.config):
                    yield event

        return EventSourceResponse(events(), ping=15)
```

`chat_events` gained a `config` argument (passed to `graph.astream`) and an `on_done` callback that runs with the final state just before the `done` event.

**The Phase 1 workflow** got the same treatment: see [the diff](changes/phase-1-instrumentation.diff). Its `create_app` gained `tracing=`, the lifespan's `logging.basicConfig(...)` became `configure_logging("trailmate-workflow", ...)`, both endpoints run inside `tracer.request(...)`, and the root span's output is `response.model_dump()`: route, rule ids, verdicts. Its own `request_id = uuid.uuid4().hex` became `current_request_id() or uuid.uuid4().hex`, so the middleware's id is the chat's id.

Search and the embedder are **not traced**. They log with the request id, but send no spans. Their work shows up inside the agent's trace as the `tools` span's duration, and in the log trail in detail.

### 1.8 Testing traces without a server

How do you test that "each node is a span in one trace keyed by the request id" without Docker? Give the Langfuse client an in-memory OpenTelemetry exporter ([test_observability.py](../../trailmate-agent/tests/test_observability.py)):

```python
def tracing(exporter: InMemorySpanExporter) -> Tracing:
    key = f"pk-lf-local-test-{uuid.uuid4().hex}"
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    client = Langfuse(
        # Langfuse keeps one client per public key: a fresh key per test isolates exporters.
        public_key=key,
        secret_key=...,                 # a fake key: nothing is ever sent
        base_url="http://127.0.0.1:9",  # nothing listens there
        tracer_provider=provider,
        span_exporter=exporter,
        mask=trace_mask,
    )
    return Tracing(client, key)
```

- **`SimpleSpanProcessor`** exports each span the moment it ends (the default batch processor waits). Tests stay synchronous and deterministic.
- **A fresh public key per test** gives each test its own client, and so its own exporter. Together with `CallbackHandler(public_key=...)`, this is what made the two-tests-together bug visible and then fixed.
- **`base_url="http://127.0.0.1:9"`** is port 9 ("discard"). If anything tried the network, it would fail fast and visibly.

Then the test drives the real app through `httpx.ASGITransport`, with a scripted model and a fake search, and reads the spans:

```python
    traced.flush()
    spans = exporter.get_finished_spans()
    assert {format(s.context.trace_id, "032x") for s in spans} == {RID}   # one trace, = request id
    names = {s.name for s in spans}
    assert {"chat", "agent", "tools", "output_guardrail"} <= names      # node by node
```

`format(trace_id, "032x")` turns OTel's integer trace id back into 32 hex characters. The same test runs on `/chat` and `/chat/stream` (`@pytest.mark.parametrize`). The Phase 1 workflow has its twin, [test_tracing.py](../../trailmate-workflow/tests/test_tracing.py), which asserts `classify` and `trail_reply` spans and `"route": "trail"` on the root.

### Day 1: decisions and why

| Decision | Why | Alternative considered |
|---|---|---|
| One shared package, editable path dependency | Four services log and trace identically and can't drift apart | Copy the code into each service: faster on day one, diverges by day three |
| Langfuse self-hosted in Docker | The PDF asks for a local instance; trace data stays on your machine | Langfuse Cloud: no Docker needed, but prompts (even masked) leave the machine |
| Tracing off unless both keys are set | Tests, CI and Docker-less laptops run unchanged; zero cost when off | Always on, failing to export: noisy errors, and an SDK import everywhere |
| Trace id = request id | One id for logs and traces; no lookup table | A random trace id plus a `request_id` tag: works, but needs a search instead of a paste |
| `CallbackHandler` for node spans | Every node, model call and tool node, with no code in the nodes | A decorator on each node: more code, and model calls still need the handler for generations |
| Root `chat` above `graph` | The root holds the outcome (`finish`); the graph run holds the steps | Put the outcome on the graph span: it's created by the handler, so we have no handle to update |
| `tracing=` injectable in `create_app` | Tests use an in-memory exporter with no monkeypatching | Patch `Tracing.from_env` in tests: brittle |

### Day 1: how to verify

**Without Docker** (anyone can run these):

```bash
cd trailmate-observability && uv run pytest -q      # → 9 passed
cd ../trailmate-agent && uv run pytest -q tests/test_observability.py    # → 5 passed
cd ../trailmate-workflow && uv run pytest -q tests/test_tracing.py       # → 3 passed
```

Real output (2026-11-29):

```text
9 passed in 0.14s
5 passed in 0.56s
3 passed in 0.12s
```

Full suites on the same day: observability 9, agent 20, Phase 1 workflow 223 passed (+4 skipped live tests), search 14, embedder 12.

**With Docker** (not done yet; this is yours): follow [RUN-ON-MAC.md](RUN-ON-MAC.md) or [RUN-ON-WINDOWS.md](RUN-ON-WINDOWS.md) to start Langfuse and the services, send one request with a 32-hex `X-Request-ID`, and check that the trace with that id shows the tree from [1.6](#16-every-node-as-a-span-langchains-callbackhandler).

### Day 1: pitfalls

- **`LANGFUSE_*` in a service's `.env` does nothing.** `Tracing.from_env` reads the process environment. Export the variables in the terminal before you start the service, and check that `startup` says `"tracing": true`.
- **`CallbackHandler()` without `public_key`.** Works alone, breaks when two clients exist. Always pass the key.
- **A mask set after construction.** It doesn't reach the handler's spans. Give it in `Langfuse(..., mask=...)`.
- **Two spans with the same name.** Name the graph run (`run_name`) differently from the root.
- **A custom, non-hex request id isn't the trace id.** It's hashed. Use 32-hex ids when you want to paste one id everywhere.
- **No flush at shutdown** loses the last spans. `tracer.shutdown()` goes after the lifespan's `yield`.
- **Rerunning `make_env.py` after the stack has started.** It refuses, on purpose. If you delete the files and rerun it anyway, the databases keep the old passwords. Start over with `down -v`.

### Day 1: try it yourself

1. In [test_observability.py](../../trailmate-observability/tests/test_observability.py), print `[(s.name, s.parent.span_id if s.parent else None) for s in spans]` and draw the tree it describes.
2. Remove `public_key=self.public_key` from the `CallbackHandler` call. Run the agent's `tests/test_observability.py` on its own, then the whole suite. Which run fails, and why?
3. Remove `"run_name": "graph"` and count the spans named `chat` in the agent test.
4. Send `X-Request-ID: my-test-request-1` in a test, and assert what the trace id becomes. (Hint: `Langfuse.create_trace_id(seed=...)` is a static method.)
5. Change `SimpleSpanProcessor` to `BatchSpanProcessor` in a test and remove `traced.flush()`. What happens, and what does that tell you about shutdown in production?

### Day 1: check your understanding

1. What is the difference between a span and a generation, and which TrailMate steps produce each?
2. Why can the trace id simply *be* the request id? When can't it?
3. What does `start_as_current_observation` do that a plain "create a span" call wouldn't?
4. Why must `CallbackHandler` get the public key?
5. What happens to tracing when `LANGFUSE_SECRET_KEY` is missing, and why is that the right default?
6. How do the tests check spans without a Langfuse server?

<details><summary>Answers</summary>

1. A span is any unit of work: name, timing, input, output. A generation is a span for one model call, with model name, prompt, completion and token usage on top. Graph nodes, the graph run and the root are spans. Each chat model call inside `agent` (or Phase 1's `trail_reply` and `general_reply`) is a generation.
2. A W3C trace id is 32 lowercase hex characters, and a generated request id is `uuid4().hex`, also 32 lowercase hex. So it's passed through as-is. A caller-supplied id that isn't 32 hex (`my-test-1`) can't be a trace id, so it's hashed into one with `create_trace_id(seed=...)`, stable but different.
3. It makes the new span the *current* one in OpenTelemetry's context, so everything started inside the `with` block (the handler's graph and node spans) becomes its child, in the same trace.
4. Langfuse keeps one client per public key. Without the key, the handler picks a default client, which may be a different one (another test's) or none, so spans go to the wrong exporter or nowhere.
5. `from_env` returns `Tracing(None)`: no SDK import, an empty config, a no-op `finish`. The app behaves exactly as before. Tracing is an add-on; a missing key must never break serving requests.
6. The Langfuse client is built with OTel's `InMemorySpanExporter` and a `SimpleSpanProcessor`. Finished spans land in a list that the test reads: names, trace ids, attributes.

</details>

---

## Day 2: tracing decisions, not just steps

| | |
|---|---|
| **PDF task** | Make sure the agent's actual decisions are visible in the trace, not just that a node ran. Which tool it chose to call, if any, and why, should be reconstructable from the trace alone. |
| **Deliverable** | A trace where you can tell, without reading code, what the agent decided and why. ✅ in tests (root span output asserted); ⏳ seen in the UI |
| **Read first** | [Langfuse: observation types](https://langfuse.com/docs/observability/features/observation-types) · [Langfuse: masking](https://langfuse.com/docs/observability/features/masking) · [OWASP LLM02: sensitive information disclosure](https://genai.owasp.org/llmrisk/llm022025-sensitive-information-disclosure/) |

### 2.1 "A node ran" is not "a decision was made"

After Day 1, a trace shows that `agent` ran, then `tools`, then `agent` again. You can *infer* that the model decided to search. But to know **which tool, with what query, and why**, you would have to open the first generation and read the model's raw output. That's reading the model's internals, not a record of the decision.

Day 2 makes the decision a first-class record in two places:

1. **The model has to give a reason.** It's part of the tool schema.
2. **The root span's output summarizes every decision**, in order, with each tool call's arguments.

### 2.2 The tool schema requires a `reason`

[tools.py](../../trailmate-agent/src/trailmate_agent/tools.py) (built in Phase 3, and the hook Phase 4 relies on):

```python
class SearchTrails(BaseModel):
    """Search TrailMate's trail database for trails that match what the person wants."""

    query: str = Field(description="A short description of the trail the person wants")
    reason: str = Field(description="One short sentence: why a search is needed")


class AskClarifyingQuestion(BaseModel):
    """Ask the person one short question when the request is too vague to search well."""

    question: str = Field(description="The single question to ask")
    reason: str = Field(description="One short sentence: what is missing")
```

Because `reason` is a required argument, every tool call the model makes carries its own one-sentence justification. It costs a few tokens and gives you the "why" for free. (The search itself ignores `reason`: it's for humans reading the trace.)

### 2.3 `decision_record` on the root span

[trailmate_agent/tracing.py](../../trailmate-agent/src/trailmate_agent/tracing.py):

```python
def decision_record(final: AgentState) -> dict[str, Any]:
    """The run's decisions, in order, with each tool call's arguments (including `reason`)."""
    tool_calls = [
        {"tool": call["name"], **call["args"]}
        for message in final.get("messages", [])
        if isinstance(message, AIMessage)
        for call in message.tool_calls
    ]
    return {
        "route": "blocked" if final.get("blocked") else "agent",
        "decisions": final.get("decisions", []),
        "tool_calls": tool_calls,
        "searches": final.get("searches", 0),
        "blocked": final.get("blocked", False),
        "fallback_used": final.get("fallback_used", False),
        "response": final.get("response", ""),
    }
```

- **`decisions`** comes from the `agent` node, which appends one word per step: `search`, `clarify`, `answer` or `fallback` (`decision_of(message)` in [nodes.py](../../trailmate-agent/src/trailmate_agent/nodes.py)). It's computed by plain code from the model's message, never asked of the model a second time.
- **`tool_calls`** walks every `AIMessage` in the run and flattens each call into `{"tool": ..., "query": ..., "reason": ...}`.
- The route calls `trace.finish(finished(final, started))`. `finished` writes the `chat` log line and returns `decision_record(final)`, which `finish` puts on the root span as its output.

So when you click the root `chat` span, its output reads like this (shape from [WALKTHROUGH.md](WALKTHROUGH.md); the values are the model's):

```json
{ "route": "agent",
  "decisions": ["search", "answer"],
  "tool_calls": [{"tool": "search_trails", "query": "easy waterfall walk dog-friendly",
                  "reason": "The user wants a trail recommendation…"}],
  "searches": 1, "blocked": false, "fallback_used": false, "response": "…" }
```

**The deterministic counterpart in Phase 1.** The workflow has no model decisions. Its root output is `response.model_dump()`, which already includes the route and the `trace` steps with matched rule ids (`trail:kw:hike`) and guardrail verdicts. Rule ids are the workflow's "reason".

**Why the reason goes to the trace and not to the log.** The `reason` and the `query` are model text, and model text can echo the user's words. The agent node says so in a comment:

```python
        # Metadata only. The tool's `reason` is model text, so it goes to the trace, not logs.
        log.info(
            "agent_step", decision=decision, **{k: v for k, v in details.items() if v is not None}
        )
```

The log gets `decision=search tool=search_trails`; the trace gets the full call.

### 2.4 Masking: why the trace needs it more than the logs

The trace records **node inputs and model prompts**. Look at what the first node receives: the `receive` node's input is the state with `message`, **the raw message exactly as the user typed it**. The input guardrail redacts emails, cards and phone numbers, but that runs *after* `receive`. So the `receive` span, the `input_guardrail` span's input, and the graph span's input all hold the original text.

This was found by the first trace test, not by thinking about it: the fake email showed up in the `receive` node's span. In the same way, the system prompt sent to the model (visible in each generation's input) contains the canary, the secret marker that detects prompt leaks. A canary that's readable in every trace isn't secret any more.

The fix is a mask that reuses Phase 1's own rules, so there's one definition of "personal data" in the codebase ([trace_mask.py](../../trailmate-workflow/src/trailmate_workflow/guardrails/trace_mask.py)):

```python
def _mask_text(text: str) -> str:
    masked: str = redact_pii(text.replace(CANARY, "[CANARY]"))[0]
    return masked


def trace_mask(*, data: Any, **_: Any) -> Any:
    """Langfuse's mask hook: walk dicts and lists, mask every string."""
    if isinstance(data, str):
        return _mask_text(data)
    if isinstance(data, dict):
        return {key: trace_mask(data=value) for key, value in data.items()}
    if isinstance(data, list | tuple):
        return [trace_mask(data=value) for value in data]
    return data
```

- **Keyword-only `data`** is Langfuse's mask signature. The `**_` accepts any extra arguments a future SDK passes.
- **It walks nested data.** Span inputs are dicts of lists of messages. A mask that only handled top-level strings would miss almost everything.
- **Numbers, booleans and `None` pass through** unchanged, so timings and counts stay readable.
- **It lives in Phase 1's package** (`guardrails/`), next to the patterns it uses. The agent re-exports it (`from trailmate_workflow.guardrails.trace_mask import trace_mask`). The rules for personal data have one owner.
- **It is given at client construction**: `Tracing.from_env(mask=trace_mask)`.

The result in a trace: `[EMAIL]` wherever the address was, in every span, including `receive`, and `[CANARY]` in the system prompt.

### 2.5 The test that pins all of it

```python
@pytest.mark.parametrize("endpoint", ["/chat", "/chat/stream"])
async def test_a_trace_shows_what_the_agent_decided_and_why(endpoint: str) -> None:
    ...
            json={"message": f"a quiet waterfall, mail {FAKE_EMAIL}", "thread_id": "t1"},
    ...
    root = next(s for s in spans if s.name == "chat")
    text = json.dumps(dict(root.attributes or {}))
    for fact in ("search_trails", "quiet waterfall", "needs trail data", "Cascade Falls"):
        assert fact in text, fact  # which tool, with what query, and why
    everything = json.dumps([dict(s.attributes or {}) for s in spans])
    assert FAKE_EMAIL not in everything  # personal data is masked before export
    assert CANARY not in everything  # so is the system prompt's canary
    assert "t1" in text  # the session id groups a conversation
```

The scripted model calls `search_trails(query="quiet waterfall", reason="needs trail data")`, then answers. The test checks the four facts a reader needs (tool, query, reason, answer) on the root span, and that the email and canary appear in **no** span at all. `FAKE_EMAIL` is an `example.com` address. A separate unit test checks that the mask walks nested data: `{"a": [f"mail {FAKE_EMAIL}", {"b": CANARY}], "n": 3}` becomes `{"a": ["mail [EMAIL]", {"b": "[CANARY]"}], "n": 3}`.

### Day 2: decisions and why

| Decision | Why | Alternative considered |
|---|---|---|
| `reason` is a required tool argument | The "why" is recorded at the moment of the decision, by the decider | Ask the model afterwards to explain: a second call, and a rationalization rather than a reason |
| Decisions summarized on the root span | One click shows the whole story; no need to open generations | Leave it in the generations: correct, but needs expertise to read |
| `decisions` computed by code from the message | Deterministic, testable, can't disagree with what happened | A model-written summary: may not match the actual calls |
| Reason and query in the trace, not the log | They're model text and can echo the user | Log them "for debugging": a privacy leak in a place many people read |
| One mask, owned by Phase 1's guardrails | One definition of personal data; a new pattern protects both the model input and traces | A separate trace-only regex list: two lists that drift |
| Mask strings everywhere, recursively | Inputs are nested message structures | Mask only top-level strings: misses nearly everything |

### Day 2: how to verify

```bash
cd trailmate-agent && uv run pytest -q tests/test_observability.py -k "decided or mask"
cd ../trailmate-workflow && uv run pytest -q tests/test_tracing.py
```

Both pass on the build machine (the agent file's 5 tests and the workflow's 3, shown in Day 1). In the UI (yours to do): click the root `chat` span of a search request and read its Output. Then send a message with a made-up `name@example.com` address and check that `[EMAIL]` appears in the `receive` span's input.

### Day 2: pitfalls

- **Assuming the guardrail protects the trace.** It protects the *model*. Tracing records the state before the guardrail runs. Mask at export.
- **Masking only some fields.** The handler records inputs, outputs and metadata, nested. Mask recursively.
- **Leaking the canary through traces.** The system prompt is in every generation's input.
- **Logging the `reason`.** It's model text. Count it, or name the tool, but don't log it.
- **A decision record built from a different source than the routing.** `decision_of` and `route_after_agent` both read the model's message, so the record can't disagree with the path actually taken.

### Day 2: try it yourself

1. Add a `phone` to the test message in `test_a_trace_shows_what_the_agent_decided_and_why` (use a fake one) and assert it's masked. Which part of `redact_pii` handles it?
2. Make `reason` optional in `SearchTrails`. Run `scripts/decision_check.py` against the live agent and compare how often the model still gives one.
3. Add `"tool_results"` to `decision_record`: the trail ids returned by each search. Where in the state do you find them, and is any of it personal data?
4. Write a test that a **blocked** message (an injection attempt) produces `decisions == []` and `route == "blocked"` on the root span.
5. Break the mask on purpose (return `data` unchanged). Which tests fail? This is the "watch it fail" habit from Phase 1's review.

### Day 2: check your understanding

1. Why isn't "the `tools` node ran" enough to satisfy the PDF?
2. Where exactly does the agent's "why" come from, and where does it end up?
3. Why did the raw email reach the trace even though the input guardrail redacts it?
4. Why does the mask live in Phase 1's `guardrails` package?
5. Why is the `reason` in the trace but not in the logs?

<details><summary>Answers</summary>

1. It shows a step happened, not what was chosen or why. The PDF asks that the chosen tool and the reason be reconstructable from the trace alone. Inferring them from node order, or reading the raw generation, isn't "without reading code".
2. From the model: `reason` is a required argument of both tools, so each tool call carries one sentence. `decision_record` copies every call's arguments into the root span's output, next to the ordered `decisions`.
3. Tracing records each node's input. `receive` runs before `input_guardrail` and its input state holds `message`, the raw text. The guardrail changes `text` for later nodes; it can't change what was already recorded.
4. Phase 1 owns the definition of personal data (`redact_pii`) and the canary. Reusing them means one list of patterns protects the model input, the stream and the traces. A second list would drift.
5. The reason is model-written text, which can quote the user. Traces sit behind a login and are masked. Logs get shipped, kept and grepped by many people, so they carry metadata only.

</details>

---

## Day 3: structured logging and correlation

| | |
|---|---|
| **PDF task** | Add structured logging across the system. Tie every log line for a single request together with a shared identifier. |
| **Deliverable** | One real request's full log trail, readable end to end via a single ID. ✅ verified live across the agent, search and embedder |
| **Read first** | [structlog: getting started](https://www.structlog.org/en/stable/getting-started.html) · [structlog: standard library logging](https://www.structlog.org/en/stable/standard-library.html) · [structlog: context variables](https://www.structlog.org/en/stable/contextvars.html) · [Python `contextvars`](https://docs.python.org/3/library/contextvars.html) · [Starlette: pure ASGI middleware](https://starlette.dev/middleware/#pure-asgi-middleware) |

### 3.1 What a structured log line is

Phase 1 logged one formatted string per request: `INFO trailmate: request_id=0559d7… route=None nodes=… total_ms=1.8`. Readable by a human, but to filter it by route you need a regex. Phase 4 logs **one JSON object per line**:

```json
{"query_chars": 25, "k": 3, "results": ["blackrock-summit", "eagles-perch-trail", "rocky-point-trail"], "took_ms": 482.5, "event": "search", "request_id": "demo0000000000000000000000000004", "service": "trailmate-search", "level": "info", "logger": "trailmate.search", "timestamp": "2026-11-29T10:46:55.938367Z"}
```

That's a real line from `trailmate-search`. Every line has `event`, `service`, `level`, `logger` and `timestamp`, plus `request_id` during a request, plus that event's own fields. Any tool (`jq`, a log store, a 30-line Python script) can filter on fields instead of parsing text.

You write a line like this:

```python
log = get_logger("trailmate.search")
log.info("search", query_chars=len(body.query), k=body.k,
         results=[r.trail_id for r in response.results], took_ms=response.took_ms)
```

The first argument is the **event name**: a short, stable identifier (`search`, `tool_call`, `chat`), not a sentence. The keyword arguments are the fields.

### 3.2 `configure_logging`: one renderer for structlog *and* the standard library

A service has two kinds of loggers: our structlog ones, and plain `logging` ones in libraries (uvicorn's "Started server process", httpx's request lines, Phase 1's `trailmate` logger). If only structlog rendered JSON, half the lines would be plain text without a request id. [logs.py](../../trailmate-observability/src/trailmate_observability/logs.py) routes both through one formatter:

```python
def configure_logging(service: str, level: str = "INFO", *, json: bool = True,
                      stream: IO[str] | None = None) -> None:
    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,  # adds request_id bound by the middleware
        _add_service(service),
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    renderer: Processor = (
        structlog.processors.JSONRenderer() if json else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=[*shared, structlog.processors.format_exc_info],
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.format_exc_info,
            renderer,
        ],
    )
    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(formatter)
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    ...
```

How a line flows:

```mermaid
graph LR;
    s["log.info('search', k=3)<br/>(structlog)"] --> sp["shared processors<br/>+ wrap_for_formatter"];
    sp --> h[stdlib root handler];
    p["logging.getLogger('uvicorn.error').info(...)<br/>(stdlib)"] --> h;
    h --> f["ProcessorFormatter<br/>foreign_pre_chain for stdlib records"];
    f --> r["JSONRenderer or ConsoleRenderer"];
    r --> out[stdout];
```

- **structlog lines** run the `shared` processors, then `wrap_for_formatter` hands the event dict to stdlib logging.
- **stdlib lines** ("foreign" records) get the same `shared` processors through `foreign_pre_chain`, so they also gain `service`, `level`, `timestamp` and `request_id`.
- **One handler on the root logger** renders both. `root.handlers[:] = [handler]` replaces, rather than adds to, whatever was there, so calling it twice doesn't double every line.
- **`merge_contextvars` comes first.** It copies whatever is bound in structlog's context (the request id) into every event.
- **uvicorn** gets its handlers cleared and propagates to ours. Its access log is **disabled**, because the middleware writes a better one (`http_request`, with the request id and duration).
- **Noisy libraries** (`httpx`, `httpcore`, `opentelemetry`, `langfuse`) are set to WARNING.
- **`json=False`** (`LOG_JSON=false`, or `EMBEDDER_LOG_JSON=false` for the embedder) switches to coloured console output for local reading. Same fields, different renderer.
- **`stream=`** exists for tests, which pass an `io.StringIO` and parse the lines.

This also replaces Phase 1's `logging.basicConfig(...)` in the workflow's lifespan, which solved the same "lines don't appear under uvicorn" problem in a simpler way.

### 3.3 Context variables: bind once, every line gets it

How does `request_id` appear in a line logged deep inside the search service, by code that never received it as an argument? `contextvars`.

A `ContextVar` holds a value **per execution context**. Each asyncio task runs in its own copy of the context, created when the task starts. So a value set at the start of handling a request is visible to everything that request runs, including tasks it starts, and is invisible to every other request running concurrently on the same thread. (A thread-local would be wrong here: one event loop thread serves many requests at once.)

structlog's `contextvars` module is a ready-made dict-in-a-ContextVar:

```python
structlog.contextvars.clear_contextvars()
structlog.contextvars.bind_contextvars(request_id=rid)
# ... any log line in this request now carries request_id, via merge_contextvars
structlog.contextvars.clear_contextvars()
```

Starlette runs sync routes (the embedder's `def embed`) in a thread pool, and copies the context when it does. That's why the embedder's `embed` and `rerank` lines carry the id even though they run on worker threads.

### 3.4 The request-id middleware: pure ASGI

[request_id.py](../../trailmate-observability/src/trailmate_observability/request_id.py):

```python
REQUEST_ID_HEADER = "X-Request-ID"
# Ids from other callers are echoed into logs and headers, so accept only a safe alphabet.
_SAFE_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")
_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)


class RequestIdMiddleware:
    """Pure ASGI (not BaseHTTPMiddleware), so it never buffers a streaming response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = dict(scope["headers"]).get(REQUEST_ID_HEADER.lower().encode(), b"")
        text = incoming.decode("latin-1")
        rid = text if _SAFE_ID.fullmatch(text) else uuid.uuid4().hex
        token = _request_id.set(rid)
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=rid)
        status, started = 500, time.perf_counter()

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = rid
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            log = _access_log.debug if scope["path"] == "/health" else _access_log.info
            log("http_request", method=scope["method"], path=scope["path"], status=status,
                duration_ms=round((time.perf_counter() - started) * 1000, 1))
            structlog.contextvars.clear_contextvars()
            _request_id.reset(token)
```

**Why pure ASGI and not `BaseHTTPMiddleware`?** `BaseHTTPMiddleware` (the `@app.middleware("http")` style) is easier to write, but it wraps the response body in its own stream and runs the endpoint in a separate task. For SSE that can mean buffering or broken streaming, and it means a context variable set in the endpoint isn't seen by the middleware afterwards. A pure ASGI middleware is just a function around `self.app(scope, receive, send)`. It wraps `send` to see the status and add a header, and lets every message through as it comes, so streaming is untouched. And because the endpoint runs *inside* its `await`, the context variable it set is visible all the way down.

Other details:

- **The header is read from raw ASGI headers**, which are lowercase bytes. `latin-1` decoding never fails on arbitrary bytes.
- **`status` starts at 500**, so if the app raises before sending a response, the access line says 500, not a stale value.
- **`finally`** guarantees the access line is written and the context cleared even on an exception or a client disconnect.
- **`_request_id.reset(token)`** restores the previous value exactly, rather than setting `None`. That's the correct way to undo a `ContextVar.set`.
- **`/health` is logged at DEBUG**, so health checks don't flood the logs.
- **The id is echoed on the response** (`X-Request-ID`), so a client (or you, with `curl -i`) always knows which id to search for.

### 3.5 Safe incoming ids

The middleware trusts a caller's id **only if it matches `[A-Za-z0-9_-]{8,64}`**. Otherwise it makes a new one. Why be strict?

- The id is written into every log line and echoed in a response header. An id containing a newline could forge extra log lines in a plain-text log, or try to inject a header. An id with quotes or control characters can confuse whatever parses the logs later.
- An unbounded id lets a caller make every log line enormous.
- 8 characters minimum keeps `X-Request-ID: 1` from colliding with everything.

The test sends `"bad id\nwith newline"` and checks the response carries a fresh 32-hex id instead.

### 3.6 Forwarding the id to the next service

The agent calls search, and search calls the embedder. Each outgoing call adds the current id:

```python
def outgoing_headers() -> dict[str, str]:
    """Headers to forward on a call to another TrailMate service."""
    rid = _request_id.get()
    return {REQUEST_ID_HEADER: rid} if rid else {}
```

Used in the agent's `tools` node:

```python
                body = await search.search(
                    str(call["args"].get("query", "")), settings.search_k, outgoing_headers()
                )
```

and in search's [embedder_client.py](../../trailmate-search/src/trailmate_search/embedder_client.py):

```python
        response = await self._client.post(
            "/embed", json={"texts": [text], "input_type": "query"}, headers=outgoing_headers()
        )
```

The receiving service's middleware sees a safe id in `X-Request-ID` and reuses it. That's the whole propagation mechanism: one header, one middleware on each side. The headers are passed **per call**, not set on the shared `httpx.AsyncClient`, because the client lives for the whole app while the id changes per request.

The Java search service does the same with a servlet filter that puts the id in the logging MDC and a Feign interceptor that forwards it (see the cheat sheet's Phase 4 section in [cheatsheet.md](../../cheatsheet.md#phase-4-observability-and-instrumentation)). It logs with the id, but sends no traces.

### 3.7 What each service logs (metadata only)

The Phase 1 rule still holds: **log ids, names, counts and timings; never the user's words or the model's.**

| Service | Event | Fields | Deliberately *not* logged |
|---|---|---|---|
| every service | `http_request` | method, path, status, duration_ms | body, query string |
| agent | `startup` | tier, tracing | keys |
| agent | `agent_step` | decision, tier, tools_offered, model, tool | the reply, the tool's query and reason |
| agent | `tool_call` | tool, outcome, searches, ms, results, close_call, top | the query, result text |
| agent | `chat` | thread_id, route, decisions, searches, tier, model, fallback, blocked, nodes, total_ms | message, response |
| search | `search` | query_chars, k, results (trail ids), took_ms | the query |
| embedder | `embed` / `rerank` | texts, input_type, ms / documents, ms | the texts |

Notice `query_chars=len(body.query)` instead of the query. Length is often all you need to debug ("was it empty? was it huge?"), and it's not personal data.

A test pins the rule for the agent: it sends a message containing a fake `example.com` address and asserts that neither the address nor the words "quiet waterfall" appear anywhere in stdout, while the `chat`, `agent_step` and `tool_call` lines are there with the right fields.

### 3.8 `log_trail.py`: one id, every service, in time order

[log_trail.py](../../trailmate-observability/scripts/log_trail.py) is 50 lines with no dependencies:

```python
def trail(request_id: str, paths: list[Path]) -> list[dict[str, Any]]:
    records = []
    for path in paths:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.startswith("{"):
                continue  # startup banners, tracebacks: not JSON lines
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("request_id") == request_id:
                records.append(record)
    return sorted(records, key=lambda r: str(r.get("timestamp", "")))
```

- **It skips anything that isn't a JSON line**: banners, tracebacks, the embedder's progress bars.
- **It sorts by timestamp across files.** Every service writes ISO timestamps in UTC, so string order is time order. (On one machine the clocks agree. Across machines you'd need synchronized clocks, or trace spans, which carry parent links.)
- **It prints** `time  service  event  remaining fields`.

Why a script and not `grep`? `grep <id> logs/*.log` finds the lines but leaves them in per-file order, as raw JSON. The script interleaves the three services into one story. It works the same on macOS and Windows, where `grep` isn't available by default.

### Day 3: decisions and why

| Decision | Why | Alternative considered |
|---|---|---|
| structlog with `ProcessorFormatter` | Our lines and library lines (uvicorn, httpx) get the same fields and the same request id | structlog alone: library lines stay plain text without ids |
| JSON to stdout | One line per event; any tool can parse it; the platform (or `tee`) decides where it goes | Log files opened by the app: rotation and paths become the app's problem |
| `contextvars` for the request id | Follows the async task; correct under concurrency | Pass the id to every function: invasive. Thread-locals: wrong with asyncio |
| Pure ASGI middleware | Never buffers SSE; context visible in the endpoint | `BaseHTTPMiddleware`: simpler code, known streaming and context problems |
| Reuse a caller's id only if safe | Lets a client choose its id (walkthrough, tests) without log injection | Always generate: callers can't correlate. Always trust: injection risk |
| Forward with a per-call header | One header, standard name, works with any HTTP client and Java | W3C `traceparent` everywhere: the right long-term answer, more moving parts for search and embedder |
| Event name + fields, metadata only | Queryable, and safe to ship and keep | Free-text messages with user content: easy, unsafe |
| Disable uvicorn's access log | The middleware's line has the id and duration | Keep both: two lines per request, one without an id |

### Day 3: how to verify

**Tests** (no services needed): the middleware, the logging and `log_trail` are covered by `trailmate-observability`'s 9 tests. The agent's log rules are in `test_logs_for_one_chat_share_its_id_and_hold_no_text`.

**Live** (done on the build machine, 2026-11-29): embedder, search (`SEARCH_BACKEND=memory`) and agent running, each writing to its own log file. One request with a known id:

```bash
curl -s 127.0.0.1:8010/chat -H 'content-type: application/json' \
  -H 'X-Request-ID: demo0000000000000000000000000004' -d '{"message":"…"}'
cd trailmate-observability
uv run python scripts/log_trail.py demo0000000000000000000000000004 agent.log search.log embedder.log
```

Real output:

```text
10:46:55.428  trailmate-agent     HTTP Request: POST http://127.0.0.1:11434/v1/chat/completions "HTTP/1.1 200 OK"
10:46:55.441  trailmate-agent     agent_step  decision=search tier=qwen3:4b-instruct tools_offered=True model=qwen3:4b-instruct tool=search_trails
10:46:55.888  trailmate-embedder  embed  texts=1 input_type=query ms=418.2
10:46:55.889  trailmate-embedder  http_request  method=POST path=/embed status=200 duration_ms=421.8
10:46:55.937  trailmate-embedder  rerank  documents=15 ms=44.5
10:46:55.937  trailmate-embedder  http_request  method=POST path=/rerank status=200 duration_ms=45.5
10:46:55.938  trailmate-search    search  query_chars=25 k=3 results=['blackrock-summit', 'eagles-perch-trail', 'rocky-point-trail'] took_ms=482.5
10:46:55.939  trailmate-search    http_request  method=POST path=/search status=200 duration_ms=487.7
10:46:55.940  trailmate-agent     tool_call  tool=search_trails outcome=searched searches=1 ms=496.3 results=3 close_call=True top=blackrock-summit
10:46:56.510  trailmate-agent     HTTP Request: POST http://127.0.0.1:11434/v1/chat/completions "HTTP/1.1 200 OK"
10:46:58.415  trailmate-agent     agent_step  decision=answer tier=qwen3:4b-instruct tools_offered=True model=qwen3:4b-instruct
10:46:58.421  trailmate-agent     chat  thread_id=7574945c62184c749a8e926c96866e85 route=agent decisions=['search', 'answer'] searches=1 tier=qwen3:4b-instruct model=qwen3:4b-instruct fallback=False blocked=False nodes=['receive', 'input_guardrail', 'agent', 'tools', 'agent', 'output_guardrail', 'respond'] total_ms=6213.9
10:46:58.422  trailmate-agent     http_request  method=POST path=/chat status=200 duration_ms=6222.7

13 lines for request demo0000000000000000000000000004
```

How to read it:
- The **model decided to search** at 55.441. The search took about half a second end to end: 418 ms embedding the query, 45 ms reranking 15 candidates.
- `close_call=True`: the top results scored close together, which the agent tells the model.
- The **second model step answered**. The whole request took 6.2 s, and roughly 5.7 of that was the two model calls.
- **Three services, one id, no user text.** The query appears only as `query_chars=25`.
- The two `HTTP Request:` lines come from the OpenAI client's HTTP library. They carry the id too, because stdlib lines go through the same formatter. (They show the Ollama URL, which is configuration, not user data.)

### Day 3: pitfalls

- **Stale processes.** While building, a "restart" silently failed: the old search and embedder processes still held ports 8001 and 8002, so the new code never ran. The symptom: the log trail **stopped at the agent**, with no `search` or `embed` lines for the id. Check which process owns a port before trusting a restart (`lsof -nP -iTCP:8002 -sTCP:LISTEN` on macOS).
- **Not clearing the context** at the end of a request. A reused task or thread would carry the previous request's id. The middleware clears it in `finally`, and a test checks `current_request_id() is None` afterwards.
- **Trusting a caller's header unchecked.** Validate it against a safe alphabet and length.
- **Setting the id header on the shared HTTP client.** The client is app-wide; the id is per request. Pass headers per call.
- **Mixing log formats in one file.** If something prints plain text to stdout (the embedder's progress bars), `log_trail.py` skips it. A JSON parser that doesn't skip would crash.
- **Logging "just the query, for debugging".** That's a PII leak. Log its length.
- **`LOG_JSON=false` files can't be trailed.** The console renderer isn't JSON. Use it for reading live, not for files you'll search.

### Day 3: try it yourself

1. Add a `clarify` log event in the agent's `clarify` node with metadata only. What fields are useful, and which are tempting but unsafe?
2. Send a request with `X-Request-ID: short` and one with 65 characters. Check the response headers with `curl -i`. What id did you get back?
3. Replace `RequestIdMiddleware` with an `@app.middleware("http")` version in a copy of the agent, then stream a reply with `curl -N`. Does it still stream token by token? Does `current_request_id()` still work inside the route?
4. Extend `log_trail.py` with `--since` and `--event` filters. Write the test first, like [test_log_trail.py](../../trailmate-observability/tests/test_log_trail.py).
5. Start the embedder with `EMBEDDER_LOG_JSON=false` and compare the same request's lines in both renderers.

### Day 3: check your understanding

1. How does a log line in the embedder get the request id, when no embedder function receives it as an argument?
2. Why does `configure_logging` need `ProcessorFormatter` and `foreign_pre_chain`?
3. Why is the middleware pure ASGI instead of `BaseHTTPMiddleware`?
4. Why does the middleware reject `X-Request-ID: bad id\nwith newline`?
5. Why are headers passed per call instead of being set on the `httpx.AsyncClient`?
6. The log trail for a request shows agent lines only. What are the likely causes?

<details><summary>Answers</summary>

1. Search forwards `X-Request-ID` on its call. The embedder's middleware reuses the safe id and binds it with `bind_contextvars`. Every structlog line runs `merge_contextvars`, which copies it into the event. Starlette copies the context into the thread pool for sync routes, so `embed` and `rerank` see it.
2. Library code logs through stdlib `logging`. `ProcessorFormatter` renders stdlib records with structlog's renderer, and `foreign_pre_chain` runs the same processors on them (service, level, timestamp, request id), so every line looks the same and can be correlated.
3. `BaseHTTPMiddleware` wraps the response body and runs the endpoint in a separate task, which can buffer SSE and hide context changes. Pure ASGI just wraps `send`, lets every message pass as it comes, and runs the endpoint inside its own context.
4. Ids are echoed into logs and response headers. A newline could forge log lines or headers. Only 8–64 characters of `[A-Za-z0-9_-]` are accepted; anything else gets a fresh id.
5. The client is created once for the whole app; the id changes per request. A header fixed on the client would send one request's id with every other request's calls.
6. The downstream services didn't receive the id, or aren't the processes you think. Check that search and the embedder are running the current code (a stale process on the port), that they're writing to the files you passed, and that the agent's search call succeeded (`tool_call outcome=`).

</details>

---

## Day 4: wrap-up

| | |
|---|---|
| **PDF task** | Pick a genuinely interesting request (a tool call and/or an ambiguous message) and walk through its full trace and log trail live. Write a short retro: what would have been hard to debug without this instrumentation. |
| **Deliverable** | A fully observable system, plus a live walkthrough proving it. ✅ script and retro written; logs part rehearsed live; ⏳ trace part needs Langfuse running |

### 4.1 Picking the request

A good walkthrough request exercises a decision. "an easy waterfall walk where my dog is welcome" does:

- It needs data, so the agent should **search** (a tool call with a reason).
- "Dog is welcome" is a soft constraint the search has to rank on, so results are often a **close call**.
- It's short and has no personal data, so you can show it on screen.

For the masking moment, a second message with a made-up `name@example.com` address shows `[EMAIL]` in every span.

**Send it with a known, 32-hex id**, so the same string finds the logs and the trace:

```bash
curl -s 127.0.0.1:8010/chat -H 'content-type: application/json' \
  -H 'X-Request-ID: feedface000000000000000000000001' \
  -d '{"message":"an easy waterfall walk where my dog is welcome"}'
```

(An id like `walkthrough…` or `demo…` works for the logs, but contains non-hex letters, so its trace id is derived, not equal. See [1.5](#15-one-request--one-trace-whose-id-is-the-request-id).)

### 4.2 The walkthrough

[WALKTHROUGH.md](WALKTHROUGH.md) is the script, 5–7 minutes:

1. Send the request with a known id.
2. **The log trail**: `log_trail.py` across three services; point at decision, embed, rerank, search, tool_call, answer, chat.
3. **The trace, what ran**: the tree from [1.6](#16-every-node-as-a-span-langchains-callbackhandler), and the two generations.
4. **The trace, what was decided and why**: the root span's output (`decision_record`), then the same tool call and `reason` inside the first generation.
5. **What's not in the trace**: `[EMAIL]` and `[CANARY]`.

### 4.3 The retro

[RETRO.md](RETRO.md) names three real problems and what found them:

1. **The agent that answered without searching** (Phase 3): now a log query (`decisions=['answer'] searches=0` on a trail request) instead of an anecdote.
2. **Stale services after a code change**: a log trail that stopped at the agent.
3. **Personal data in the trace store**: found by a test asserting no PII in any exported span.

### 4.4 Answering "but is it really end to end?"

Be ready to separate the two halves honestly:

- **Logs:** yes, live, three services, one id. You can show it on the build machine today.
- **Traces:** the shape (span names, trace id = request id, decisions with reasons, masking) is asserted by tests against the real Langfuse SDK and a real in-memory OTel exporter. What hasn't happened yet is a real Langfuse server receiving those spans. The first `docker compose up` closes that.

### 4.5 The bugs found while building

Each of these was found by a test or by the instrumentation itself. Each is a good walkthrough story.

| # | What went wrong | How it showed up | The fix | The lesson |
|---|---|---|---|---|
| 1 | The fake email appeared in the `receive` node's span | The first trace test's "no PII in any span" assertion | `trace_mask` on the client: Phase 1's redaction plus the canary | Tracing records state *before* your guardrails run |
| 2 | A mask set on the client after construction didn't reach the handler's spans | Root span masked, node spans not | Pass `mask=` to `Langfuse(...)` | Configure the client fully when you build it |
| 3 | `CallbackHandler()` without `public_key` used a different client, or none | Passed alone; failed only when two tests ran together | `CallbackHandler(public_key=...)` | Langfuse keeps one client per key. Tests with isolated clients expose hidden globals |
| 4 | Two spans named `chat` in one trace | Reading the span names in a test | `run_name: "graph"` | Names are the UI. Make each one unique and meaningful |
| 5 | Old search and embedder processes kept their ports after a "restart" | The log trail stopped at the agent | Check port owners; restart cleanly | Correlated logs turn "the feature doesn't work" into "those aren't the new processes" |

### Day 4: decisions and why

| Decision | Why | Alternative considered |
|---|---|---|
| A tool-calling request for the demo | Shows a decision, a reason, three services and a close call in one request | A greeting: proves nothing about decisions |
| A caller-chosen 32-hex id | Paste one id into the logs and into Langfuse | Read the generated id from the response first: works, slower on stage |
| Show logs first, trace second | Logs work without Docker; the trace adds the "why" | Trace only: if Langfuse misbehaves, the demo has nothing |
| Be explicit about what's unverified | Credibility; the reviewer will ask | Imply the UI was seen: a false sentence in a demo is a bug |

### Day 4: how to verify

Rehearse [WALKTHROUGH.md](WALKTHROUGH.md) end to end using [RUN-ON-MAC.md](RUN-ON-MAC.md) or [RUN-ON-WINDOWS.md](RUN-ON-WINDOWS.md). Checks that must pass before you present:

- The agent's `startup` line shows `"tracing": true`.
- `log_trail.py <your id> …` prints lines from all three services.
- Langfuse's Tracing page finds a trace by your 32-hex id, with `chat` → `graph` → nodes.
- The root span's output has `decisions` and `tool_calls` with a `reason`.
- A message with a made-up `example.com` address shows `[EMAIL]`, never the address.

### Day 4: pitfalls

- **Presenting with stale processes.** Stop everything and start fresh before the talk, and check each port's owner.
- **A non-hex demo id.** The logs work; the trace search doesn't find it by that id.
- **Showing `.env` or `app.env` on screen.** They hold every secret. Read the login password before you share your screen.
- **Not flushing.** If you stop the agent right after the request, give it a clean Ctrl + C (the lifespan flushes). Killing it hard can lose the last trace.

### Day 4: try it yourself

1. Find an *ambiguous* message that makes the agent call `ask_clarifying_question`. Show its trail and its decision record (`decisions == ["clarify"]`).
2. Write a fourth retro item from your own run: something you'd have struggled to debug without the trail.
3. Stop the search service and send a request. What does the trail show (`tool_call outcome=error error=…`)? What does the trace's root output say?

### Day 4: check your understanding

1. Why is a tool-calling request a better walkthrough choice than "hello"?
2. Which parts of the walkthrough can you show without Docker?
3. What's the one-sentence answer to "how do you know the trace shape is right if you never saw the UI?"

<details><summary>Answers</summary>

1. It exercises the things Phase 4 is about: a model decision, a reason, a tool call across three services, and a decision record. "hello" is one node and one generation.
2. The whole log trail: start the services, send the request, run `log_trail.py`. Plus the tests that assert the trace shape.
3. The tests run the real app with the real Langfuse SDK and capture its spans with OpenTelemetry's in-memory exporter, then assert names, trace id, decisions with reasons, and masking. Only the server receiving them is unverified.

</details>

---

## Definition of Done: evidence

| PDF Definition of Done | Status | Evidence |
|---|---|---|
| A local Langfuse instance traces real requests across the full system | ⏳ **built, not run** | [docker-compose.yml](../../infra/langfuse/docker-compose.yml) and [make_env.py](../../infra/langfuse/make_env.py) (tested: [test_make_env.py](../../trailmate-observability/tests/test_make_env.py)). Instrumentation in the agent and the Phase 1 workflow, tested with an in-memory exporter. **Docker isn't installed on the build machine, so the stack and UI were never started.** Search and the embedder log but don't trace. |
| Tool-calling decisions are visible and reconstructable from traces alone | ✅ in tests · ⏳ in the UI | `decision_record` on the root span; `test_a_trace_shows_what_the_agent_decided_and_why` asserts tool, query, reason and answer on the root, for `/chat` and `/chat/stream` |
| Structured logs are correlated by request ID | ✅ **live** | `log_trail.py` output above: 13 lines, three services, one id. Tests: 9 in `trailmate-observability`, plus the agent's log test |
| A live walkthrough demonstrates full traceability of one real request end to end | ✅ script · ✅ logs rehearsed · ⏳ trace part | [WALKTHROUGH.md](WALKTHROUGH.md), [RETRO.md](RETRO.md) |

**Test counts on 2026-11-29:** observability 9, agent 20, Phase 1 workflow 223 passed + 4 skipped (live proxy tests), search 14, embedder 12.

**To close the ⏳ items yourself:** install Docker, then follow [RUN-ON-MAC.md](RUN-ON-MAC.md) (or [RUN-ON-WINDOWS.md](RUN-ON-WINDOWS.md)) from "Generate the Langfuse secrets" to "Find the trace". The server must be Langfuse v4, at least 4.59.0 (the default tag `4` gives you the latest v4); SDK v5 doesn't support older servers.

---

## Appendix

### Cheat sheet

| Task | Command (from the repo root unless noted) |
|---|---|
| Generate Langfuse secrets (once) | `uv run --no-project python infra/langfuse/make_env.py` |
| Start / stop Langfuse | `docker compose -f infra/langfuse/docker-compose.yml --env-file infra/langfuse/.env up -d` · `… down` (`down -v` also deletes trace data) |
| Load the tracing variables (macOS) | `set -a; source infra/langfuse/app.env; set +a` |
| Load them (Windows) | ``Get-Content infra\langfuse\app.env \| ForEach-Object { $n, $v = $_ -split '=', 2; Set-Item "env:$n" $v }`` |
| Readable console logs | `LOG_JSON=false` (embedder: `EMBEDDER_LOG_JSON=false`) |
| One request's log trail | `cd trailmate-observability && uv run python scripts/log_trail.py <id> ../logs/*.log` |
| A fresh 32-hex id | `uv run python -c "import uuid; print(uuid.uuid4().hex)"` |
| Tests | `uv run pytest -q` in each service folder |
| Run everything | [RUN-ON-MAC.md](RUN-ON-MAC.md) · [RUN-ON-WINDOWS.md](RUN-ON-WINDOWS.md) · [RUN-PHASES-2-4.md](../RUN-PHASES-2-4.md) |
| Design | [Phase 4 design spec](../superpowers/specs/2026-11-29-phase-4-observability-design.md) |

### What changed in the Phase 1 service

[changes/phase-1-instrumentation.diff](changes/phase-1-instrumentation.diff) is the exact Phase 4 change to `trailmate-workflow`, and it's the best single file to study:

| File | Change |
|---|---|
| `pyproject.toml` | Adds `trailmate-observability` as a dependency, from `../trailmate-observability` (editable) |
| `api.py` | `configure_logging` replaces `basicConfig`; `RequestIdMiddleware`; `tracing=` parameter; both endpoints inside `tracer.request(...)`; `tracer.shutdown()` in the lifespan |
| `streaming.py` | `chat_events` takes `config` and `on_done` |
| `config.py` | `log_json: bool = True` |
| `guardrails/trace_mask.py` | New: the mask, reused by the agent |
| `tests/test_tracing.py` | New: nodes as spans, trace id = request id, no PII or canary |
| `README.md` | How to turn tracing on |

From the repo root, `patch -p1 -R --dry-run < docs/phase-4/changes/phase-1-instrumentation.diff` shows it would cleanly undo Phase 4 on a *copy* of the workflow, the same way Phase 1's [rewind instructions](../phase-1/BUILD-GUIDE.md#rewind-to-any-day) work.

### Mastery drill: questions to answer without notes

1. Draw the agent's trace tree for a search request, and say which observations are spans and which are generations.
2. Follow one request id from the HTTP header to the embedder's `rerank` line. Name every function and context variable it passes through.
3. A colleague adds `log.info("search", query=body.query)`. What do you say, and what do you suggest instead?
4. Explain why the mask must be given at client construction, and what symptom you'd see otherwise.
5. A trace exists, but its node spans are missing. List three causes.
6. Why does the workflow use the request id as the session id, while the agent uses the thread id?
7. What would it take to trace search and the embedder too, so their spans appear under the agent's `tools` span? (Hint: W3C `traceparent` and OTel context propagation.)
8. Someone sends `X-Request-ID: 12345`. What id does each service log, and what is the trace id?
9. Your trail shows `tool_call outcome=searched` but no `search` line. What's going on?
10. What would you alert on, using only the `chat` log line?
