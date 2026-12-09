# Run Phase 4 on Windows

This guide covers installing, starting, checking and presenting Phase 4 (observability) on the Windows laptop, step by step, in **PowerShell 7**. Like the Phase 1 guide, every step starts with a **check**, so you only do what's missing.

Phase 4 adds two things to the system you already run:
- **Logs:** every service prints JSON lines carrying the request id. These need nothing new: they're always on.
- **Traces:** a local Langfuse instance in Docker records every node, model call and decision. This needs Docker Desktop with WSL 2.

> **Untested on real Windows.** Nothing in this guide has been run on a Windows machine. The log correlation was verified live on the Mac, and the tracing code with an in-memory exporter in tests. **The Langfuse stack has never been started on any machine** (Docker isn't installed on the Mac either). The steps come from the compose file, the scripts, the Phase 1 Windows guide, and Docker's, Microsoft's and Langfuse's documentation. Expect to be the first person to run them, and note anything that differs.
>
> Unlike Phase 1, this phase needs **administrator rights** once: to turn on WSL 2 and install Docker Desktop.

For the Mac, see [RUN-ON-MAC.md](RUN-ON-MAC.md). For what each piece does and why, see [BUILD-GUIDE.md](BUILD-GUIDE.md). For what to *say* during the demo, see [WALKTHROUGH.md](WALKTHROUGH.md).

## Contents

- [What you're setting up](#what-youre-setting-up)
- [Same commands as the Mac, different shell](#same-commands-as-the-mac-different-shell)
- [Step 1: Get the earlier phases running](#step-1-get-the-earlier-phases-running)
- [Step 2: Run the Phase 4 tests](#step-2-run-the-phase-4-tests)
- [Step 3: Install WSL 2 and Docker Desktop](#step-3-install-wsl-2-and-docker-desktop)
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
- [Where things live on Windows](#where-things-live-on-windows)

---

## What you're setting up

```text
 Pane 4 (you)                       Pane 3                Pane 2                 Pane 1
 Invoke-RestMethod / chat UI ─ X-Request-ID → agent :8010 ─ X-Request-ID → search :8002 ─ X-Request-ID → embedder :8001
                                     │  │                        │                        │
                                     │  └── JSON lines → logs\agent.log  logs\search.log  logs\embedder.log
                                     │
                                     └── spans ──→ Langfuse :3000 (Docker Desktop on WSL 2: web, worker,
                                                                   Postgres, ClickHouse, Redis, MinIO)
 Ollama :11434 (system-tray app) answers the agent's model calls.
```

- Every service listens on `127.0.0.1`, and every Langfuse port is bound to `127.0.0.1`. Nothing is reachable from the network.
- Only the agent and the Phase 1 workflow send traces. Search and the embedder log with the same request id, but send no spans.

### Everything that gets downloaded or installed

| What | Why | How |
|---|---|---|
| uv, Ollama, the two models, the Phase 1–3 services | Everything Phase 4 instruments | The Phase 1, 2 and 3 guides ([Step 1](#step-1-get-the-earlier-phases-running)) |
| `trailmate-observability` | The shared logging, request-id and tracing package | Automatic: `uv sync --all-packages` installs it into the shared `.venv` as a workspace member |
| WSL 2 | The Linux layer Docker Desktop runs its engine in | [Step 3](#step-3-install-wsl-2-and-docker-desktop) (administrator, one restart) |
| Docker Desktop | Runs the Langfuse stack | [Step 3](#step-3-install-wsl-2-and-docker-desktop) (administrator) |
| Six container images: Langfuse v4 web and worker, Postgres 17, ClickHouse, Redis 7.4, MinIO | The Langfuse stack | Automatic on the first `docker compose up` (a few GB; not measured) |

**Time needed:** about 45–60 minutes the first time (WSL, Docker Desktop, a restart, image downloads). After that, starting everything takes about 3 minutes.

### Same commands as the Mac, different shell

Every `uv run …`, `docker …` and `ollama …` command is the same as on the Mac. Only the shell around them differs:

| Task | Mac (zsh) | Windows (PowerShell 7) |
|---|---|---|
| Go to the repo | `cd ~/IterForge/"AI Engineer"/ai-engineering` | `Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering` |
| Load `app.env` | `set -a; source infra/langfuse/app.env; set +a` | the `Get-Content` loop in [Step 7](#step-7-load-the-tracing-variables) |
| Set a variable for one command | `SEARCH_BACKEND=memory uv run …` | `$env:SEARCH_BACKEND = "memory"; uv run …` |
| Show and save output | `… 2>&1 \| tee ../logs/x.log` | `… *>&1 \| Tee-Object ..\logs\x.log` |
| Send a request | `curl …` | `Invoke-RestMethod …` (or `curl.exe`) |
| Which program uses a port | `lsof -nP -iTCP:3000 -sTCP:LISTEN` | `Get-NetTCPConnection -LocalPort 3000 -State Listen` |
| Open a page | `open http://localhost:3000` | `Start-Process http://localhost:3000` |

**Use PowerShell 7**, not Windows PowerShell 5.1 ([Phase 1, Step 0.1](../phase-1/RUN-ON-WINDOWS.md#01-use-powershell-7-in-windows-terminal)). 5.1's `Tee-Object` writes UTF-16 files, which `log_trail.py` can't read. PowerShell 7 writes UTF-8.

---

## Step 1: Get the earlier phases running

Phase 4 instruments services you already run. Do these first, in order:

1. [Phase 1 on Windows](../phase-1/RUN-ON-WINDOWS.md): PowerShell 7, uv, Ollama, the two models.
2. [Phase 2 on Windows](../phase-2/RUN-ON-WINDOWS.md): the embedder, the search index, and search.
3. [Phase 3 on Windows](../phase-3/RUN-ON-WINDOWS.md): the agent.

The short version is in [RUN-PHASES-2-4.md](../RUN-PHASES-2-4.md). This guide uses search's in-memory backend, so you don't need Phase 2's Postgres, but you do need the index file `data\index\chunks.jsonl`.

**If you copy the repo from the Mac as a zip**, leave out every secret and the Mac's logs. Phase 1's zip command excludes `.env` files but not `app.env`. On the Mac:
```bash
cd ~/IterForge/"AI Engineer"
zip -qr ~/Desktop/ai-engineering.zip ai-engineering -x '*/.venv/*' '*/__pycache__/*' '*/.pytest_cache/*' \
  '*/.ruff_cache/*' '*/.mypy_cache/*' '*/.env' '*/app.env' '*.log' '*.DS_Store'
```
This laptop generates its **own** Langfuse secrets in Step 4.

**Check** (from the repo root):
```powershell
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering
Test-Path data\index\chunks.jsonl                          # → True
curl.exe -s http://127.0.0.1:11434/api/version             # → {"version":"…"}
Test-Path infra\langfuse\app.env                           # → False (until Step 4)
```

Every command below runs from `C:\1-PROJECTS\AI-ENGINEERING\ai-engineering` unless it says otherwise.

## Step 2: Run the Phase 4 tests

This proves the instrumentation works, with no Docker and no services:

```powershell
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\trailmate-observability; uv run pytest -q          # → 9 passed
Set-Location ..\trailmate-agent; uv run pytest -q tests\test_observability.py           # → 5 passed
Set-Location ..\trailmate-workflow; uv run pytest -q tests\test_tracing.py              # → 3 passed
Set-Location ..
```

These counts are from the Mac. The same tests should pass here; if one doesn't, that's worth reporting.

## Step 3: Install WSL 2 and Docker Desktop

**Check:**
```powershell
wsl --version              # → WSL version: 2.x …
docker version             # needs both a Client and a Server section
docker compose version     # → Docker Compose version v2.x or newer
```
If all three work, skip to Step 4. If `docker version` shows only a Client, or says it can't connect, Docker Desktop is installed but not running: start it from the Start menu and wait for "Engine running".

### 3.1 Turn on WSL 2 (administrator, one restart)

1. Make sure hardware virtualization is on: **Task Manager → Performance → CPU** should show **Virtualization: Enabled**. If it says Disabled, it has to be switched on in the laptop's UEFI/BIOS settings (ask IT if the laptop is managed).
2. Press the **Windows key**, type `Terminal`, choose **Run as administrator**, and run:
   ```powershell
   wsl --install
   ```
   This installs WSL 2 and a default Linux distribution ([Microsoft's guide](https://learn.microsoft.com/en-us/windows/wsl/install)).
3. Restart Windows. After the restart, a window may ask you to create a Linux user name and password. Any values work; Docker doesn't use them.
4. Run `wsl --version` again in a normal window.

### 3.2 Install Docker Desktop

1. Read [Install Docker Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/) and download the installer for your processor (the Ryzen laptop needs the **x86_64 / AMD64** build).
2. Run it. When asked, keep **Use WSL 2 instead of Hyper-V** selected.
3. When it finishes, sign out and back in (or restart) if it asks.
4. Start **Docker Desktop** from the Start menu, accept the terms, and wait until it shows **Engine running**. You don't need a Docker account.
5. Run the checks again in a **new** Terminal window.

> **Licence:** Docker Desktop is free for personal use, education and small businesses, but larger companies need a paid subscription. Check the terms on Docker's install page against your employer's rules before installing on a work laptop.

**Memory.** With the WSL 2 backend, Docker's memory is set by WSL, not by Docker Desktop's settings ([Docker and WSL](https://docs.docker.com/desktop/features/wsl/)). This laptop has plenty (about 27.7 GB), so the defaults should be fine. If ClickHouse keeps restarting, see [Troubleshooting](#troubleshooting).

## Step 4: Generate the Langfuse secrets (once)

The compose file has no passwords in it. Every secret is a `${VARIABLE}` that you generate on **this** laptop.

**Check:**
```powershell
Test-Path infra\langfuse\.env, infra\langfuse\app.env     # → True True means done: skip this step
```

**Generate them:**
```powershell
uv run --no-project python infra\langfuse\make_env.py
```
It writes two files next to the script and **never prints a secret**. It ends with a line saying it wrote the two files ("secrets not shown"), and a line naming the login email and where the password is.

| File | What's in it | Who reads it |
|---|---|---|
| `infra\langfuse\.env` | Every password and key the stack needs, plus the login user | `docker compose --env-file` |
| `infra\langfuse\app.env` | Only `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL` | The windows that start the agent and the workflow ([Step 7](#step-7-load-the-tracing-variables)) |

**Rules for these files:**
- Both are git-ignored. Never commit them, paste them, copy them to another machine, or show them on screen. (The script's "readable by you only" setting has no effect on Windows; the repo lives in `C:\1-PROJECTS\AI-ENGINEERING`, which other accounts on the laptop can usually read, so keep the laptop single-user or move the repo under your own user folder.)
- **Running the script again is safe.** It refuses to overwrite: the databases store their passwords on first start.
- **To start over** with new secrets: `docker compose -f infra/langfuse/docker-compose.yml down -v` (deletes all trace data), delete both files, then run the script again.

## Step 5: Start Langfuse

Docker Desktop must show **Engine running**. Then:

```powershell
docker compose -f infra/langfuse/docker-compose.yml --env-file infra/langfuse/.env up -d
```

- **The first time**, Docker downloads the six images. That can take several minutes, longer while Windows Defender scans.
- `-d` runs the stack in the background.
- `--env-file` is required. Without it, compose stops with `required variable … is missing a value: run make_env.py`.
- Forward slashes work in these paths on Windows too.

**Check:**
```powershell
docker compose -f infra/langfuse/docker-compose.yml ps
```
Wait until `postgres`, `clickhouse`, `redis` and `minio` show `healthy`, and `langfuse-web` and `langfuse-worker` show `running` (or `Up`). On its first start, Langfuse sets up its databases, which takes a minute or two. To watch it: `docker compose -f infra/langfuse/docker-compose.yml logs -f langfuse-web` (Ctrl + C stops watching, not the stack). Then:
```powershell
Invoke-RestMethod http://localhost:3000/api/public/health
```
This should return an OK status. (Langfuse documents this endpoint; the reply hasn't been seen on any machine yet.)

## Step 6: Log in to Langfuse

1. Open the UI:
   ```powershell
   Start-Process http://localhost:3000
   ```
2. Log in with the user that `make_env.py` created:
   - **Email:** the value of `LANGFUSE_INIT_USER_EMAIL` in `infra\langfuse\.env` (an `example.com` address: a local login, not a real mailbox).
   - **Password:** the value of `LANGFUSE_INIT_USER_PASSWORD` in the same file.

   Open the file to read them (`notepad infra\langfuse\.env`), and close it before you share your screen. Sign-up is disabled, so this is the only user.
3. You should see the **TrailMate** organization with a **trailmate** project. Its API keys are already the ones in `app.env`.

## Step 7: Load the tracing variables

Tracing is **off** unless `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are in the environment of the process. The services read them from the **shell**, not from their own `.env` files. So you load `app.env` in the window that will start the agent, **before** starting it:

```powershell
Get-Content infra\langfuse\app.env | ForEach-Object { $n, $v = $_ -split '=', 2; Set-Item "env:$n" $v }
```

- Each line `NAME=value` is split at the first `=` and set as `$env:NAME` for **this window only**. A new pane needs it again.
- Don't put these in your user's permanent environment variables: they would then reach every program you run.

**Check**, without printing the secret:
```powershell
$env:LANGFUSE_BASE_URL                                     # → http://localhost:3000
if ($env:LANGFUSE_SECRET_KEY) { "secret key is set" }      # → secret key is set
```

## Step 8: Start the services, with logs to files

Each service runs in **its own pane** of Windows Terminal (Alt + Shift + D splits one) and stays running. `Tee-Object` shows the lines *and* writes them to `logs\`, which is git-ignored.

**Once:**
```powershell
New-Item -ItemType Directory -Force C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\logs | Out-Null
```

**Pane 1, the embedder:**
```powershell
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\trailmate-embedder
uv run trailmate-embedder *>&1 | Tee-Object ..\logs\embedder.log
```
Wait for `Application startup complete`.

**Pane 2, search:**
```powershell
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\trailmate-search
$env:SEARCH_BACKEND = "memory"
uv run trailmate-search *>&1 | Tee-Object ..\logs\search.log
```

**Pane 3, the agent**, with the tracing variables loaded first (Step 7), and straight to Ollama:
```powershell
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering
Get-Content infra\langfuse\app.env | ForEach-Object { $n, $v = $_ -split '=', 2; Set-Item "env:$n" $v }
Set-Location trailmate-agent
$env:LITELLM_BASE_URL = "http://127.0.0.1:11434/v1"; $env:LITELLM_API_KEY = "unused"; $env:AGENT_TIER = "qwen3:4b-instruct"
uv run trailmate-agent *>&1 | Tee-Object ..\logs\agent.log
```
Ollama ignores the API key, so any placeholder works. To go through Phase 1's LiteLLM proxy instead, see the [Phase 3 guide](../phase-3/RUN-ON-WINDOWS.md).

**Check the agent's `startup` line.** It must say `"tracing": true`. In pane 4:
```powershell
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering
Select-String -Path logs\agent.log -Pattern '"startup"' | Select-Object -First 1
```
On the Mac, without Langfuse, the real line read:
```json
{"tier": "qwen3:4b-instruct", "tracing": false, "event": "startup", "service": "trailmate-agent", "level": "info", "logger": "trailmate.agent", "timestamp": "2026-11-29T10:46:51.746802Z"}
```
With `app.env` loaded, `"tracing"` must be `true`. If it's `false`, stop the agent (Ctrl + C), redo Step 7 **in that pane**, and start it again.

**Check that each port belongs to the process you just started.** A "restart" that silently failed left old processes on their ports while this phase was built:
```powershell
Get-NetTCPConnection -State Listen -LocalPort 8001, 8002, 8010 |
  Select-Object LocalPort, OwningProcess, @{ n = 'Started'; e = { (Get-Process -Id $_.OwningProcess).StartTime } }
```
Each port should show a process started just now. If one is old, `Stop-Process -Id <OwningProcess>` and start that service again.

For coloured lines while developing, set `$env:LOG_JSON = "false"` (the embedder uses `$env:EMBEDDER_LOG_JSON = "false"`). Don't do that for files you want to trail: Step 10 needs JSON.

## Step 9: Send one request with a known id

Use a **32-character hex id**, so the same string finds both the log lines and the trace. (Other safe ids work for the logs, but their trace id is derived, not equal.) To make your own: `uv run python -c "import uuid; print(uuid.uuid4().hex)"`.

In pane 4:
```powershell
$id = "feedface000000000000000000000001"
$body = @{ message = "an easy waterfall walk where my dog is welcome" } | ConvertTo-Json
$r = Invoke-WebRequest -Method Post -Uri http://127.0.0.1:8010/chat -ContentType "application/json" `
       -Headers @{ "X-Request-ID" = $id } -Body $body
$r.Headers["X-Request-ID"]                     # → feedface000000000000000000000001
($r.Content | ConvertFrom-Json).request_id     # → the same id
```

You can also chat at [http://127.0.0.1:8010](http://127.0.0.1:8010). Each answer's trace panel shows its **Request ID** and, with `app.env` loaded, a **View in Langfuse ↗** link to its trace. The id is also in the `done` event and the `X-Request-ID` response header.

## Step 10: Follow the log trail

```powershell
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\trailmate-observability
uv run python scripts\log_trail.py feedface000000000000000000000001 ..\logs\agent.log ..\logs\search.log ..\logs\embedder.log
Set-Location ..
```

**List the files one by one.** PowerShell doesn't expand `..\logs\*.log` for programs like `uv`, so a wildcard would reach the script as literal text.

You should see something like this real output from the Mac (13 lines for one request): the agent's `agent_step decision=search`, the embedder's `embed` and `rerank`, search's `search query_chars=… results=[…]`, the agent's `tool_call outcome=searched`, `agent_step decision=answer`, then `chat decisions=['search', 'answer'] …` and `http_request … status=200`. The full listing is in [RUN-ON-MAC.md, Step 10](RUN-ON-MAC.md#step-10-follow-the-log-trail).

**What to check:** lines from **all three** services, the decisions in order, and **no user text** anywhere (the query is only `query_chars=…`).

## Step 11: Find the trace in Langfuse

Spans are sent in small batches in the background, so give it a few seconds.

1. In Langfuse, open the **trailmate** project and go to **Tracing** (traces).
2. Search for `feedface000000000000000000000001`. It's the trace id. Or open it directly: `Start-Process http://localhost:3000/project/trailmate/traces/feedface000000000000000000000001`.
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
4. Click **`chat`** and read its **Output**: `decisions`, and `tool_calls` with `tool`, `query` and **`reason`**.
5. **Masking check:** send a second message containing a made-up `you@example.com` address. In its trace, the `receive` span's input shows `[EMAIL]`, and the system prompt shows `[CANARY]`.

## Step 12: Optional: trace the Phase 1 workflow too

In a new pane, load `app.env`, then start the workflow as in the [Phase 1 guide](../phase-1/RUN-ON-WINDOWS.md#step-9-start-everything-for-the-demo):

```powershell
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering
Get-Content infra\langfuse\app.env | ForEach-Object { $n, $v = $_ -split '=', 2; Set-Item "env:$n" $v }
Set-Location trailmate-workflow
uv run uvicorn trailmate_workflow.api:app --host 127.0.0.1 --port 8000 *>&1 | Tee-Object ..\logs\workflow.log
```

It needs Phase 1's LiteLLM proxy for model replies (without it, the model paths use their fallback templates, which still trace fine). Like the agent, its `startup` log line shows `"tracing": true` when the keys are loaded. Its root `chat` span holds the route and the matched rule ids.

## Step 13: Presentation-day checklist

**The day before:**
- [ ] Rehearse [WALKTHROUGH.md](WALKTHROUGH.md) end to end on this laptop, including the Langfuse part. This is the first real Windows run, so leave time for surprises.
- [ ] Pull the images in advance: `docker compose -f infra/langfuse/docker-compose.yml pull`.

**On the day:**
- [ ] Charger, Focus (Do Not Disturb), big terminal text (as in the [Phase 1 checklist](../phase-1/RUN-ON-WINDOWS.md#step-11-presentation-day-checklist)).
- [ ] Docker Desktop shows **Engine running**.
- [ ] Langfuse up and logged in (Steps 5–6). Read the password **before** you share your screen.
- [ ] Fresh start of the three services (Step 8), with **new** log files, and the port check done.
- [ ] The agent's `startup` line shows `"tracing": true`.
- [ ] One warm-up request, so the models are loaded. Replies are slower here than on the Mac ([speed tips](../phase-1/RUN-ON-WINDOWS.md#if-replies-feel-slow)).
- [ ] Your walkthrough id ready: a 32-hex string.

## Step 14: Shut down

1. **Panes 1–3 (and the workflow, if running):** Ctrl + C in each. A clean stop lets the agent send its last spans.
2. **Stop Langfuse**, keeping its data:
   ```powershell
   docker compose -f infra/langfuse/docker-compose.yml down
   ```
3. **Or stop it and delete all trace data** (the Docker volumes):
   ```powershell
   docker compose -f infra/langfuse/docker-compose.yml down -v
   ```
   Your `.env` and `app.env` still work after this: the next `up` creates fresh databases with the same passwords.
4. **Free the memory:** right-click the Docker icon in the system tray and choose **Quit Docker Desktop**. To release WSL's memory too: `wsl --shutdown`.
5. Old logs: delete `logs\*.log` whenever you like. `Tee-Object` without `-Append` overwrites its file on each start.

---

## Troubleshooting

| What you see | What it means, and the fix |
|---|---|
| `"tracing": false` in the agent's `startup` line | `app.env` wasn't loaded in the pane that started the agent. Do [Step 7](#step-7-load-the-tracing-variables) in that pane and restart the agent. Putting `LANGFUSE_*` in `trailmate-agent\.env` doesn't work: tracing reads the process environment. |
| `docker` "is not recognized as a name of a cmdlet…" | Docker Desktop isn't installed, or this window is older than the install. Open a new Terminal window; if it persists, redo [Step 3.2](#32-install-docker-desktop). |
| `error during connect` / `The system cannot find the file specified` (`dockerDesktopLinuxEngine`) | Docker Desktop isn't running. Start it and wait for **Engine running**. |
| Docker Desktop says WSL 2 is missing or needs an update | Run `wsl --update` in an administrator Terminal, then restart Docker Desktop. |
| Docker Desktop says virtualization isn't enabled | Turn it on in the UEFI/BIOS settings ([Step 3.1](#31-turn-on-wsl-2-administrator-one-restart)). |
| `required variable POSTGRES_PASSWORD is missing a value: run make_env.py` | You left out `--env-file infra/langfuse/.env`, or haven't run [Step 4](#step-4-generate-the-langfuse-secrets-once). |
| `.env, app.env already exist in …; not overwriting.` | Not an error: the secrets already exist. |
| `Bind for 127.0.0.1:3000 failed: port is already allocated` | Another program uses the port. `Get-NetTCPConnection -LocalPort 3000 -State Listen` shows its `OwningProcess`; stop it. Same for 3030 and 9190 (MinIO; moved off Langfuse's usual 9090, which other programs often hold). |
| `ports are not available … An attempt was made to access a socket in a way forbidden by its access permissions` | Two causes give this same message. **Another program holds the port on all addresses:** `Get-NetTCPConnection -LocalPort 9190 -State Listen` shows its `OwningProcess` (this is how 9090 was lost to a Java program, so MinIO moved to 9190). **Or Windows reserved a range** that includes 3000, 3030 or 9190 (common with Hyper-V and WSL): `netsh interface ipv4 show excludedportrange protocol=tcp` lists the ranges. To move MinIO, change its `ports` line and `LANGFUSE_S3_MEDIA_UPLOAD_ENDPOINT` together. Changing Langfuse's port means editing three places: the `ports` line and `NEXTAUTH_URL` in the compose file, and `LANGFUSE_BASE_URL` in `app.env`. |
| `clickhouse` or `langfuse-web` keeps restarting | Often too little memory for WSL. Read the reason with `docker compose -f infra/langfuse/docker-compose.yml logs clickhouse`. WSL's memory limit is set in `%UserProfile%\.wslconfig` (see [Docker and WSL](https://docs.docker.com/desktop/features/wsl/)); run `wsl --shutdown` after changing it. |
| Langfuse login fails | Use the email and password from `infra\langfuse\.env`. If you regenerated the files after the first start, the database still has the old user: `down -v`, then `up -d` again. |
| Compose or the databases reject a password that looks right | Untested guess: `make_env.py` writes Windows line endings on Windows. Compose should handle them. If it doesn't, report it, and convert the file to plain `\n` endings (this prints nothing): `uv run --no-project python -c "import pathlib; p = pathlib.Path('infra/langfuse/.env'); p.write_bytes(p.read_bytes().replace(b'\r\n', b'\n'))"`. If the stack had already started with the old file, `down -v` and `up -d` again. |
| The agent logs a Langfuse warning about the server version, or traces never arrive though tracing is on | The SDK is v5 (5.2.0), which needs a Langfuse **server v4, at least 4.59.0**; a v3 server is unsupported ([Langfuse's SDK upgrade notes](https://langfuse.com/docs/observability/sdk/upgrade-path/python-v4-to-v5)). The compose file's default tag `4` tracks the latest v4, so pull it again: `docker compose -f infra/langfuse/docker-compose.yml --env-file infra/langfuse/.env pull`, then `up -d`. If you set `LANGFUSE_IMAGE_TAG` yourself, it must be 4.59.0 or newer. Check what's running with `docker compose -f infra/langfuse/docker-compose.yml images`. |
| No trace found for your id | Did you use a 32-hex id? Wait a few seconds for the batch. Check `"tracing": true`. |
| The log trail stops at the agent | Search or the embedder didn't get the request, or old processes hold their ports. Do the port check in [Step 8](#step-8-start-the-services-with-logs-to-files), and look at the agent's `tool_call` line (`outcome=error` means search was unreachable). |
| `0 lines for request …` | A typo in the id; a wildcard path (list files one by one); a service started with `LOG_JSON=false`; or the logs were written by Windows PowerShell 5.1 in UTF-16. Use PowerShell 7 and restart the services. |
| `UnicodeEncodeError`, or `?` in place of symbols | Do [Phase 1, Step 0.3](../phase-1/RUN-ON-WINDOWS.md#03-make-python-use-utf-8-everywhere-recommended) (`PYTHONUTF8`), then open new windows. |
| Red text in a pane for normal log lines | PowerShell colours a program's stderr output red when you use `*>&1`. Uvicorn and the embedder's progress bars write to stderr. It's harmless: the JSON lines go to stdout. |

## Where things live on Windows

| What | Where |
|---|---|
| The compose file and secret generator | `C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\infra\langfuse\` |
| Your Langfuse secrets (private, git-ignored) | `infra\langfuse\.env`, `infra\langfuse\app.env` |
| Langfuse's data | Docker volumes `…_langfuse_postgres_data`, `…_langfuse_clickhouse_data`, `…_langfuse_clickhouse_logs`, `…_langfuse_minio_data` (`docker volume ls`), stored inside Docker Desktop's WSL disk |
| The Langfuse UI | [http://localhost:3000](http://localhost:3000) |
| Service log files (git-ignored) | `C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\logs\` |
| The log-trail script | `trailmate-observability\scripts\log_trail.py` |
| The shared instrumentation code | `trailmate-observability\src\trailmate_observability\` |
| WSL's memory settings | `%UserProfile%\.wslconfig` |
