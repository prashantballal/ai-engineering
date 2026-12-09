# AI Engineer program: IterForge capstone training

Hands-on work for the IterForge **AI Engineer** training program. It has four phases, and each one adds a piece to **TrailMate**, a small chat assistant that helps someone find a hiking trail. The domain is deliberately tiny, so you can hold the whole system in your head while it touches every part of a real applied-AI system.

| Phase | Theme | Status | Start here |
|---|---|---|---|
| 1 | Workflow orchestration with LangGraph: deterministic routing, a local LLM behind LiteLLM, SSE streaming, guardrails | ✅ complete (one live check is yours to run: [closing the live proxy check](docs/phase-1/BUILD-GUIDE.md#closing-the-live-proxy-check)) | [docs/phase-1/BUILD-GUIDE.md](docs/phase-1/BUILD-GUIDE.md) |
| 2 | Applied vector search: chunking, embeddings, pgvector, two-stage retrieval with rerank, a Java (Spring Boot) port | ✅ built and validated (hit@1 10/10). pgvector path unit-tested only: no Docker on the build machine | [BUILD-GUIDE.md](docs/phase-2/BUILD-GUIDE.md) · [walkthrough](docs/phase-2/walkthrough.md) · [RETRIEVAL_NOTES.md](docs/phase-2/RETRIEVAL_NOTES.md) |
| 3 | Agentic systems: a tool-using agent (search as a tool, clarifying questions), multi-turn, streaming chat UI | ✅ built, checked live with `qwen3:4b-instruct` (16/16 expected decisions) | [BUILD-GUIDE.md](docs/phase-3/BUILD-GUIDE.md) · [walkthrough](docs/phase-3/WALKTHROUGH.md) · [retro](docs/phase-3/RETRO.md) |
| 4 | Observability: structlog JSON logs correlated by request id across services, Langfuse tracing of every node, tool call and decision | ✅ built. Logs verified live across 3 services; traces verified with an in-memory exporter (Langfuse UI needs Docker) | [BUILD-GUIDE.md](docs/phase-4/BUILD-GUIDE.md) · [walkthrough](docs/phase-4/WALKTHROUGH.md) · [retro](docs/phase-4/RETRO.md) |

**Presenting?** [docs/DEMO-RUNBOOK.md](docs/DEMO-RUNBOOK.md) takes you from a cold Windows laptop to all four phases running and checked, in order, with the demo commands per phase.
**Study aid:** [cheatsheet.md](cheatsheet.md) covers everything to understand across Phases 0–4.
**Run each phase, step by step:**

| Phase | macOS | Windows |
|---|---|---|
| 1 | [RUN-ON-MAC](docs/phase-1/RUN-ON-MAC.md) | [RUN-ON-WINDOWS](docs/phase-1/RUN-ON-WINDOWS.md) |
| 2 | [RUN-ON-MAC](docs/phase-2/RUN-ON-MAC.md) | [RUN-ON-WINDOWS](docs/phase-2/RUN-ON-WINDOWS.md) |
| 3 | [RUN-ON-MAC](docs/phase-3/RUN-ON-MAC.md) | [RUN-ON-WINDOWS](docs/phase-3/RUN-ON-WINDOWS.md) |
| 4 | [RUN-ON-MAC](docs/phase-4/RUN-ON-MAC.md) | [RUN-ON-WINDOWS](docs/phase-4/RUN-ON-WINDOWS.md) |

The quick version for Phases 2–4 together: [docs/RUN-PHASES-2-4.md](docs/RUN-PHASES-2-4.md). Design specs per phase: [docs/superpowers/specs/](docs/superpowers/specs/). Learning links: [RESOURCES.md](RESOURCES.md).

## Where things live

| Path | What it is |
|---|---|
| [trailmate-workflow/](trailmate-workflow/) | **The Phase 1 service.** FastAPI + LangGraph. Its README has every step to run it. (Phase 4 added logging and tracing to it.) |
| [trailmate-embedder/](trailmate-embedder/) | Phase 2: `/embed` and `/rerank` (sentence-transformers) |
| [trailmate-ingest/](trailmate-ingest/) | Phase 2: trail markdown → chunks → vectors → pgvector or a JSONL index |
| [trailmate-search/](trailmate-search/) | Phase 2: `POST /search`, two-stage retrieval, and the evaluation harness |
| [trailmate-search-java/](trailmate-search-java/) | Phase 2: the same `/search` contract in Spring Boot + JPA + Feign |
| [trailmate-agent/](trailmate-agent/) | Phase 3: the tool-using agent and its chat page (saved history, a trace panel on every answer) |
| [trailmate-observability/](trailmate-observability/) | Phase 4: shared logging, request-id middleware, and Langfuse tracing |
| [pyproject.toml](pyproject.toml) · `uv.lock` | The **uv workspace**: the six Python services share one `.venv` and one lockfile at the repo root. Install with `uv sync --all-packages`; `uv run …` works from each service folder |
| [infra/](infra/) | docker-compose for pgvector (Phase 2) and Langfuse (Phase 4). Every secret is a `${VAR}` generated locally |
| [data/phase-2/](data/phase-2/) | The 16 sample trails, test queries, and the chunking guide |
| [docs/phase-1/BUILD-GUIDE.md](docs/phase-1/BUILD-GUIDE.md) | **The learning guide.** What was built, step by step and day by day, with concepts, decisions, exercises, and self-check questions. |
| [docs/phase-1/RUN-ON-MAC.md](docs/phase-1/RUN-ON-MAC.md) · [RUN-ON-WINDOWS.md](docs/phase-1/RUN-ON-WINDOWS.md) | **How to install, start, and present** the project on each machine, step by step |
| [docs/phase-1/walkthrough.md](docs/phase-1/walkthrough.md) | Script for the live Phase 1 walkthrough demo |
| [docs/phase-1/changes/](docs/phase-1/changes/) | One `.diff` per day, plus the final review's fixes and the cross-platform scripts: exactly what each step changed |
| [RESOURCES.md](RESOURCES.md) | Curated, link-checked learning resources (docs, courses, videos) |
| [docs/superpowers/](docs/superpowers/) | The Phase 1 design spec and implementation plan |

## Prerequisites

- [uv](https://docs.astral.sh/uv/) 0.13+ (it installs and manages Python 3.14 for you). From the repo root, `uv sync --all-packages` builds the one shared `.venv` for every Python service (about 1 GB, mostly PyTorch). Don't run a plain `uv sync` inside a service folder: it removes the other services' packages from the shared `.venv`
- [Ollama](https://ollama.com/download), running locally
- ~5 GB of free disk space for two small local models
- Optional: Docker (pgvector and Langfuse), JDK 21 (the Java service)

Then follow the guide for your machine, [macOS](docs/phase-1/RUN-ON-MAC.md) or [Windows](docs/phase-1/RUN-ON-WINDOWS.md), or the short version in [trailmate-workflow/README.md](trailmate-workflow/README.md#run-it).
