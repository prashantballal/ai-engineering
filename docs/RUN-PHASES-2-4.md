# Running Phases 2–4 on macOS and Windows

This page is the **condensed** version. Each phase also has a full step-by-step guide with troubleshooting: Phase 2 ([Mac](phase-2/RUN-ON-MAC.md), [Windows](phase-2/RUN-ON-WINDOWS.md)), Phase 3 ([Mac](phase-3/RUN-ON-MAC.md), [Windows](phase-3/RUN-ON-WINDOWS.md)), Phase 4 ([Mac](phase-4/RUN-ON-MAC.md), [Windows](phase-4/RUN-ON-WINDOWS.md)).

Phase 1 has its own guides ([Mac](phase-1/RUN-ON-MAC.md), [Windows](phase-1/RUN-ON-WINDOWS.md)). Do those first: they install **uv** and **Ollama** and pull `llama3.2:1b` and `qwen3:4b-instruct`. This guide adds the newer services:

| Port | Service | Phase | Needs |
|---|---|---|---|
| 8001 | `trailmate-embedder` | 2 | nothing (downloads two small models on first start, ~200 MB) |
| 8002 | `trailmate-search` (Python) or 8003 `trailmate-search-java` | 2 | embedder + an index (JSONL or pgvector) |
| 5433 | Postgres + pgvector (`infra/docker-compose.yml`) | 2 | Docker (optional: `SEARCH_BACKEND=memory` works without it) |
| 8010 | `trailmate-agent` + chat UI | 3 | search + Ollama (directly, or via Phase 1's LiteLLM proxy) |
| 3000 | Langfuse (`infra/langfuse/docker-compose.yml`) | 4 | Docker (optional: without it, tracing just stays off) |

Each service runs in **its own terminal** and stays running. Commands are given from the repo root, `ai-engineering/`.

---

## Phase 2: search

### 1. Embedder (terminal 1)

```bash
cd trailmate-embedder
uv run trailmate-embedder
```

Mac and Windows are the same. Wait for `Application startup complete`. Check it with `curl -s localhost:8001/health` (on Windows: `Invoke-RestMethod http://localhost:8001/health`).

### 2. Build the index (terminal 2, once, and again after any change to the trail files)

```bash
cd trailmate-ingest
uv run trailmate-ingest --target jsonl         # → data/index/chunks.jsonl (51 chunks)
```

### 3a. Search without Docker (terminal 2)

macOS:
```bash
cd trailmate-search && SEARCH_BACKEND=memory uv run trailmate-search
```
Windows (PowerShell):
```powershell
Set-Location trailmate-search; $env:SEARCH_BACKEND = "memory"; uv run trailmate-search
```

### 3b. Search on pgvector (needs Docker or Colima)

```bash
# once: choose a database password, stored only in infra/.env (git-ignored); see infra/.env.example
docker compose -f infra/docker-compose.yml --env-file infra/.env up -d
```

Then run `trailmate-ingest --target postgres` and start search with `DATABASE_URL` pointing at port 5433, using `${POSTGRES_PASSWORD}` from `infra/.env`. Both commands are in the [search README](../trailmate-search/README.md).

### 4. Validate retrieval (terminal 3)

```bash
cd trailmate-search && uv run trailmate-search-eval --url http://127.0.0.1:8002
```

Expect hit@1 10/10, hit@3 10/10 and pairs 5/6. The one remaining pair miss is explained in [RETRIEVAL_NOTES.md](phase-2/RETRIEVAL_NOTES.md).

### Java version (optional, port 8003; needs JDK 21)

```bash
cd trailmate-search-java
./gradlew test             # Windows: .\gradlew.bat test
./gradlew bootRun          # needs pgvector: it has no in-memory backend
```

See its [README](../trailmate-search-java/README.md) and [PYTHON_VS_JAVA.md](phase-2/PYTHON_VS_JAVA.md).

---

## Phase 3: the agent (terminal 3)

Keep the embedder and search running. Then **either** go straight to Ollama (simplest):

macOS:
```bash
cd trailmate-agent
LITELLM_BASE_URL=http://127.0.0.1:11434/v1 LITELLM_API_KEY=ollama AGENT_TIER=qwen3:4b-instruct uv run trailmate-agent
```
Windows:
```powershell
Set-Location trailmate-agent
$env:LITELLM_BASE_URL = "http://127.0.0.1:11434/v1"; $env:LITELLM_API_KEY = "ollama"; $env:AGENT_TIER = "qwen3:4b-instruct"
uv run trailmate-agent
```

(Ollama ignores the key, so any placeholder works.)

**Or** go through Phase 1's LiteLLM proxy. Start the proxy as in the Phase 1 guide, then run `uv run trailmate-agent`. It defaults to `:4000` and tier `smart`, but it needs the proxy key in its environment: the key lives in `trailmate-workflow/.env`, and the agent only reads a `.env` in its own folder. The [Phase 3 run guides](phase-3/RUN-ON-MAC.md) show how to load it into the shell without printing it. Without it, the proxy rejects every call and each reply is the fallback.

Open **http://127.0.0.1:8010** and chat. The sidebar keeps your chats (saved in `data/agent/conversations.sqlite3`), and **Show traces** opens each answer's trace. Then measure the decisions:

```bash
cd trailmate-agent && uv run python scripts/decision_check.py --runs 2
```

The demo script is in [phase-3/WALKTHROUGH.md](phase-3/WALKTHROUGH.md).

---

## Phase 4: observability

### Logs (always on)

Every service already prints JSON lines with `request_id`. To keep them, send each service's output to a file under `logs/`.

macOS (one terminal per service):
```bash
mkdir -p logs
(cd trailmate-embedder && uv run trailmate-embedder) 2>&1 | tee logs/embedder.log
```
Windows:
```powershell
New-Item -ItemType Directory -Force logs | Out-Null
Set-Location trailmate-embedder; uv run trailmate-embedder *>&1 | Tee-Object ..\logs\embedder.log
```

Do the same for search and the agent. Set `LOG_JSON=false` (embedder: `EMBEDDER_LOG_JSON=false`) for coloured console output while developing.

Read one request's trail across all services (same command on both systems):
```bash
cd trailmate-observability && uv run python scripts/log_trail.py <request_id> ../logs/agent.log ../logs/search.log ../logs/embedder.log
```

### Traces (needs Docker)

```bash
uv run --no-project python infra/langfuse/make_env.py     # once; secrets stay on your machine
docker compose -f infra/langfuse/docker-compose.yml --env-file infra/langfuse/.env up -d
```

Load the three `LANGFUSE_*` variables into the terminal that starts the agent (or the Phase 1 workflow), **before** starting it.

macOS:
```bash
set -a; source infra/langfuse/app.env; set +a
```
Windows:
```powershell
Get-Content infra\langfuse\app.env | ForEach-Object { $n, $v = $_ -split '=', 2; Set-Item "env:$n" $v }
```

The agent's `startup` log line then shows `"tracing": true`. Open http://localhost:3000; the login is in [phase-4/WALKTHROUGH.md](phase-4/WALKTHROUGH.md).

### Shut down

`Ctrl-C` each terminal. To stop the Docker stacks:
- `docker compose -f infra/langfuse/docker-compose.yml down` (add `-v` to delete the trace data)
- `docker compose -f infra/docker-compose.yml down`

## Mac or Windows?

The same code and commands work on both. On Windows:
- the models may run on the CPU, so expect slower replies
- Docker Desktop needs WSL 2

Run the tests anywhere with `uv run pytest -q` inside each service folder.
