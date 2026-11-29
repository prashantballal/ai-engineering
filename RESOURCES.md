# Learning resources

A curated, link-checked list for mastering everything the AI Engineer program uses. Phases 1–4 are covered; later phases add to the same topic sections.

> **Every link below was opened and checked.** Phase 1 links on 2026-11-18; the Phase 2–4 additions on 2026-11-29. YouTube links come from the video pages themselves (title, channel, and upload date confirmed), never from guessed IDs.

## How to use this list

- **Entry format:** `Title — type · level — why it matters for this build`.
  - Types: *official docs*, *course*, *video*, *article*, *repo*, *spec*.
  - Levels: *beginner → intermediate → advanced*.
- **⭐ = start here.** If you only have an hour for a topic, do the starred items.
- **⚠️ = outdated or a known pitfall.** Still useful, but read the note first.
- **Suggested routine for each training day:**
  1. Before you build, do the ⭐ items for that day in your phase's study path ([Phase 1](#phase-1-study-path), [2](#phase-2-study-path), [3](#phase-3-study-path), [4](#phase-4-study-path)).
  2. Build. Read the matching section of that phase's guide or notes (Phase 1: [build guide](docs/phase-1/BUILD-GUIDE.md); Phase 2: [retrieval notes](docs/phase-2/RETRIEVAL_NOTES.md) and [Python vs Java](docs/phase-2/PYTHON_VS_JAVA.md); Phase 3: [walkthrough](docs/phase-3/WALKTHROUGH.md); Phase 4: [build guide](docs/phase-4/BUILD-GUIDE.md)).
  3. After you build, go through the rest of the topic section to go deeper.
  4. Answer the guide's "Check your understanding" questions without looking.
- **Docs that moved** (older tutorials still point at the old URLs):
  - LangGraph docs moved from `langchain-ai.github.io/langgraph` to **docs.langchain.com**.
  - LangChain concept pages moved to **reference.langchain.com**.
  - Anthropic's agents article moved from /engineering to **/research**.
  - The OpenAI Cookbook moved to **developers.openai.com**.
  - Presidio moved to **data-privacy-stack**.
  - NeMo Guardrails moved to **NVIDIA-NeMo/Guardrails**.
  - Starlette's docs moved from `starlette.io` to **starlette.dev**.
  - Anthropic's other engineering posts (contextual retrieval, writing tools, context engineering) also redirect to **/research**.
  - The cross-encoder `ms-marco-MiniLM-L-6-v2` is now named **`ms-marco-MiniLM-L6-v2`** on Hugging Face (the old name redirects).
  - Langfuse's LangGraph cookbook moved to **/integrations/frameworks/langgraph**.
  - Chroma's research pages moved to **trychroma.com/research**.

## Phase 1 study path

| Day | Theme | Read / watch first (⭐) | Then go deeper |
|---|---|---|---|
| 1 | Orchestration skeleton | [Building effective AI agents](https://www.anthropic.com/research/building-effective-agents) · [LangGraph quickstart](https://docs.langchain.com/oss/python/langgraph/quickstart) · [Graph API overview](https://docs.langchain.com/oss/python/langgraph/graph-api) · [uv: working on projects](https://docs.astral.sh/uv/guides/projects/) · [FastAPI lifespan events](https://fastapi.tiangolo.com/advanced/events/) | [Workflows vs agents](#workflows-vs-agents), [uv](#uv), [LangGraph](#langgraph) state and reducers, [FastAPI](#fastapi) dependencies and async tests |
| 2 | Deterministic routing | [Workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents) (the *routing* pattern) · [Sequences, branches, loops](https://docs.langchain.com/oss/python/langgraph/graph-api-control-flow) · [pytest parametrize](https://docs.pytest.org/en/stable/how-to/parametrize.html) | [Factor 8: own your control flow](https://github.com/humanlayer/12-factor-agents/blob/main/content/factor-08-own-your-control-flow.md), [Visualize your graph](https://docs.langchain.com/oss/python/langgraph/graph-api-visualize) |
| 3 | Bringing in a real model | [Ollama quickstart](https://docs.ollama.com/quickstart) · [LiteLLM CLI quick start](https://docs.litellm.ai/docs/proxy/quick_start) · [LiteLLM YAML config](https://docs.litellm.ai/docs/proxy/configs) · [LiteLLM + Ollama](https://docs.litellm.ai/docs/providers/ollama) · [LangChain models](https://docs.langchain.com/oss/python/langchain/models) | [Ollama](#ollama) FAQ (keep_alive, memory), [LiteLLM](#litellm) fallbacks and timeouts, [LangChain core](#langchain-core) ChatOpenAI |
| 4 | Streaming | [MDN: Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events) · [LangGraph streaming](https://docs.langchain.com/oss/python/langgraph/streaming) · [sse-starlette README](https://github.com/sysid/sse-starlette) | [Server-Sent Events](#server-sent-events) spec and clients, [FastAPI SSE](https://fastapi.tiangolo.com/tutorial/server-sent-events/), the [ASGITransport pitfall](https://github.com/encode/httpx/issues/2186) |
| 5 | Guardrails and wrap-up | [OWASP Top 10 for LLM apps](https://genai.owasp.org/llm-top-10/) · [Prompt injection explained](https://simonwillison.net/2023/May/2/prompt-injection-explained/) · [LangChain guardrails](https://docs.langchain.com/oss/python/langchain/guardrails) | [Guardrails](#guardrails): streaming vs moderation, Presidio, frameworks |

## Phase 2 study path

*Applied vector search: an embedder, a pgvector search service, your own chunking, then the same service again in Spring Boot.*

**Start here (⭐, about 2 h)**
1. [sentence-transformers quickstart](https://sbert.net/docs/quickstart.html) — `encode`, `similarity` and `CrossEncoder` in one page; the whole embedder in miniature.
2. [pgvector README](https://github.com/pgvector/pgvector) — the `<=>` cosine operator, HNSW with `vector_cosine_ops`, `hnsw.ef_search`.
3. [Rerankers and two-stage retrieval (Pinecone)](https://www.pinecone.io/learn/series/rag/rerankers/) — why the search service fetches candidates by vector, then reorders them with a cross-encoder.
4. [Chunking strategies for LLM applications (Pinecone)](https://www.pinecone.io/learn/chunking-strategies/) — the menu of splitting choices before you design your own.
5. [Accessing data with JPA (Spring guide)](https://spring.io/guides/gs/accessing-data-jpa/) — the entity / repository / controller shape that Day 5 practises.

| Day | Theme | Read / watch first (⭐) | Then go deeper |
|---|---|---|---|
| 1 | Embedding service | [sentence-transformers quickstart](https://sbert.net/docs/quickstart.html) · [all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | [Embeddings and reranking](#embeddings-and-reranking): pretrained models, semantic search |
| 2 | Vector search service | [pgvector README](https://github.com/pgvector/pgvector) · [pgvector-python](https://github.com/pgvector/pgvector-python) · [psycopg: passing parameters](https://www.psycopg.org/psycopg3/docs/basic/params.html) | [pgvector and PostgreSQL](#pgvector-and-postgresql): pools, HNSW internals, `EXPLAIN` |
| 3 | Ingestion and chunking | [Chunking strategies (Pinecone)](https://www.pinecone.io/learn/chunking-strategies/) · [Evaluating chunking (Chroma)](https://www.trychroma.com/research/evaluating-chunking) | [Chunking and retrieval evaluation](#chunking-and-retrieval-evaluation), [contextual retrieval](https://www.anthropic.com/research/contextual-retrieval) |
| 4 | Retrieval tuning and validation | [Rerankers and two-stage retrieval](https://www.pinecone.io/learn/series/rag/rerankers/) · [Retrieve and re-rank (SBERT)](https://sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html) · [Precision and recall at K](https://www.evidentlyai.com/ranking-metrics/precision-recall-at-k) | [Offline retrieval metrics](https://www.pinecone.io/learn/offline-evaluation/), the [retrieval notes](docs/phase-2/RETRIEVAL_NOTES.md) |
| 5 | Java fundamentals (guided) | [Building an application with Spring Boot](https://spring.io/guides/gs/spring-boot/) · [Building a RESTful web service](https://spring.io/guides/gs/rest-service/) · [Accessing data with JPA](https://spring.io/guides/gs/accessing-data-jpa/) | [Spring Boot and Java](#spring-boot-and-java): Gradle, Spring Boot SQL docs |
| 6 | Java search service (guided) | [Spring Data JPA: query methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html) (native queries) · [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html) | [Python vs Java notes](docs/phase-2/PYTHON_VS_JAVA.md), [Docker Compose](#docker-compose) |

## Phase 3 study path

*Agentic systems design: the model, not a rule, decides whether to search, ask, or answer.*

**Start here (⭐, about 2 h)**
1. [Building effective AI agents](https://www.anthropic.com/research/building-effective-agents) — reread it: Phase 3 moves TrailMate from the "routing workflow" to the "agent" end of the spectrum.
2. [LangChain models: tool calling](https://docs.langchain.com/oss/python/langchain/models) — `bind_tools` and `AIMessage.tool_calls`, the two halves of every tool loop.
3. [Build a custom RAG agent with LangGraph](https://docs.langchain.com/oss/python/langgraph/agentic-rag) — a hand-built graph where the model decides whether to call a retrieval tool. Closest official example to `trailmate-agent`.
4. [Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents) — tool names, descriptions and return shapes that help the model choose well.
5. [Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling) — what the local model actually sees and returns.

| Day | Theme | Read / watch first (⭐) | Then go deeper |
|---|---|---|---|
| 1 | From workflow to agent | [Building effective AI agents](https://www.anthropic.com/research/building-effective-agents) · [LangChain models](https://docs.langchain.com/oss/python/langchain/models) (tool calling) | [Agents and tool calling](#agents-and-tool-calling), [Factor 4: tools are structured outputs](https://github.com/humanlayer/12-factor-agents/blob/main/content/factor-04-tools-are-structured-outputs.md) |
| 2 | Real tool use | [Custom RAG agent with LangGraph](https://docs.langchain.com/oss/python/langgraph/agentic-rag) · [Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling) · [Writing tools for agents](https://www.anthropic.com/research/writing-tools-for-agents) | [Function calling (OpenAI guide)](https://developers.openai.com/api/docs/guides/function-calling) for the schema format, [LiteLLM function calling](https://docs.litellm.ai/docs/completion/function_call) |
| 3 | Handling ambiguity | [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence) (checkpointers, `thread_id`) · [Memory](https://docs.langchain.com/oss/python/langgraph/add-memory) | [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [context engineering](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) |
| 4 | Basic chat UI | [Using the Fetch API (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch) (streaming the body) · [Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events) | [Server-Sent Events](#server-sent-events): `fetch` + `TextDecoderStream`, [AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController) |
| 5 | Wrap-up and demo | [Phase 3 walkthrough](docs/phase-3/WALKTHROUGH.md) · [Building more effective AI agents (video)](https://www.youtube.com/watch?v=uhJJgc-0iTQ) | [Videos](#videos): agents and tool calling |

## Phase 4 study path

*Observability: one request, followed end to end through traces and correlated logs.*

**Start here (⭐, about 2 h)**
1. [OpenTelemetry: traces](https://opentelemetry.io/docs/concepts/signals/traces/) — spans, span context, attributes: the vocabulary Langfuse is built on.
2. [Langfuse self-hosting with Docker Compose](https://langfuse.com/self-hosting/deployment/docker-compose) — the local stack the phase runs.
3. [Langfuse LangChain / LangGraph integration](https://langfuse.com/integrations/frameworks/langchain) — `CallbackHandler` turns each graph node into a span.
4. [structlog: context variables](https://www.structlog.org/en/stable/contextvars.html) — `bind_contextvars` is how every log line gets the request id.
5. [Starlette middleware](https://starlette.dev/middleware/) — read the *Pure ASGI middleware* section; it is how the request id is set once per request.

| Day | Theme | Read / watch first (⭐) | Then go deeper |
|---|---|---|---|
| 1 | Local observability stack | [Langfuse Docker Compose](https://langfuse.com/self-hosting/deployment/docker-compose) · [LangChain integration](https://langfuse.com/integrations/frameworks/langchain) · [OTel traces](https://opentelemetry.io/docs/concepts/signals/traces/) | [Langfuse](#langfuse): SDK overview, data model, ⚠️ server vs SDK versions |
| 2 | Tracing decisions, not just steps | [Observation types](https://langfuse.com/docs/observability/features/observation-types) (span vs generation vs tool) · [Masking](https://langfuse.com/docs/observability/features/masking) | [Sessions](https://langfuse.com/docs/observability/features/sessions), [trace IDs](https://langfuse.com/docs/observability/features/trace-ids-and-distributed-tracing) |
| 3 | Structured logging and correlation | [structlog contextvars](https://www.structlog.org/en/stable/contextvars.html) · [structlog + standard library](https://www.structlog.org/en/stable/standard-library.html) · [Starlette pure ASGI middleware](https://starlette.dev/middleware/) | [Structured logging and request IDs](#structured-logging-and-request-ids), [W3C Trace Context](https://www.w3.org/TR/trace-context/) |
| 4 | Wrap-up | [Phase 4 walkthrough](docs/phase-4/WALKTHROUGH.md) · [Langfuse walkthrough (video)](https://www.youtube.com/watch?v=THfB4p2xCFY) | [Your AI product needs evals](https://hamel.dev/blog/posts/evals/): what to do with all these traces next |

## Workflows vs agents

*Why Phase 1 deliberately keeps the model **out** of control flow.*

- ⭐ [Building effective AI agents](https://www.anthropic.com/research/building-effective-agents) — article · beginner — The workflows vs agents distinction. TrailMate's rule-based router is its "routing" workflow, with the classifier written as plain code.
- ⭐ [Workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents) — official docs · beginner/intermediate — Every pattern as a LangGraph `StateGraph`. Its routing example uses an LLM to pick the route; Phase 1 replaces that with a plain Python function.
- [12-Factor Agents](https://github.com/humanlayer/12-factor-agents) — repo · intermediate — Principles for production LLM software.
- [Factor 8: Own your control flow](https://github.com/humanlayer/12-factor-agents/blob/main/content/factor-08-own-your-control-flow.md) — article · intermediate — The case for keeping the loop in your own code. This is Phase 1's thesis.
- [How to think about agent frameworks](https://www.langchain.com/blog/how-to-think-about-agent-frameworks) — article · intermediate — Harrison Chase (Apr 2025) on why low-level control and "workflows first" matter.
- [Anthropic agent pattern notebooks](https://github.com/anthropics/claude-cookbooks/tree/main/patterns/agents) — repo · intermediate — The same patterns with no framework at all. Good for seeing what LangGraph adds.
- [Agents (Chip Huyen)](https://huyenchip.com/2025/01/07/agents.html) — article · intermediate — Optional deep dive (Jan 2025).
- *Phase 3 turns this around: the model now owns the routing decision. See [Agents and tool calling](#agents-and-tool-calling).*

## uv

- ⭐ [Working on projects](https://docs.astral.sh/uv/guides/projects/) — official docs · beginner — `uv init`, `uv.lock`, `.python-version`, `uv run`.
- ⭐ [Managing dependencies](https://docs.astral.sh/uv/concepts/projects/dependencies/) — official docs · intermediate — `uv add`, `--dev`, `[dependency-groups]`.
- [Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/) — official docs · intermediate — `--locked` / `--frozen` for CI.
- [Running commands](https://docs.astral.sh/uv/concepts/projects/run/) — official docs · beginner — What `uv run` does before running your command.
- [Python versions](https://docs.astral.sh/uv/concepts/python-versions/) and [Installing Python](https://docs.astral.sh/uv/guides/install-python/) — official docs · intermediate — `uv python pin`.
- [Using tools](https://docs.astral.sh/uv/guides/tools/) — official docs · beginner — `uvx` / `uv tool install`. This is how the LiteLLM proxy runs without touching the service's dependencies.
- [Using uv with FastAPI](https://docs.astral.sh/uv/guides/integration/fastapi/) — official docs · beginner.
- [PEP 735: Dependency Groups](https://peps.python.org/pep-0735/) — spec · intermediate — The standard behind `[dependency-groups]`.
- [uv: an in-depth guide (SaaS Pegasus)](https://www.saaspegasus.com/guides/uv-deep-dive/) — article · beginner — ⚠️ Written before uv 0.13 (Dec 2024 / Jan 2025); check flags against the docs.

## LangGraph

*Current: langgraph 1.2.22. Code written for 0.x often still runs, but `MessageGraph` and `create_react_agent` are deprecated.*

**Core docs**
- ⭐ [Quickstart](https://docs.langchain.com/oss/python/langgraph/quickstart) — official docs · beginner.
- ⭐ [Graph API overview](https://docs.langchain.com/oss/python/langgraph/graph-api) — official docs · beginner/intermediate — `StateGraph`, state schemas, **reducers** (`Annotated[..., operator.add]`), START/END, conditional edges, `Send`, `Command`, compile, recursion limit. It recommends TypedDict or dataclass state over Pydantic for speed.
- [Thinking in the Graph API](https://docs.langchain.com/oss/python/langgraph/thinking-in-graph-api) — official docs · beginner — How to break a problem into nodes.
- [Define and update state](https://docs.langchain.com/oss/python/langgraph/graph-api-state) — official docs · intermediate.
- [Build sequences, branches, and loops](https://docs.langchain.com/oss/python/langgraph/graph-api-control-flow) — official docs · intermediate — Routers typed with `Literal`, plus async. **This is Day 2.**
- [Use Send and Command](https://docs.langchain.com/oss/python/langgraph/graph-api-send-command) — official docs · intermediate.
- [Configure nodes](https://docs.langchain.com/oss/python/langgraph/graph-api-nodes) — official docs · intermediate — Retries, per-node timeouts, error handlers, caching.
- [Visualize your graph](https://docs.langchain.com/oss/python/langgraph/graph-api-visualize) — official docs · beginner — `draw_mermaid()`. ⚠️ `draw_mermaid_png()` calls the external mermaid.ink API by default.
- ⭐ [Streaming](https://docs.langchain.com/oss/python/langgraph/streaming) — official docs · intermediate — Modes `values` / `updates` / `messages` / `custom` / `checkpoints` / `tasks` / `debug`, several at once, `version="v2"`. **This is Day 4.**
- [Event streaming](https://docs.langchain.com/oss/python/langgraph/event-streaming) — official docs · advanced — The newer `astream_events(..., version="v3")` (1.2+, still marked experimental).
- [Test](https://docs.langchain.com/oss/python/langgraph/test) — official docs · intermediate — Testing graphs and single nodes.

**Agents, persistence and memory (Phase 3)**
- ⭐ [Build a custom RAG agent with LangGraph](https://docs.langchain.com/oss/python/langgraph/agentic-rag) — official docs · intermediate — The model decides whether to call `retriever_tool`; a `ToolNode` runs it and conditional edges route on `tool_calls`. Same shape as `trailmate-agent`'s agent → tools → agent loop.
- [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence) — official docs · intermediate — Checkpointers and `thread_id`: how a clarifying question and its answer land in the same conversation. `InMemorySaver` is lost on restart; `PostgresSaver` is the production option.
- [Memory](https://docs.langchain.com/oss/python/langgraph/add-memory) — official docs · intermediate — Short-term memory through a checkpointer, plus `trim_messages` to keep long chats inside a small model's context.
- [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) — official docs · intermediate — `interrupt()` and `Command(resume=...)`: the graph-native alternative to "ask a clarifying question and end the turn".
- [Agents (`create_agent`)](https://docs.langchain.com/oss/python/langchain/agents) — official docs · intermediate — The prebuilt "model calls tools in a loop" harness. Worth knowing so you can say why Phase 3 builds its loop by hand instead.

**Tooling (optional)**
- [LangSmith Studio](https://docs.langchain.com/oss/python/langgraph/studio) — official docs · intermediate — A visual graph debugger.
- [Run a local server](https://docs.langchain.com/oss/python/langgraph/local-server) — official docs · intermediate — `langgraph dev`; needs `langgraph-cli[inmem]` and a free LangSmith key.
- [Trace LangGraph agents](https://docs.langchain.com/langsmith/trace-with-langgraph) — official docs · intermediate — ⚠️ Tracing sends your prompts to LangSmith's cloud.

**Release notes, for spotting outdated tutorials**
- [What's new in v1](https://docs.langchain.com/oss/python/releases/langgraph-v1) · [Migration guide](https://docs.langchain.com/oss/python/migrate/langgraph-v1) · [Changelog](https://docs.langchain.com/oss/python/releases/changelog) — official docs · intermediate.

**Courses**
- ⭐ [Introduction to LangGraph (LangChain Academy)](https://academy.langchain.com/courses/intro-to-langgraph) — course · beginner→intermediate — Free, 55 lessons, about 6 h.
  - The videos predate 1.0, but the [notebooks](https://github.com/langchain-ai/langchain-academy) were updated to langchain-core 1.2+ in 2026.
  - Module 3 (streaming) still applies.
- [LangGraph Essentials (Python)](https://academy.langchain.com/courses/langgraph-essentials-python) — course · beginner — The newer ~1 h course.
- [Ambient Agents with LangGraph](https://academy.langchain.com/courses/ambient-agents) — course · advanced — For later phases.
- ⚠️ [AI Agents in LangGraph (DeepLearning.AI)](https://www.deeplearning.ai/courses/ai-agents-in-langgraph) — course · intermediate — 2024, pre-1.0.

## LangChain core

*Current: langchain-core 1.8.3, langchain-openai 1.8.2. Phase 1 uses messages, chat models and `ChatOpenAI` pointed at the LiteLLM proxy.*

- ⭐ [Messages](https://docs.langchain.com/oss/python/langchain/messages) — official docs · beginner — `SystemMessage` / `HumanMessage` / `AIMessage`, and **`AIMessageChunk` `+` aggregation**, which the reply nodes use to rebuild the full streamed message.
- ⭐ [Models](https://docs.langchain.com/oss/python/langchain/models) — official docs · beginner/intermediate — invoke / stream / batch, "base URL and proxy settings".
- [ChatOpenAI integration](https://docs.langchain.com/oss/python/integrations/chat/openai) — official docs · intermediate.
  - ⚠️ Non-standard proxy fields such as `reasoning_content` are dropped. That's one reason Phase 1 uses non-thinking models.
  - The `base_url` argument wins over env vars.
- [Streaming](https://docs.langchain.com/oss/python/langchain/streaming) and [event streaming](https://docs.langchain.com/oss/python/langchain/event-streaming) — official docs · intermediate.
- API reference (the v1 docs dropped the conceptual Runnable pages, so these are the source now) · intermediate/advanced:
  - [Runnable](https://reference.langchain.com/python/langchain-core/runnables/base/Runnable)
  - [astream_events](https://reference.langchain.com/python/langchain-core/runnables/base/Runnable/astream_events)
  - [Callbacks](https://reference.langchain.com/python/langchain-core/callbacks)
- [LiteLLM: calling the proxy from the OpenAI SDK and LangChain](https://docs.litellm.ai/docs/proxy/user_keys) — official docs · beginner.
- [ChatLiteLLM integration](https://docs.langchain.com/oss/python/integrations/chat/litellm) — official docs · intermediate — An alternative that calls LiteLLM as a library, with no proxy.
- [LangChain Essentials (Python)](https://academy.langchain.com/courses/langchain-essentials-python) — course · beginner — Free; built around `create_agent` (later phases).

**Tool calling (Phase 3)**
- ⭐ [Models: tool calling](https://docs.langchain.com/oss/python/langchain/models) — official docs · beginner/intermediate — `model.bind_tools([...])`, then read `response.tool_calls`. The examples bind `@tool` functions.
- [`bind_tools` reference](https://reference.langchain.com/python/langchain-core/language_models/chat_models/BaseChatModel/bind_tools) — reference · intermediate — Accepts dicts, types, callables or `BaseTool`s; a plain dict is how you pass a tool as an OpenAI-format schema (see the [function calling guide](#agents-and-tool-calling) for that format).
- [Tools](https://docs.langchain.com/oss/python/langchain/tools) — official docs · beginner — `@tool` and `args_schema` (Pydantic or JSON Schema).
- [Structured output](https://docs.langchain.com/oss/python/langchain/structured-output) — official docs · intermediate — `response_format` with Pydantic, and the tool vs provider strategies. Useful when the agent must return a decision, not prose.
- [Functions, Tools and Agents with LangChain (DeepLearning.AI)](https://www.deeplearning.ai/courses/functions-tools-agents-langchain) — course · intermediate — Harrison Chase; updated Oct 2025, free during the beta.

## FastAPI

*Current: fastapi 0.164.0.*

- ⭐ [Server-Sent Events](https://fastapi.tiangolo.com/tutorial/server-sent-events/) and [SSE reference](https://fastapi.tiangolo.com/reference/sse/) — official docs · intermediate.
  - **FastAPI has had native SSE since 0.135.0 (Mar 2026)**: `from fastapi.sse import EventSourceResponse`.
  - It includes 15 s pings and POST support.
  - Phase 1 uses **sse-starlette** because the program specifies it; knowing both is a plus.
- [Stream data](https://fastapi.tiangolo.com/advanced/stream-data/) and [Custom response](https://fastapi.tiangolo.com/advanced/custom-response/) — official docs · intermediate — `StreamingResponse`.
- [Concurrency and async / await](https://fastapi.tiangolo.com/async/) — official docs · beginner.
- ⭐ [Lifespan events](https://fastapi.tiangolo.com/advanced/events/) — official docs · intermediate — The graph is compiled once here.
- [Dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/) and [Dependencies with yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/) — official docs · beginner.
- [Settings and environment variables](https://fastapi.tiangolo.com/advanced/settings/) and [pydantic-settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/) — official docs · beginner.
- ⭐ [Async tests](https://fastapi.tiangolo.com/advanced/async-tests/) — official docs · intermediate — `AsyncClient` + `ASGITransport`.
  - ⚠️ The lifespan is **not** run this way; see [asgi-lifespan](https://github.com/florimondmanca/asgi-lifespan).
  - Phase 1 overrides the graph dependency instead.
- [Testing dependencies with overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/) and [Testing events](https://fastapi.tiangolo.com/advanced/testing-events/) — official docs · intermediate.
- [HTTPX transports](https://www.python-httpx.org/advanced/transports/) and [HTTPX async](https://www.python-httpx.org/async/) — official docs · intermediate.
- ⚠️ [Pitfall: ASGITransport does not stream responses](https://github.com/encode/httpx/issues/2186) — issue · intermediate.
  - Test clients get the whole body at once, so endless SSE streams hang in tests. See also [this discussion](https://github.com/encode/httpx/discussions/1787).
  - Phase 1's streams always end, so its tests are safe.
- [Request body](https://fastapi.tiangolo.com/tutorial/body/) — official docs · beginner — Pydantic request models: the `/embed` and `/search` contracts in Phase 2.
- [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) — official docs · beginner — `@app.middleware("http")` with `call_next`. Fine for a header, but Phase 4's request-id middleware is pure ASGI; see [Structured logging and request IDs](#structured-logging-and-request-ids).

## Server-Sent Events

- ⭐ [Using server-sent events (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events) — official docs · beginner — The `event:` / `data:` / `id:` / `retry:` fields, comments, and reconnection.
- [WHATWG HTML standard: server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html) — spec · advanced — Read [parsing an event stream](https://html.spec.whatwg.org/multipage/server-sent-events.html#parsing-an-event-stream) and the [authoring notes](https://html.spec.whatwg.org/multipage/server-sent-events.html#authoring-notes) (keep-alive comments). The terminal client's parser follows these rules.
- [EventSource (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/EventSource) — official docs · beginner — ⚠️ GET only, no custom headers. That's why POST chat clients use `fetch` instead.
- ⭐ [sse-starlette](https://github.com/sysid/sse-starlette) — repo · intermediate — `EventSourceResponse`, the 15 s ping default, disconnect handling, nginx buffering, and testing notes. [Releases](https://github.com/sysid/sse-starlette/releases).
- [httpx-sse](https://github.com/florimondmanca/httpx-sse) — repo · intermediate — `aconnect_sse`. ⚠️ [Issue #4](https://github.com/florimondmanca/httpx-sse/issues/4): an infinite generator over `ASGITransport` yields nothing.
- [Using readable streams (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/Streams_API/Using_readable_streams) and [TextDecoderStream](https://developer.mozilla.org/en-US/docs/Web/API/TextDecoderStream) — official docs · intermediate — For a POST + streaming browser client.
  - Ready-made parsers: [fetch-event-source](https://github.com/Azure/fetch-event-source), [eventsource-parser](https://github.com/rexxars/eventsource-parser).
- ⭐ [Using the Fetch API (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch) — official docs · beginner — Phase 3's chat UI. Read "Streaming the response body" and the line-by-line example with `TextDecoderStream`.
- [AbortController (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/AbortController) — official docs · beginner — Cancel an in-flight streaming `fetch` (a "stop" button). Examples are on the linked AbortSignal page.
- [curl manpage: `-N` / `--no-buffer`](https://curl.se/docs/manpage.html#-N) — official docs · beginner — Why `curl -N` is needed to watch a stream live.
- [SSE vs WebSockets (freeCodeCamp)](https://www.freecodecamp.org/news/server-sent-events-vs-websockets/) and [WebSockets vs SSE vs polling vs WebRTC (RxDB)](https://rxdb.info/articles/websockets-sse-polling-webrtc-webtransport.html) — articles · beginner.
- [Stream updates with server-sent events (web.dev)](https://web.dev/articles/eventsource-basics) — article · beginner — From 2010, but the protocol hasn't changed.

## Ollama

*Current: Ollama v0.40.16.*

- ⭐ [Quickstart](https://docs.ollama.com/quickstart) and [macOS](https://docs.ollama.com/macos) — official docs · beginner.
- ⭐ [OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility) — official docs · beginner — What LiteLLM and every OpenAI-style client rely on.
- API reference · intermediate: [Introduction](https://docs.ollama.com/api/introduction) · [Chat](https://docs.ollama.com/api/chat) · [Streaming](https://docs.ollama.com/api/streaming) · [ps](https://docs.ollama.com/api/ps).
- ⭐ [FAQ](https://docs.ollama.com/faq) — official docs · intermediate.
  - `keep_alive` defaults to 5 minutes; this is the cause of cold starts.
  - Defaults: `OLLAMA_MAX_LOADED_MODELS` 3, `OLLAMA_NUM_PARALLEL` 1.
  - Covers memory use and setting env vars on macOS with `launchctl setenv`.
- ⭐ [Tool calling](https://docs.ollama.com/capabilities/tool-calling) — official docs · intermediate — Single, parallel and multi-turn tool calls, including streaming with tools (Phase 3). The [OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility) page lists `tools` as supported on `/v1/chat/completions`.
- [Thinking](https://docs.ollama.com/capabilities/thinking) — official docs · intermediate — Which models "think" by default and how to switch it off.
- [Context length](https://docs.ollama.com/context-length) — official docs · intermediate.
- [Model library](https://ollama.com/library) and [thinking models](https://ollama.com/search?c=thinking) — official · beginner — Tag pages list sizes.
- [MLX on Apple Silicon](https://ollama.com/blog/mlx) and [MLX performance](https://ollama.com/blog/mlx-performance) — official blog · intermediate — The `-mlx` model tags are larger than the default tags.
- Repos: [ollama/ollama](https://github.com/ollama/ollama) · [ollama-python](https://github.com/ollama/ollama-python).

## LiteLLM

*Current: litellm 1.110.0 (LTS line 1.108.11). Supports Python 3.14 since 1.93/1.94.*

- ⭐ [CLI quick start](https://docs.litellm.ai/docs/proxy/quick_start) — official docs · beginner — Runs the proxy on port 4000 with no Docker.
- ⭐ [YAML configuration](https://docs.litellm.ai/docs/proxy/configs) — official docs · intermediate — `model_list`, `model_name` as an alias (**our tiers `fast` / `smart`**), `os.environ/VAR`, `general_settings.master_key`.
- ⭐ [Ollama provider](https://docs.litellm.ai/docs/providers/ollama) — official docs · beginner — ⚠️ Use the `ollama_chat/` prefix (calls `/api/chat`), not `ollama/` (calls `/api/generate`). `keep_alive` goes in `litellm_params`.
- [Fallbacks and reliability](https://docs.litellm.ai/docs/proxy/reliability) — official docs · intermediate — `fallbacks`, `num_retries`, cooldowns. This is our `smart → fast` fallback.
- [Timeouts](https://docs.litellm.ai/docs/proxy/timeout) — official docs · intermediate — `request_timeout` vs `stream_timeout` (time to the first chunk; cold model loads can exceed it).
- [Health checks](https://docs.litellm.ai/docs/proxy/health) — official docs · beginner — `/health/liveliness` needs no auth; `/health` makes real model calls.
- [Routing](https://docs.litellm.ai/docs/routing) and [proxy load balancing](https://docs.litellm.ai/docs/proxy/load_balancing) — official docs · intermediate.
- [Virtual keys](https://docs.litellm.ai/docs/proxy/virtual_keys) — official docs · intermediate — The master key must start with `sk-`. Virtual keys need Postgres (later phases).
- [Streaming + async](https://docs.litellm.ai/docs/completion/stream) — official docs · beginner.
- [Function calling](https://docs.litellm.ai/docs/completion/function_call) — official docs · intermediate — `litellm.supports_function_calling()` and the `tools` parameter: check a tier's model can call tools before Phase 3 relies on it.
- [v1.94.0 release notes](https://docs.litellm.ai/release_notes/v1.94.0/v1-94-0) (Python 3.14 support) · [changelog](https://docs.litellm.ai/release_notes) · [repo](https://github.com/BerriAI/litellm).

## Guardrails

- ⭐ [OWASP Top 10 for LLM Applications (2025)](https://genai.owasp.org/llm-top-10/) — standard · beginner — Still the current edition. Most relevant here:
  - [LLM01 Prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
  - [LLM02 Sensitive information disclosure](https://genai.owasp.org/llmrisk/llm022025-sensitive-information-disclosure/)
  - [LLM05 Improper output handling](https://genai.owasp.org/llmrisk/llm052025-improper-output-handling/)
  - For later phases: [Agentic Top 10 for 2026](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/)
- ⭐ [Prompt injection explained (Simon Willison)](https://simonwillison.net/2023/May/2/prompt-injection-explained/) — article · beginner — Why pattern-matching guardrails can be bypassed, and why defence in depth matters.
- [The lethal trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/) · [Design patterns for securing LLM agents](https://simonwillison.net/2025/Jun/13/prompt-injection-design-patterns/) ([paper](https://arxiv.org/abs/2506.08837)) · [prompt-injection tag archive](https://simonwillison.net/tags/prompt-injection/) — articles · intermediate→advanced.
- ⭐ [Guardrails (LangChain docs)](https://docs.langchain.com/oss/python/langchain/guardrails) — official docs · intermediate.
  - Covers deterministic vs model-based checks and PII redact / mask / hash / block.
  - **Their streaming PII check holds back the last 128 characters**, the same idea as TrailMate's 48-character `StreamGuard` holdback.
  - It's middleware for `create_agent`; in a custom graph you write guardrail nodes instead. See also [built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in).
- [Unicode general categories (UAX #44)](https://www.unicode.org/reports/tr44/#General_Category_Values) · [Python `unicodedata.category`](https://docs.python.org/3/library/unicodedata.html#unicodedata.category) — standard / official docs · intermediate — Why `normalize.py` drops every character in category `Cf` ("format": zero-width characters, the soft hyphen, bidirectional marks…) instead of a hand-made list. This was review fix 1.
- [Unicode Security Considerations (UTS #36)](https://www.unicode.org/reports/tr36/) — standard · advanced — Look-alike letters (a Cyrillic "о" for a Latin "o") and invisible characters: what normalization does and doesn't fold, and why regex guardrails stay a first layer.
- [Microsoft Presidio](https://presidio.dataprivacystack.org/) ([repo](https://github.com/data-privacy-stack/presidio)) — docs · intermediate — Production-grade PII detection, the upgrade path from regexes. Supports Python 3.11–3.14.
- **Guardrails with streaming** (the Day 5 conflict):
  - [OpenAI Guardrails: streaming vs blocking](https://openai.github.io/openai-guardrails-python/streaming_output/) — docs · advanced — It says that when streaming, "violative content may briefly appear".
  - [NeMo Guardrails: output rail streaming](https://docs.nvidia.com/nemo/guardrails/latest/configure-guardrails/yaml-schema/streaming/output-rail-streaming) — docs · advanced — `chunk_size`, `context_size`, `stream_first`.
  - [NVIDIA blog: safer LLM output streaming](https://developer.nvidia.com/blog/stream-smarter-and-safer-learn-how-nvidia-nemo-guardrails-enhance-llm-output-streaming/) — article · advanced.
- [How to implement LLM guardrails (OpenAI Cookbook, archived)](https://developers.openai.com/cookbook/examples/how_to_use_guardrails) — notebook · intermediate — Input checks that run alongside the main call, and output scoring.
- **Frameworks, for context** (Phase 1 writes rule-based checks by hand):
  - [NeMo Guardrails](https://github.com/NVIDIA-NeMo/Guardrails) — ⚠️ needs Python < 3.14.
  - [Guardrails AI](https://github.com/guardrails-ai/guardrails) ([Hub](https://guardrailsai.com/hub)) — ⚠️ needs Python < 3.14.
  - [LlamaFirewall](https://meta-llama.github.io/PurpleLlama/LlamaFirewall/)
  - [Llama Guard 4](https://dev.meta.ai/llama/docs/model-cards-and-prompt-formats/llama-guard-4) ([Llama Guard 3 on Ollama](https://ollama.com/library/llama-guard3))
  - [OpenAI Agents SDK guardrails](https://openai.github.io/openai-agents-python/guardrails/)
- ⚠️ [LLM Guard](https://github.com/protectai/llm-guard) — repo — Archived (last release May 2025, Python < 3.13). Read it for ideas only.

## Testing

- ⭐ [pytest-asyncio](https://pytest-asyncio.readthedocs.io/en/stable/) ([concepts](https://pytest-asyncio.readthedocs.io/en/stable/concepts.html), [changelog](https://pytest-asyncio.readthedocs.io/en/stable/reference/changelog.html)) — official docs · intermediate — ⚠️ 1.0 removed the `event_loop` fixture, so older tutorials break. Phase 1 uses `asyncio_mode = "auto"`.
- [AnyIO testing](https://anyio.readthedocs.io/en/stable/testing.html) — official docs · intermediate — FastAPI's docs use `@pytest.mark.anyio`; pick one plugin, not both.
- [pytest docs](https://docs.pytest.org/en/stable/) — official docs · beginner/intermediate:
  - [fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html)
  - ⭐ [parametrize](https://docs.pytest.org/en/stable/how-to/parametrize.html): the table-driven classifier and guardrail tests
  - [monkeypatch](https://docs.pytest.org/en/stable/how-to/monkeypatch.html)
- [GenericFakeChatModel](https://reference.langchain.com/python/langchain-core/language_models/fake_chat_models/GenericFakeChatModel) — reference · intermediate — A fake chat model that streams, so you can test token streaming without Ollama. The retract demo script uses it.
- ⭐ [Hypothesis](https://hypothesis.readthedocs.io/en/latest/) — official docs · intermediate — Property-based testing: the library generates inputs, and you state a rule that must always hold. `test_any_chunking_shows_what_the_full_reply_check_shows` is a hand-rolled version. A fuzz run built the same way found the "link that ends in a digit" bug during the final review.
- [mutmut](https://mutmut.readthedocs.io/) — docs · intermediate — Mutation testing: change the code on purpose and check that some test fails. Review fix 6 did one mutation by hand (a shared StreamGuard) to prove the new concurrency test can fail.
- [RESPX](https://lundberg.github.io/respx/) — docs · intermediate — Mock HTTPX calls, such as calls to the proxy.
- [Developing with asyncio](https://docs.python.org/3/library/asyncio-dev.html) — official docs · intermediate — Debug mode, and finding never-awaited coroutines.
- [Ruff](https://docs.astral.sh/ruff/) ([configuration](https://docs.astral.sh/ruff/configuration/), [rules](https://docs.astral.sh/ruff/rules/), [formatter](https://docs.astral.sh/ruff/formatter/)) — official docs · beginner.

## Embeddings and reranking

*Phase 2. Current: sentence-transformers 6.3.0. TrailMate embeds with `all-MiniLM-L6-v2` (384 dimensions) and reranks with the cross-encoder `ms-marco-MiniLM-L6-v2`.*

- ⭐ [Quickstart](https://sbert.net/docs/quickstart.html) — official docs · beginner — `SentenceTransformer` (`encode_query`, `encode_document`, `similarity`) and `CrossEncoder` (`rank`, `predict`) side by side.
- ⭐ [all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) — model card · beginner — 384-dimensional vectors (hence `vector(384)`). ⚠️ Input past 256 word pieces is silently truncated, one reason chunks stay small.
- [ms-marco-MiniLM-L6-v2 model card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2) — model card · beginner — Scores (query, passage) pairs with `CrossEncoder.predict`.
- [sentence-transformers docs home](https://sbert.net/) — official docs · beginner/intermediate.
- [Pretrained embedding models](https://sbert.net/docs/sentence_transformer/pretrained_models.html) — official docs · intermediate — Why MiniLM: about 5× faster than `all-mpnet-base-v2` with good quality. Explains `-cos` vs `-dot` models (normalized vectors vs dot product).
- [Pretrained cross-encoders](https://sbert.net/docs/cross_encoder/pretrained_models.html) — official docs · intermediate — The MS MARCO table: quality (NDCG@10) vs speed for L2 / L4 / L6 / L12.
- [Semantic search](https://sbert.net/examples/sentence_transformer/applications/semantic-search/README.html) — official docs · intermediate — Symmetric vs asymmetric search: a short query against a long trail write-up is asymmetric.
- [Computing embeddings](https://sbert.net/examples/sentence_transformer/applications/computing-embeddings/README.html) — official docs · intermediate — The `encode` options (prompts, device and more) you meet in the embedder and ingest steps.
- ⭐ [Retrieve and re-rank](https://sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html) — official docs · intermediate — Bi-encoder for candidates, cross-encoder to reorder them: TrailMate's two-stage search.
- [Rerankers and two-stage retrieval (Pinecone)](https://www.pinecone.io/learn/series/rag/rerankers/) — article · beginner — The same idea with diagrams: why a cross-encoder is more accurate but too slow to run over every chunk.
- [The Illustrated Word2vec (Jay Alammar)](https://jalammar.github.io/illustrated-word2vec/) — article · beginner — Background intuition for "meaning as a vector".

## pgvector and PostgreSQL

*Phase 2. Current: pgvector 0.8.7 (image `pgvector/pgvector:0.8.7-pg17`), pgvector-python 0.5.1, psycopg 3.3.9.*

- ⭐ [pgvector README](https://github.com/pgvector/pgvector) — repo · beginner/intermediate — Everything the schema uses: `vector(n)`, `<=>` (cosine **distance**, so similarity = `1 - distance`), `CREATE INDEX ... USING hnsw (embedding vector_cosine_ops)`, and `SET hnsw.ef_search` (default 40) to trade speed for recall.
- ⭐ [pgvector-python](https://github.com/pgvector/pgvector-python) — repo · beginner — `register_vector` / `register_vector_async` for psycopg 3, including registering on every pool connection through `configure`.
- [pgvector Docker image](https://hub.docker.com/r/pgvector/pgvector) — official image · beginner — Postgres with the extension preinstalled; check the Tags tab for a `-pg17` tag.
- [psycopg 3 docs](https://www.psycopg.org/psycopg3/docs/) — official docs · beginner:
  - [Basic module usage](https://www.psycopg.org/psycopg3/docs/basic/usage.html): `connect`, cursors, context managers.
  - ⭐ [Passing parameters to SQL queries](https://www.psycopg.org/psycopg3/docs/basic/params.html): `%s` placeholders, and why you never build SQL with `%` or `+`.
  - [Asynchronous operations](https://www.psycopg.org/psycopg3/docs/advanced/async.html): `AsyncConnection` for the FastAPI service.
  - [Connection pools](https://www.psycopg.org/psycopg3/docs/advanced/pool.html): `AsyncConnectionPool`, opened in the lifespan and closed on shutdown.
- [PostgreSQL tutorial](https://www.postgresql.org/docs/current/tutorial.html) — official docs · beginner — If SQL is rusty.
- [Indexes](https://www.postgresql.org/docs/current/indexes.html) and [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html) — official docs · intermediate — Confirm a query actually uses the HNSW index.
- [Hierarchical Navigable Small Worlds (Pinecone)](https://www.pinecone.io/learn/series/faiss/hnsw/) — article · intermediate — How the graph layers work, and what `M`, `efConstruction` and `efSearch` change.
- [HNSW paper (Malkov and Yashunin)](https://arxiv.org/abs/1603.09320) — paper · advanced — The original, 2016.

## Chunking and retrieval evaluation

*Phase 2, Days 3–4. TrailMate scores hit@1, hit@3 and near-duplicate pairs; see the [retrieval notes](docs/phase-2/RETRIEVAL_NOTES.md).*

- ⭐ [Chunking strategies for LLM applications (Pinecone)](https://www.pinecone.io/learn/chunking-strategies/) — article · beginner — Fixed-size, sentence / paragraph, structure-based (markdown headings), semantic and LLM-based chunking. Updated Jun 2025.
- ⭐ [Evaluating chunking strategies for retrieval (Chroma)](https://www.trychroma.com/research/evaluating-chunking) — research · intermediate — Measured evidence (Jul 2024) that chunk size and strategy move recall by several points; a model for testing your own choice.
- [Introducing contextual retrieval (Anthropic)](https://www.anthropic.com/research/contextual-retrieval) — article · intermediate — Prepending context to each chunk, plus BM25 and reranking, cut top-20 retrieval failures by 67%. Same idea as TrailMate's "described chunks".
- ⭐ [Precision and recall at K (Evidently)](https://www.evidentlyai.com/ranking-metrics/precision-recall-at-k) — article · beginner — Definitions you can map onto hit@k (hit@k = "at least one relevant result in the top k").
- [Offline retrieval metrics: Recall@K, MRR or NDCG@K? (Pinecone)](https://www.pinecone.io/learn/offline-evaluation/) — article · intermediate — Which metric fits which question.
- [Advanced Retrieval for AI with Chroma (DeepLearning.AI)](https://www.deeplearning.ai/courses/advanced-retrieval-for-ai) — course · intermediate — Anton Troynikov, about 1 h, free during the beta: query expansion, cross-encoder reranking, embedding adaptors.

## Spring Boot and Java

*Phase 2, Days 5–6. Current: Spring Boot 4.2.0 (Spring Data JPA 4.2, Hibernate 7), Gradle.*

- ⭐ [Building an application with Spring Boot](https://spring.io/guides/gs/spring-boot/) — official guide · beginner — Project layout and the main class.
- ⭐ [Building a RESTful web service](https://spring.io/guides/gs/rest-service/) — official guide · beginner — `@RestController`, `./gradlew bootRun`.
- ⭐ [Accessing data with JPA](https://spring.io/guides/gs/accessing-data-jpa/) — official guide · beginner — Entity, repository interface, and the Gradle build.
- [Spring Initializr](https://start.spring.io/) — tool · beginner — Generates a Gradle project with the right starters.
- [Spring Boot reference](https://docs.spring.io/spring-boot/index.html) — official docs · intermediate. Most useful pages:
  - [SQL databases](https://docs.spring.io/spring-boot/reference/data/sql.html): `spring.datasource.*`, HikariCP, JPA. ⚠️ TrailMate's schema lives in SQL files under `infra/postgres/init`, so keep Hibernate's schema setting at `validate` or `none`: the app must never change the schema itself.
  - [Development-time services](https://docs.spring.io/spring-boot/reference/features/dev-services.html): `spring-boot-docker-compose` starts your compose file with the app.
  - [Gradle plugin](https://docs.spring.io/spring-boot/gradle-plugin/index.html): running and packaging (`bootRun`, `bootJar`).
- ⭐ [Spring Data JPA: query methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html) — official docs · intermediate — The *Native Queries* section (`@NativeQuery`, shorthand for `@Query(nativeQuery = true)`) and *Using named parameters* (`@Param`). JPQL has no `<=>`, so the vector search is a native query.
- [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html) — official docs · intermediate — `@EnableFeignClients`, `@FeignClient(url = ...)`, `connectTimeout` / `readTimeout`. ⚠️ The project is now feature-complete and recommends Spring HTTP Service Clients for new code; Feign is still what the program specifies.
- [A Short Guide to Hibernate 7](https://docs.hibernate.org/orm/7.0/introduction/html_single/) — official docs · intermediate — What JPA is doing underneath; section 6.6 covers native SQL queries.
- [Gradle: getting started](https://docs.gradle.org/current/userguide/getting_started_eng.html) and [the Gradle wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) — official docs · beginner — Why you run `./gradlew`, not `gradle`.
- [Spring AI: PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html) — official docs · intermediate — For context only: a ready-made `PgVectorStore` (HNSW, cosine by default). Phase 2 writes the query by hand to match the Python contract.

## Docker Compose

*Phases 2 and 4: Postgres + pgvector (`infra/docker-compose.yml`) and the Langfuse stack (`infra/langfuse/docker-compose.yml`).*

- ⭐ [Docker Compose overview](https://docs.docker.com/compose/) — official docs · beginner.
- [Compose quickstart](https://docs.docker.com/compose/gettingstarted/) — official docs · beginner — A small two-service app, end to end.
- [Control startup order](https://docs.docker.com/compose/how-tos/startup-order/) — official docs · intermediate — `depends_on: condition: service_healthy` with a `pg_isready` healthcheck.

## Agents and tool calling

*Phase 3. Framework docs are under [LangGraph](#langgraph) and [LangChain core](#langchain-core); this section is the design thinking.*

- ⭐ [Building effective AI agents](https://www.anthropic.com/research/building-effective-agents) — article · beginner — Start simple, add autonomy only where it pays. The agent section is Phase 3's brief.
- ⭐ [Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents) — article · intermediate — Sep 2025. Clear tool and parameter names, high-signal return fields, small responses, actionable errors, and evaluating tool changes.
- [Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) — article · intermediate — Sep 2025. Deciding what goes into a small model's context: the system prompt, tool results, history.
- [Function calling (OpenAI guide)](https://developers.openai.com/api/docs/guides/function-calling) — official docs · intermediate — The OpenAI-format tool schema (`type: "function"`, `name`, `description`, `parameters` as JSON Schema) and the request → tool call → result → answer loop. Ollama and LiteLLM speak this format.
- [Factor 4: tools are just structured outputs](https://github.com/humanlayer/12-factor-agents/blob/main/content/factor-04-tools-are-structured-outputs.md) — article · intermediate — The model only *asks*; your code decides how to run the tool.
- [ReAct: Synergizing reasoning and acting](https://arxiv.org/abs/2210.03629) — paper · advanced — Yao et al., 2022. Where the "reason, act, observe" tool loop comes from.
- [Hugging Face Agents Course](https://huggingface.co/learn/agents-course/unit0/introduction) — course · beginner→intermediate — Free; covers agent fundamentals and has a LangGraph unit.

## Langfuse

*Phase 4. Current: Python SDK `langfuse` 5.2.0 (the repo asks for `>=3.0`); the local server image is pinned to tag `3`.*

- ⚠️ **Check server and SDK versions together.** The [SDK overview](https://langfuse.com/docs/observability/sdk/overview) says Python SDK v5 requires a Langfuse **v4** server (≥ 4.59.0); on a v3 server, use Python SDK v4. The current docs describe v4 servers and SDK v5, so some screenshots and option names differ from a v3 stack.
- ⭐ [Self-host with Docker Compose](https://langfuse.com/self-hosting/deployment/docker-compose) — official docs · beginner — Web on port 3000 plus worker, Postgres, ClickHouse, Redis and MinIO. For local use or one test VM only: no high availability or backups.
- [Self-hosting overview](https://langfuse.com/self-hosting) — official docs · intermediate — What each container is for.
- [Get started with tracing](https://langfuse.com/docs/observability/get-started) — official docs · beginner — `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` (older examples say `LANGFUSE_HOST`). Keep the keys in env vars, never in code.
- [SDK overview](https://langfuse.com/docs/observability/sdk/overview) — official docs · intermediate — The SDKs are built on OpenTelemetry: observations are OTel spans. Covers `start_as_current_observation` and `flush()`.
- [Python SDK v2 → v3 upgrade guide](https://langfuse.com/docs/observability/sdk/upgrade-path/python-v2-to-v3) — official docs · intermediate — ⚠️ For spotting old tutorials: `langfuse.decorators` became `from langfuse import observe, get_client`, and `langfuse.callback` became `langfuse.langchain`.
- ⭐ [LangChain / LangGraph integration](https://langfuse.com/integrations/frameworks/langchain) — official docs · beginner — `CallbackHandler` from `langfuse.langchain`, passed in `config={"callbacks": [...]}`; session and user ids via `langfuse_session_id` / `langfuse_user_id` metadata.
- [LangGraph cookbook](https://langfuse.com/integrations/frameworks/langgraph) — official docs · intermediate — A full graph traced with the handler and `propagate_attributes`.
- [Data model](https://langfuse.com/docs/observability/data-model) — official docs · beginner — Observations inside traces, traces inside sessions.
- ⭐ [Observation types](https://langfuse.com/docs/observability/features/observation-types) — official docs · intermediate — span, generation, tool, agent, retriever, chain, guardrail and more. This is Day 2: making the *decision* visible, not just the node.
- [Masking](https://langfuse.com/docs/observability/features/masking) — official docs · intermediate — A mask function on the client runs before anything leaves the process. The current option is `mask_otel_spans=`; `mask=` (what TrailMate passes) is now called legacy.
- [Sessions](https://langfuse.com/docs/observability/features/sessions) — official docs · beginner — One session per conversation (`thread_id`), so a clarifying question and its follow-up sit together.
- [Trace IDs and distributed tracing](https://langfuse.com/docs/observability/features/trace-ids-and-distributed-tracing) — official docs · intermediate — `create_trace_id(seed=...)`: the same seed gives the same id, which is how a request id can become the trace id.
- [Tags](https://langfuse.com/docs/observability/features/tags) — official docs · beginner — Label traces (for example by phase or service) so you can filter them.
- [langfuse/langfuse](https://github.com/langfuse/langfuse) — repo.

## OpenTelemetry

*Phase 4. Concepts only; Langfuse's SDK does the OTel wiring for you. Current: opentelemetry-sdk 1.45.2.*

- ⭐ [Observability primer](https://opentelemetry.io/docs/concepts/observability-primer/) — official docs · beginner — Logs, spans, distributed traces, SLIs and SLOs in one page.
- ⭐ [Traces](https://opentelemetry.io/docs/concepts/signals/traces/) — official docs · beginner — Spans, span context, attributes, events and span kinds.
- [Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — official docs · intermediate — How trace context crosses service boundaries; the default propagator uses W3C TraceContext headers.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — spec · intermediate — The `traceparent` header: `version-traceid-parentid-flags`. A W3C Recommendation (Nov 2021).
- [Instrumentation](https://opentelemetry.io/docs/concepts/instrumentation/) — official docs · intermediate — Zero-code vs code-based instrumentation.
- [OpenTelemetry Python](https://opentelemetry.io/docs/languages/python/) — official docs · intermediate — Traces and metrics are stable; logs are still in development.
- [Monitoring distributed systems (Google SRE book)](https://sre.google/sre-book/monitoring-distributed-systems/) — book chapter · intermediate — The four golden signals: latency, traffic, errors, saturation.
- [Your AI product needs evals (Hamel Husain)](https://hamel.dev/blog/posts/evals/) — article · intermediate — Mar 2024. Why you log traces and then actually read them.

## Structured logging and request IDs

*Phase 4. Current: structlog 26.1.0, starlette 1.10.0.*

- ⭐ [structlog: getting started](https://www.structlog.org/en/stable/getting-started.html) — official docs · beginner — `configure()`, processors, `JSONRenderer`, bound loggers.
- ⭐ [structlog: context variables](https://www.structlog.org/en/stable/contextvars.html) — official docs · intermediate — `clear_contextvars()` then `bind_contextvars(request_id=...)` at the start of a request, with `merge_contextvars` in the processor chain. Every log line in that request then carries the id.
- [structlog: standard library logging](https://www.structlog.org/en/stable/standard-library.html) — official docs · intermediate — `ProcessorFormatter` and `foreign_pre_chain`, so uvicorn's and httpx's stdlib logs come out as the same JSON.
- [structlog: logging best practices](https://www.structlog.org/en/stable/logging-best-practices.html) — official docs · beginner — Log to stdout, JSON in production, few rich lines per request (canonical log lines).
- [Why structlog](https://www.structlog.org/en/stable/why.html) — official docs · beginner.
- ⭐ [Starlette middleware](https://starlette.dev/middleware/) — official docs · intermediate — The *Pure ASGI middleware* section: write `__call__(scope, receive, send)` directly. ⚠️ With `BaseHTTPMiddleware`, context variables set in an endpoint don't reach the middleware above it, which can break contextvar-based correlation.
- [ASGI specification](https://asgi.readthedocs.io/en/latest/specs/main.html) — spec · advanced — What `scope`, `receive` and `send` are, and how middleware wraps an app.
- [contextvars (Python docs)](https://docs.python.org/3/library/contextvars.html) — official docs · intermediate — The mechanism behind `bind_contextvars`, and its asyncio support.
- [asgi-correlation-id](https://github.com/snok/asgi-correlation-id) — repo · intermediate — A ready-made `X-Request-ID` middleware with a structlog guide. Compare it with TrailMate's own `request_id.py`.

## Videos

*Watch pages opened 2026-11-18; dates are upload dates. Watch at 1.25×, with the code open.*

**Workflows vs agents**
- ⭐ [How We Build Effective Agents: Barry Zhang, Anthropic](https://www.youtube.com/watch?v=D7_ipDqhtwk) — AI Engineer, 2025-04, 15 min · beginner.
- [12-Factor Agents: Patterns of reliable LLM applications (Dex Horthy)](https://www.youtube.com/watch?v=8kMaTybvDUw) — AI Engineer, 2025-07, 17 min · intermediate.
- [Building Effective Agents with LangGraph](https://www.youtube.com/watch?v=aHCDrAbH_go) — LangChain, 2025-01, 31 min · intermediate · ⚠️ pre-1.0 code.

**LangGraph**
- ⭐ [LangGraph Complete Course for Beginners](https://www.youtube.com/watch?v=jGg_1h0qzaM) — freeCodeCamp.org, 2025-05, 3 h 10 min · beginner — Pre-1.0, but its StateGraph, conditional edges and `add_messages` code still runs on 1.x.
- [LangGraph Crash Course: Agent Workflows in Python](https://www.youtube.com/watch?v=uWLJAtMOVT0) — NeuralNine, 2026-05, 53 min · beginner.
- [Building LangChain and LangGraph 1.0](https://www.youtube.com/watch?v=r5Z_gYZb4Ns) — LangChain, 2025-10, 19 min · intermediate — What changed in 1.0.
- [Build Better Agent UX: Streaming Progress, Status, and File Ops](https://www.youtube.com/watch?v=3daSUNpWErQ) — LangChain, 2026-01, 6 min · intermediate — Custom progress streaming, like TrailMate's `step` events.
- [LangSmith Studio v2](https://www.youtube.com/watch?v=Mi1gSlHwZLM) — LangChain, 2025-05, 8 min · beginner.
- [LangChain vs. LangGraph vs. Deep Agents](https://www.youtube.com/watch?v=ty8i2zl9q2c) — LangChain, 2026-11, 3 min · beginner.
- [LangGraph Complete Course (From ZERO to HERO)](https://www.youtube.com/watch?v=DtW_Lc9hYoU) — Ansh Lamba, 2026-02, 6 h 12 min · beginner — The long alternative.
- Channel: [LangChain on YouTube](https://www.youtube.com/@LangChain).

**FastAPI**
- ⭐ [Python FastAPI Tutorial: Full Course for Beginners](https://www.youtube.com/watch?v=iukOehU5aF4) — Corey Schafer, 2026-04, 14 h 24 min · beginner→intermediate.
- [FastAPI Part 7: Sync vs Async](https://www.youtube.com/watch?v=2JPDt-Jp6fM) — Corey Schafer, 2026-01, 32 min · intermediate.
- [What's New in FastAPI (Sebastián Ramírez, PyAI Conf 2026)](https://www.youtube.com/watch?v=T3De9qEPgFc) — 2026-11, 22 min · intermediate — Native SSE plus an LLM-streaming demo.
- [FastAPI Crash Course](https://www.youtube.com/watch?v=8TMQcRcBnW8) — Traversy Media, 2026-01, 60 min · beginner.
- ⚠️ [Python API Development: Comprehensive Course](https://www.youtube.com/watch?v=0sOvCWFmrtA) — freeCodeCamp.org, 2021-11, 19 h — Outdated.

**Server-Sent Events**
- ⭐ [Server-Sent Events Crash Course](https://www.youtube.com/watch?v=4HlNv1qpZFY) — Hussein Nasser, 2020-07, 30 min · beginner — Old, but the protocol hasn't changed.
- [Server-Sent Events vs WebSockets](https://www.youtube.com/watch?v=X_DdIXrmWOo) — System Design School, 2024-08, 6 min · beginner.
- [WebSockets vs Polling vs Server Sent Events](https://www.youtube.com/watch?v=WS352jTTkPU) — Piyush Garg, 2025-12, 27 min · beginner.

**Ollama and LiteLLM**
- [Learn Ollama in 15 Minutes](https://www.youtube.com/watch?v=UtSSMs6ObqY) — Tech With Tim, 2025-01 · beginner — ⚠️ Model names are dated.
- ⭐ [LiteLLM Proxy Tutorial](https://www.youtube.com/watch?v=9t-W51EHgzY) — Ready Tensor, 2026-01, 14 min · intermediate.
- [LiteLLM Crash Course for Complete Beginners](https://www.youtube.com/watch?v=WyW4Ifu4rSo) — Data Science Basics | AI, 2025-06, 43 min · beginner.
- [Open WebUI + LiteLLM](https://www.youtube.com/watch?v=nQCOTzS5oU0) — NetworkChuck, 2025-03 — Optional; uses cloud models.
- No good video covers Ollama behind the LiteLLM proxy. Use the [Ollama](#ollama) and [LiteLLM](#litellm) docs.

**Guardrails**
- ⭐ [Prompt Injection, explained](https://www.youtube.com/watch?v=FgxwCaL6UTA) — Simon Willison, 2023-05, 12 min · beginner.
- [OWASP's Top 10 Ways to Attack LLMs](https://www.youtube.com/watch?v=gUNXZMcd2jU) — IBM Technology, 2026-03, 25 min · beginner.
- [Guardrails with LangChain: A Complete Crash Course](https://www.youtube.com/watch?v=ruiLq0OzjkI) — Krish Naik, 2026-03, 38 min · intermediate — Uses LangChain v1 middleware.
- [$1 AI Guardrails with fine-tuned ModernBERTs (Diego Carpintero)](https://www.youtube.com/watch?v=YZHPEkfy2kc) — AI Engineer, 2026-04, 44 min · advanced — Where classifier-based guardrails go next.

**uv and testing**
- [UV: A Faster, All-in-One Package Manager](https://www.youtube.com/watch?v=AMdG7IjgSPM) — Corey Schafer, 2025-04, 27 min · beginner.
- [How to Test Asynchronous Code in Python](https://www.youtube.com/watch?v=n1nqgMtWRwg) — ArjanCodes, 2024-03, 7 min · intermediate — ⚠️ Predates pytest-asyncio 1.0.

*Phase 2–4 watch pages opened 2026-11-29.*

**Vector search and reranking (Phase 2)**
- ⭐ [What is a Vector Database? Powering Semantic Search & AI Applications](https://www.youtube.com/watch?v=gl1r1XV0SLw) — IBM Technology, 2025-03, 9 min · beginner.
- [Vector Database Search: Hierarchical Navigable Small Worlds (HNSW) Explained](https://www.youtube.com/watch?v=77QH0Y2PYKg) — DataMListic, 2024-05, 8 min · beginner.
- [pgvector: Stylish Hierarchical Navigable Small World Indexes (Jonathan Katz)](https://www.youtube.com/watch?v=YU66YlZW6dA) — CMU Database Group, 2023-11, 70 min · advanced — How pgvector's HNSW was built, from a core contributor.
- [Vectors: how to better support a nasty data type in PostgreSQL (PGConf.dev 2024)](https://www.youtube.com/watch?v=M8Jw3rfjQpo) — PostgreSQL Development Conference, 2024-06, 52 min · advanced.
- [Do Reranking Models Actually Improve RAG?](https://www.youtube.com/watch?v=7ZU85v4Kt-Y) — Adam Lucek, 2025-06, 32 min · intermediate — Measures what a cross-encoder second stage buys, as Phase 2's retrieval notes do.

**Spring Boot (Phase 2)**
- ⭐ [Spring Boot 4 Tutorial: Learn Spring Boot in 30 Minutes](https://www.youtube.com/watch?v=59twysAveKI) — Amigoscode, 2025-12, 28 min · beginner — Matches the Spring Boot 4 line the repo uses.
- [Spring Boot & Spring Data JPA: Complete Course](https://www.youtube.com/watch?v=5rNk7m_zlAg) — freeCodeCamp.org, 2024-02, 12 h 42 min · beginner→intermediate — ⚠️ Spring Boot 3 era; the JPA concepts carry over.

**Agents and tool calling (Phase 3)**
- ⭐ [Building more effective AI agents](https://www.youtube.com/watch?v=uhJJgc-0iTQ) — Anthropic, 2025-10, 18 min · beginner — A co-author of "Building effective agents" on what changed since.
- [Tips for building AI agents](https://www.youtube.com/watch?v=LP5OCa20Zpg) — Anthropic, 2025-02, 18 min · beginner.
- [Tool Calling with LangChain](https://www.youtube.com/watch?v=zCwuAlpQKTM) — LangChain, 2024-04, 7 min · beginner — `bind_tools` and `tool_calls`. ⚠️ Pre-1.0 code.

**Observability (Phase 4)**
- ⭐ [Langfuse Walkthrough: Full Demo of Agent Tracing, Evals, Experiments and Prompt Management](https://www.youtube.com/watch?v=THfB4p2xCFY) — Langfuse, 2026-09, 14 min · beginner — ⚠️ Shows the current (v4) UI.
- [Human-in-the-Loop AI Agents: LangGraph + Langfuse Tracing](https://www.youtube.com/watch?v=Xx_IkUlXcvo) — Langfuse, 2026-11, 11 min · intermediate — A LangGraph graph traced in Langfuse, close to Phase 4 Day 1.
- [Spans vs. Traces in OpenTelemetry: Which is Which?](https://www.youtube.com/watch?v=KPGjqus5qFo) — Adam Gardner, 2024-06, 3 min · beginner.
- [PyCon APAC 2025: Structlog in Practice (Takayuki Shimizukawa)](https://www.youtube.com/watch?v=OdQEBGNLBTE) — PythonPH, 2025-05, 30 min · intermediate.
- [Modern Python logging](https://www.youtube.com/watch?v=9L77QExPmI0) — mCoding, 2024-01, 21 min · intermediate — Standard-library logging done properly: the layer structlog sits on.

## Version notes

*Checked 2026-11-18 (PyPI JSON API and GitHub releases).*

| Package | Version | Notes |
|---|---|---|
| langgraph | 1.2.22 | `astream(..., version="v2")` (since 1.1) gives typed `{type, ns, data}` parts; the v1 tuple format is still the default |
| langchain-core | 1.8.3 | Requires Python 3.11+; `AIMessageChunk.text` is a property |
| langchain-openai | 1.8.2 | `ChatOpenAI(base_url=…)` for the LiteLLM proxy |
| fastapi | 0.164.0 | Native SSE since 0.135.0 |
| sse-starlette | 3.7.0 | Pings every 15 s by default |
| litellm | 1.110.0 | Python 3.14 OK (1.83.8–1.92.x refused 3.14). The `[proxy]` extra now also installs a Rust `litellm-proxy` package |
| Ollama | 0.40.16 | `qwen3.5` tags need ≥ 0.30.0 |
| pytest / pytest-asyncio | 9.2.0 / 1.5.0 | — |
| httpx | 0.28.1 | Pydantic maintains a successor, `httpx2` |

**Phases 2–4**

*Checked 2026-11-29 (the repo's `uv.lock` files, `build.gradle` and compose files).*

| Package | Version | Notes |
|---|---|---|
| sentence-transformers | 6.3.0 | `all-MiniLM-L6-v2` (384 dims) + cross-encoder `ms-marco-MiniLM-L6-v2` |
| pgvector (extension) | 0.8.7 | Image `pgvector/pgvector:0.8.7-pg17` |
| pgvector (Python) / psycopg | 0.5.1 / 3.3.9 | `register_vector_async` on each pooled connection |
| Spring Boot | 4.2.0 | Spring Data JPA 4.2; OpenFeign via Spring Cloud |
| langfuse (Python SDK) | 5.2.0 | ⚠️ Docs say SDK v5 needs a v4 server (≥ 4.59.0); the local compose pins server tag `3` |
| opentelemetry-sdk | 1.45.2 | Pulled in by the Langfuse SDK |
| structlog | 26.1.0 | — |
| starlette | 1.10.0 | Docs now at starlette.dev |

**Small Ollama chat models for 16 GB Apple Silicon (late 2026)**

| Use | Tag | Size | Thinks by default? |
|---|---|---|---|
| fast | `llama3.2:1b` *(TrailMate's `fast`)* | ~1.3 GB | No |
| smart | `qwen3:4b-instruct` *(TrailMate's `smart`)* | 2.5 GB | No (Qwen3-4B-Instruct-2507) |
| alternative | `granite4:3b` · `phi4-mini` · `llama3.2:3b` | 2.1 · 2.5 · 2.0 GB | No |
| alternative | `gemma4:e2b` / `gemma4:e4b` | 4.6 / 6.6 GB | No (opt-in thinking) |
| ⚠️ avoid here | `qwen3:4b` | — | **Yes**: now points to the always-reasoning Thinking-2507 build |
| ⚠️ avoid here | `qwen3.5:*`, `qwen3:8b` | 2.7–6.6 GB | **Yes**, unless you send `think=false` |
| too big for 16 GB alongside an IDE | `gpt-oss:20b`, `gemma4:26b`, `*:27b` | 14–18 GB | — |
