# Run Phase 4 on a Mac

This guide covers installing, starting, checking and presenting Phase 4 (observability) on macOS, step by step. Like the Phase 1 guide, every step starts with a **check**, so you only do what's missing.

Phase 4 adds two things to the system you already run:
- **Logs:** every service prints JSON lines carrying the request id. These need nothing new: they're always on.
- **Traces:** a local Langfuse instance in Docker records every node, model call and decision. This needs Docker.

> **This Mac, checked on 2026-11-29:** Apple M5, 16 GB memory, macOS 27.0.1, zsh, Homebrew installed.
> - **Verified here:** the log trail, live, across the agent, search and embedder (real output in [Step 10](#step-10-follow-the-log-trail)). The tracing code, with an in-memory exporter in tests.
> - **Not verified anywhere yet:** Docker is **not installed** on this Mac, and the Langfuse stack has **never been started** on any machine. Steps 3–7 and 11 are written from the compose file, the scripts and Docker's and Langfuse's documentation. Expect to be the first person to run them, and note anything that differs.

For Windows, see [RUN-ON-WINDOWS.md](RUN-ON-WINDOWS.md). For what each piece does and why, see [BUILD-GUIDE.md](BUILD-GUIDE.md). For what to *say* during the demo, see [WALKTHROUGH.md](WALKTHROUGH.md).

## Contents

- [What you're setting up](#what-youre-setting-up)
- [Step 1: Get the earlier phases running](#step-1-get-the-earlier-phases-running)
- [Step 2: Run the Phase 4 tests](#step-2-run-the-phase-4-tests)
- [Step 3: Install Docker](#step-3-install-docker)
- [Step 4: Generate the Langfuse secrets (once)](#step-4-generate-the-langfuse-secrets-once)
- [Step 5: Start Langfuse](#step-5-start-langfuse)
- [Step 6: Log in to Langfuse](#step-6-log-in-to-langfuse)
- [Step 7: Load the tracing variables](#step-7-load-the-tracing-variables)
- [Step 8: Start the services, with logs to files](#step-8-start-the-services-with-logs-to-files)
- [Step 9: Send one request with a known id](#step-9-send-one-request-with-a-known-id)
- [Step 10: Follow the log trail](#step-10-follow-the-log-trail)
- [Step 11: Find the trace in Langfuse](#step-11-find-the-trace-in-langfuse)
- [Step 12: Optional: trace the Phase 1 workflow too](#step-12-optional-trace-the-phase-1-workflow-too)
- [Step 13: Presentation-day checklist](#step-13-presentation-day-checklist)
- [Step 14: Shut down](#step-14-shut-down)
- [Troubleshooting](#troubleshooting)
- [Where things live](#where-things-live)

---

## What you're setting up

```text
 Terminal 4 (you)                  Terminal 3                Terminal 2               Terminal 1
 curl / chat UI  ── X-Request-ID → agent :8010  ── X-Request-ID → search :8002 ── X-Request-ID → embedder :8001
                                    │  │                         │                         │
                                    │  └── JSON lines → logs/agent.log   logs/search.log   logs/embedder.log
                                    │
                                    └── spans ──→  Langfuse :3000  (Docker: web, worker, Postgres,
                                                                    ClickHouse, Redis, MinIO)
 Ollama :11434 (menu-bar app) answers the agent's model calls.
```

- Every service listens on `127.0.0.1`, and every Langfuse port is bound to `127.0.0.1`. Nothing is reachable from the network.
- Only the agent and the Phase 1 workflow send traces. Search and the embedder log with the same request id, but send no spans.

### Everything that gets downloaded or installed

| What | Why | How | On this Mac |
|---|---|---|---|
| uv, Ollama, the two models, the Phase 1–3 services | Everything Phase 4 instruments | The Phase 1, 2 and 3 guides ([Step 1](#step-1-get-the-earlier-phases-running)) | ✅ |
| `trailmate-observability` | The shared logging, request-id and tracing package | Automatic: `uv sync --all-packages` installs it into the shared `.venv` as a workspace member | ✅ |
| Docker (Docker Desktop **or** Colima) | Runs the Langfuse stack | [Step 3](#step-3-install-docker) | ❌ not installed |
| Six container images: Langfuse v4 web and worker, Postgres 17, ClickHouse, Redis 7.4, MinIO | The Langfuse stack | Automatic on the first `docker compose up` (a few GB; not measured) | ❌ |
| A browser | The Langfuse UI and the agent's chat page | Already there | ✅ |

**Time needed:** about 30–45 minutes the first time (mostly the Docker install and image downloads). After that, starting everything takes about 3 minutes.

---

## Step 1: Get the earlier phases running

Phase 4 instruments services you already run. Do these first, in order, and stop when each one's checks pass:

1. [Phase 1 on a Mac](../phase-1/RUN-ON-MAC.md): uv, Ollama, `llama3.2:1b` and `qwen3:4b-instruct`.
2. [Phase 2 on a Mac](../phase-2/RUN-ON-MAC.md): the embedder, the search index, and search.
3. [Phase 3 on a Mac](../phase-3/RUN-ON-MAC.md): the agent.

The short version of all three is in [RUN-PHASES-2-4.md](../RUN-PHASES-2-4.md). This guide uses search's in-memory backend (`SEARCH_BACKEND=memory`), so you don't need Phase 2's Postgres. You do need the index file, `data/index/chunks.jsonl`, built once with `trailmate-ingest`.

**Check** (from the repo root):
```bash
cd ~/IterForge/"AI Engineer"/ai-engineering
ls data/index/chunks.jsonl                       # → data/index/chunks.jsonl
curl -s http://127.0.0.1:11434/api/version       # → {"version":"…"}  (Ollama is running)
```

Every command below runs from the repo root, `~/IterForge/AI Engineer/ai-engineering`, unless it says otherwise.

## Step 2: Run the Phase 4 tests

This proves the instrumentation works, with no Docker and no services.

```bash
(cd trailmate-observability && uv run pytest -q)                          # → 9 passed
(cd trailmate-agent && uv run pytest -q tests/test_observability.py)      # → 5 passed
(cd trailmate-workflow && uv run pytest -q tests/test_tracing.py)         # → 3 passed
```

Real output on this Mac:
```text
9 passed in 0.14s
5 passed in 0.56s
3 passed in 0.12s
```

The tracing tests capture the real Langfuse SDK's spans in memory and check that each node is a span, that the trace id is the request id, that the agent's decisions and reasons are on the root span, and that no email or canary survives the mask.

## Step 3: Install Docker

Langfuse runs as six containers. You need a container runtime that provides the `docker` and `docker compose` commands. Choose **one** of the two options.

**Check:**
```bash
docker version            # needs both a Client and a Server section
docker compose version    # → Docker Compose version v2.x or newer
```
If both work, skip to Step 4. `command not found` means Docker isn't installed. `Cannot connect to the Docker daemon` means it's installed but not running: open Docker Desktop, or run `colima start`.

### Option A: Docker Desktop (simplest)

1. Read [Install Docker Desktop on Mac](https://docs.docker.com/desktop/setup/install/mac-install/) and download the build for **Apple silicon**.
2. Open the `.dmg` and drag **Docker** into **Applications**. Open it from Applications and accept the terms.
3. Wait for the whale icon in the menu bar to show that Docker is running.
4. Give it enough memory: **Settings → Resources → Memory**. The Langfuse stack includes ClickHouse, and Ollama's models also need about 4 GB. Around 6 GB for Docker is a reasonable start on a 16 GB Mac (a suggestion, not measured).
5. Run the check again.

> **Licence:** Docker Desktop is free for personal use, education and small businesses, but larger companies need a paid subscription. Check the terms on Docker's install page against your employer's rules. If that's a problem, use Option B.

### Option B: Colima (free, command line only)

[Colima](https://github.com/abiosoft/colima) runs a small Linux VM with a Docker engine inside, and the regular `docker` command talks to it.

```bash
brew install colima docker docker-compose
```

- After `docker-compose` installs, Homebrew prints a **caveat** explaining how to let `docker compose` (with a space) find the plugin. Follow exactly what it prints.
- Start the VM with enough room for Langfuse (a suggested size, not measured):
  ```bash
  colima start --cpu 4 --memory 6
  ```
- Run the check again.

Colima doesn't start by itself after a reboot. Run `colima start` again when you need it (it remembers the size).

## Step 4: Generate the Langfuse secrets (once)

The compose file has no passwords in it. Every secret is a `${VARIABLE}` that you generate on **your** machine.

**Check:**
```bash
ls infra/langfuse/.env infra/langfuse/app.env
```
If both exist, skip this step. `No such file or directory` means do it.

**Generate them:**
```bash
uv run --no-project python infra/langfuse/make_env.py
```
It writes two files next to the script and **never prints a secret**. It ends with a line saying it wrote the two files ("secrets not shown"), and a line naming the login email and where the password is.

| File | What's in it | Who reads it |
|---|---|---|
| `infra/langfuse/.env` | Every password and key the stack needs: Postgres, ClickHouse, Redis, MinIO, encryption, the project's API keys, the login user | `docker compose --env-file` |
| `infra/langfuse/app.env` | Only `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL` | The terminals that start the agent and the workflow ([Step 7](#step-7-load-the-tracing-variables)) |

**Rules for these files:**
- Both are git-ignored and readable by your user only. Never commit them, paste them, or show them on screen.
- **Running the script again is safe.** It refuses to overwrite: the databases store their passwords on first start, so new passwords would lock the stack out of its own data.
- **To start over** with new secrets: `docker compose -f infra/langfuse/docker-compose.yml down -v` (deletes all trace data), delete both files, then run the script again.

## Step 5: Start Langfuse

```bash
docker compose -f infra/langfuse/docker-compose.yml --env-file infra/langfuse/.env up -d
```

- **The first time**, Docker downloads the six images. That can take several minutes.
- `-d` runs the stack in the background. It keeps running when you close the terminal.
- `--env-file` is required. Without it, compose stops with `required variable … is missing a value: run make_env.py`.

**Check:**
```bash
docker compose -f infra/langfuse/docker-compose.yml ps
```
Wait until `postgres`, `clickhouse`, `redis` and `minio` show `healthy`, and `langfuse-web` and `langfuse-worker` show `running` (or `Up`). On its first start, Langfuse sets up its databases, which takes a minute or two. To watch it:
```bash
docker compose -f infra/langfuse/docker-compose.yml logs -f langfuse-web     # Ctrl + C stops watching, not the stack
```
Then:
```bash
curl -s http://localhost:3000/api/public/health
```
This should return a small JSON reply with an OK status. (Langfuse documents this endpoint; the exact reply hasn't been seen on this machine.)

## Step 6: Log in to Langfuse

1. Open the UI:
   ```bash
   open http://localhost:3000
   ```
2. Log in with the user that `make_env.py` created:
   - **Email:** the value of `LANGFUSE_INIT_USER_EMAIL` in `infra/langfuse/.env` (an `example.com` address: it's a local login, not a real mailbox).
   - **Password:** the value of `LANGFUSE_INIT_USER_PASSWORD` in the same file.

   Open the file in an editor to read them (`open -e infra/langfuse/.env`), and close it before you share your screen. Sign-up is disabled, so this is the only user.
3. You should see the **TrailMate** organization with a **trailmate** project. Its API keys already exist: they're the ones in `app.env`. There's nothing to configure.

## Step 7: Load the tracing variables

Tracing is **off** unless `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are in the environment of the process. The services read them from the **shell**, not from their own `.env` files. So you load `app.env` in the terminal that will start the agent, **before** starting it:

```bash
set -a; source infra/langfuse/app.env; set +a
```

- `set -a` marks every variable defined next for export, `source` reads the file into this shell, and `set +a` turns exporting off again.
- It only affects **this terminal**. A new tab needs it again.

**Check**, without printing the secret:
```bash
echo "$LANGFUSE_BASE_URL"                     # → http://localhost:3000
echo "${LANGFUSE_SECRET_KEY:+secret key is set}"   # → secret key is set
```

## Step 8: Start the services, with logs to files

Each service runs in **its own terminal tab** (Cmd + T) and stays running. `tee` shows the log lines in the tab *and* writes them to `logs/`, which is git-ignored (`*.log`).

**Once:**
```bash
mkdir -p logs
```

**Tab 1, the embedder:**
```bash
cd ~/IterForge/"AI Engineer"/ai-engineering/trailmate-embedder
uv run trailmate-embedder 2>&1 | tee ../logs/embedder.log
```
Wait for `Application startup complete`.

**Tab 2, search:**
```bash
cd ~/IterForge/"AI Engineer"/ai-engineering/trailmate-search
SEARCH_BACKEND=memory uv run trailmate-search 2>&1 | tee ../logs/search.log
```

**Tab 3, the agent**, with the tracing variables loaded first (Step 7), and straight to Ollama:
```bash
cd ~/IterForge/"AI Engineer"/ai-engineering
set -a; source infra/langfuse/app.env; set +a
cd trailmate-agent
LITELLM_BASE_URL=http://127.0.0.1:11434/v1 LITELLM_API_KEY=unused AGENT_TIER=qwen3:4b-instruct \
  uv run trailmate-agent 2>&1 | tee ../logs/agent.log
```
Ollama ignores the API key, so any placeholder works. To go through Phase 1's LiteLLM proxy instead, see the [Phase 3 guide](../phase-3/RUN-ON-MAC.md).

**Check the agent's `startup` line.** It must say `"tracing": true`. In a fourth tab:
```bash
cd ~/IterForge/"AI Engineer"/ai-engineering
grep -m1 '"startup"' logs/agent.log
```
On this Mac, without Langfuse, the real line reads:
```json
{"tier": "qwen3:4b-instruct", "tracing": false, "event": "startup", "service": "trailmate-agent", "level": "info", "logger": "trailmate.agent", "timestamp": "2026-11-29T10:46:51.746802Z"}
```
With `app.env` loaded, `"tracing"` must be `true`. If it's `false`, stop the agent (Ctrl + C), redo Step 7 **in that tab**, and start it again.

**Check that each port belongs to the process you just started.** A "restart" that silently failed left old processes on their ports while this phase was built:
```bash
lsof -nP -iTCP -sTCP:LISTEN | grep -E ':(8001|8002|8010) '
```
Each port should show one Python process, started just now. If you see an old one, `kill <PID>` and start that service again.

For coloured, human-friendly lines while developing, start a service with `LOG_JSON=false` (the embedder uses `EMBEDDER_LOG_JSON=false`). Don't do that for files you want to trail: Step 10 needs JSON.

## Step 9: Send one request with a known id

Use a **32-character hex id**, so the same string finds both the log lines and the trace. (Other safe ids work for the logs, but their trace id is derived from them, not equal to them.) To make your own: `uv run python -c "import uuid; print(uuid.uuid4().hex)"`.

In tab 4:
```bash
curl -s -i http://127.0.0.1:8010/chat -H 'content-type: application/json' \
  -H 'X-Request-ID: feedface000000000000000000000001' \
  -d '{"message":"an easy waterfall walk where my dog is welcome"}'
```

- `-i` shows the response headers. Look for `x-request-id: feedface000000000000000000000001`: the agent reused your id.
- The JSON body's `request_id` is the same id.
- You can also chat at [http://127.0.0.1:8010](http://127.0.0.1:8010). Each answer's trace panel shows its **Request ID** and, with `app.env` loaded, a **View in Langfuse ↗** link to its trace. The id is also in the `done` event and the `X-Request-ID` response header.

## Step 10: Follow the log trail

```bash
cd trailmate-observability
uv run python scripts/log_trail.py feedface000000000000000000000001 ../logs/agent.log ../logs/search.log ../logs/embedder.log
cd ..
```

(`../logs/*.log` works too in zsh.) Real output from this Mac for one request (id `demo0000000000000000000000000004`):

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
10:46:58.421  trailmate-agent     chat  thread_id=… route=agent decisions=['search', 'answer'] searches=1 … nodes=['receive', 'input_guardrail', 'agent', 'tools', 'agent', 'output_guardrail', 'respond'] total_ms=6213.9
10:46:58.422  trailmate-agent     http_request  method=POST path=/chat status=200 duration_ms=6222.7

13 lines for request demo0000000000000000000000000004
```

**What to check:** lines from **all three** services, the decisions in order (`search`, then `answer`), and **no user text** anywhere (the query is only `query_chars=25`). If the trail stops at the agent, see [Troubleshooting](#troubleshooting).

A plain `grep feedface000000000000000000000001 logs/*.log` finds the same lines, but per file and as raw JSON. The script puts them in one timeline.

## Step 11: Find the trace in Langfuse

Spans are sent in small batches in the background, so give it a few seconds.

1. In Langfuse, open the **trailmate** project and go to **Tracing** (traces) in the left sidebar.
2. Search for `feedface000000000000000000000001`. It's the trace id. You can also open the trace directly: `http://localhost:3000/project/trailmate/traces/feedface000000000000000000000001` (the project id is `trailmate`).
3. **What you should see** (from the tests; not yet seen in the UI):
   ```text
   chat                 the root; its Output holds the decisions
   └── graph
       ├── receive
       ├── input_guardrail
       ├── agent        with a generation inside: model, prompt, tool call, tokens
       ├── tools
       ├── agent        with a generation inside
       ├── output_guardrail
       └── respond
   ```
4. Click **`chat`** and read its **Output**: `decisions`, and `tool_calls` with `tool`, `query` and **`reason`**. That's "what the agent decided, and why", without any code.
5. **Masking check:** send a second message containing a made-up `you@example.com` address. In its trace, the `receive` span's input shows `[EMAIL]`, and the system prompt in each generation shows `[CANARY]`.

If no trace appears, check the agent's `startup` line first ([Step 8](#step-8-start-the-services-with-logs-to-files)), then [Troubleshooting](#troubleshooting).

## Step 12: Optional: trace the Phase 1 workflow too

The Phase 1 service is instrumented the same way. In a new tab, load `app.env`, then start it as in the [Phase 1 guide](../phase-1/RUN-ON-MAC.md#step-11-start-everything-for-the-demo):

```bash
cd ~/IterForge/"AI Engineer"/ai-engineering
set -a; source infra/langfuse/app.env; set +a
cd trailmate-workflow
uv run uvicorn trailmate_workflow.api:app --host 127.0.0.1 --port 8000 2>&1 | tee ../logs/workflow.log
```

It needs Phase 1's LiteLLM proxy for model replies (without it, the model paths use their fallback templates, which still trace fine). Like the agent, its `startup` log line shows `"tracing": true` when the keys are loaded. Its root `chat` span holds the route and the matched rule ids: the deterministic counterpart to the agent's `reason`.

## Step 13: Presentation-day checklist

**The day before:**
- [ ] Rehearse [WALKTHROUGH.md](WALKTHROUGH.md) end to end, including the Langfuse part.
- [ ] Pull the images in advance (`docker compose -f infra/langfuse/docker-compose.yml pull`), so nothing downloads on the day.

**On the day:**
- [ ] Charger, Do Not Disturb, big terminal text (as in the [Phase 1 checklist](../phase-1/RUN-ON-MAC.md#step-13-presentation-day-checklist)).
- [ ] Docker running (`docker version` shows a Server).
- [ ] Langfuse up and logged in (Steps 5–6). Read the password **before** you share your screen.
- [ ] Fresh start of the three services (Step 8), with **new** log files, and the port check done.
- [ ] `grep -m1 '"startup"' logs/agent.log` shows `"tracing": true`.
- [ ] One warm-up request (any message), so the models are loaded.
- [ ] Your walkthrough id ready: a 32-hex string.

## Step 14: Shut down

1. **Tabs 1–3 (and the workflow, if running):** Ctrl + C in each. A clean stop lets the agent send its last spans (`tracer.shutdown()` runs on the way out).
2. **Stop Langfuse**, keeping its data:
   ```bash
   docker compose -f infra/langfuse/docker-compose.yml down
   ```
3. **Or stop it and delete all trace data** (the Docker volumes):
   ```bash
   docker compose -f infra/langfuse/docker-compose.yml down -v
   ```
   Your `.env` and `app.env` still work after this: the next `up` creates fresh databases with the same passwords. Only delete those files when you want new secrets (see Step 4).
4. **Free the memory:** quit Docker Desktop from its menu-bar icon, or run `colima stop`.
5. Old logs: delete `logs/*.log` whenever you like. Starting a service with `tee` (without `-a`) overwrites its file.

---

## Troubleshooting

| What you see | What it means, and the fix |
|---|---|
| `"tracing": false` in the agent's `startup` line | `app.env` wasn't loaded in the tab that started the agent. Do [Step 7](#step-7-load-the-tracing-variables) in that tab and restart the agent. Putting `LANGFUSE_*` in `trailmate-agent/.env` doesn't work: tracing reads the shell's environment. |
| `docker: command not found` | Docker isn't installed: [Step 3](#step-3-install-docker). With Colima, check that `brew install docker` ran. |
| `Cannot connect to the Docker daemon` | Docker isn't running: open Docker Desktop, or `colima start`. |
| `docker: 'compose' is not a docker command` (Colima) | The compose plugin isn't linked. Redo the caveat Homebrew printed for `docker-compose`, then `docker compose version`. |
| `required variable POSTGRES_PASSWORD is missing a value: run make_env.py` | You left out `--env-file infra/langfuse/.env`, or haven't run [Step 4](#step-4-generate-the-langfuse-secrets-once). |
| `.env, app.env already exist in …; not overwriting.` | Not an error: the secrets already exist. To replace them, see Step 4's "start over". |
| `port is already allocated` / `address already in use` for 3000, 3030 or 9190 (MinIO; moved off Langfuse's usual 9090, which other programs often hold) | Another program uses that port (3000 is a common dev-server port). `lsof -nP -iTCP:3000 -sTCP:LISTEN` shows which. Stop it. Changing Langfuse's port means editing three places: the `ports` line and `NEXTAUTH_URL` in the compose file, and `LANGFUSE_BASE_URL` in `app.env`. |
| `clickhouse` or `langfuse-web` keeps restarting | Usually too little memory for the Docker VM. Raise it (Docker Desktop: Settings → Resources; Colima: `colima stop`, then `colima start --cpu 4 --memory 8`). Read the reason with `docker compose -f infra/langfuse/docker-compose.yml logs clickhouse`. |
| Langfuse login fails | Use the email and password from `infra/langfuse/.env`. If you regenerated the files after the first start, the database still has the old user and passwords: `down -v`, then `up -d` again. |
| The agent logs a Langfuse warning about the server version, or traces never arrive though tracing is on | The SDK is v5 (5.2.0 here), which needs a Langfuse **server v4, at least 4.59.0**; a v3 server is unsupported ([Langfuse's SDK upgrade notes](https://langfuse.com/docs/observability/sdk/upgrade-path/python-v4-to-v5)). The compose file's default tag `4` tracks the latest v4, so pull it again: `docker compose -f infra/langfuse/docker-compose.yml --env-file infra/langfuse/.env pull`, then `up -d`. If you set `LANGFUSE_IMAGE_TAG` yourself, it must be 4.59.0 or newer. Check what's running with `docker compose -f infra/langfuse/docker-compose.yml images`. |
| No trace found for your id | Did you use a 32-hex id? Other ids get a derived trace id; filter by the `request_id` metadata instead, or use a hex id. Wait a few seconds for the batch to send. Check `"tracing": true`. |
| The log trail stops at the agent (no `search` or `embed` lines) | Search or the embedder didn't get the request, or old processes hold their ports. Run the port check in [Step 8](#step-8-start-the-services-with-logs-to-files), and look at the agent's `tool_call` line: `outcome=error` means search was unreachable. |
| `0 lines for request …` | A typo in the id, the wrong file paths, or a service started with `LOG_JSON=false` (console lines aren't JSON). |
| Lines starting with `Batches: 100%` in `embedder.log` | The embedding library's progress bar. Harmless: `log_trail.py` skips non-JSON lines. |
| `HTTP Request: POST http://127.0.0.1:11434/…` lines in the agent's trail | The model client's HTTP library logging each call. They carry the id too, and hold no user text. |

## Where things live

| What | Where |
|---|---|
| The compose file and secret generator | `infra/langfuse/docker-compose.yml`, `infra/langfuse/make_env.py` |
| Your Langfuse secrets (private, git-ignored) | `infra/langfuse/.env`, `infra/langfuse/app.env` |
| Langfuse's data | Docker volumes `…_langfuse_postgres_data`, `…_langfuse_clickhouse_data`, `…_langfuse_clickhouse_logs`, `…_langfuse_minio_data` (`docker volume ls`) |
| The Langfuse UI | [http://localhost:3000](http://localhost:3000) |
| Service log files (git-ignored) | `logs/agent.log`, `logs/search.log`, `logs/embedder.log`, `logs/workflow.log` |
| The log-trail script | `trailmate-observability/scripts/log_trail.py` |
| The shared instrumentation code | `trailmate-observability/src/trailmate_observability/` |
| Colima's VM (Option B) | `~/.colima` |
