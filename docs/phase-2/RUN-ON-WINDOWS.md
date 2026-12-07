# Run TrailMate search on Windows (Phase 2)

This guide covers installing, checking, and presenting the Phase 2 project on the Windows laptop, step by step, in **PowerShell 7**.

> **This guide has never been tested on a real Windows machine.** It was written on the Mac, from the project's files and the Mac runs. What *was* checked: every Python package the three services need is locked with a ready-made Windows build for Python 3.14 (including PyTorch, numpy and the psycopg binary), so nothing needs a C compiler. Everything else (the commands, the outputs shown, Docker Desktop with WSL 2) is expected behaviour, not observed behaviour. Rehearse the whole guide once on the laptop before you present, and note anything that differs.
>
> Docker was never run on the Mac either, so the pgvector step ([Step 9](#step-9-pgvector-with-docker)) is untested on **both** machines.

For the Mac, see [RUN-ON-MAC.md](RUN-ON-MAC.md). For what to *say* during the demo, see [walkthrough.md](walkthrough.md). For how it all works, see [BUILD-GUIDE.md](BUILD-GUIDE.md).

## Contents

- [What you're setting up](#what-youre-setting-up)
- [Same commands as the Mac, different shell](#same-commands-as-the-mac-different-shell)
- [Step 0: The Phase 1 basics](#step-0-the-phase-1-basics)
- [Step 1: Copy the project from the Mac](#step-1-copy-the-project-from-the-mac)
- [Step 2: Install the Python packages and run the tests](#step-2-install-the-python-packages-and-run-the-tests)
- [Step 3: Start the embedder](#step-3-start-the-embedder)
- [Step 4: Build the search index (JSONL)](#step-4-build-the-search-index-jsonl)
- [Step 5: Start the search service (no Docker)](#step-5-start-the-search-service-no-docker)
- [Step 6: Run the evaluation](#step-6-run-the-evaluation)
- [Step 7: Install JDK 21](#step-7-install-jdk-21)
- [Step 8: Run the Java tests](#step-8-run-the-java-tests)
- [Step 9: pgvector with Docker](#step-9-pgvector-with-docker)
- [Step 10: Start everything for the demo](#step-10-start-everything-for-the-demo)
- [Step 11: The demo commands](#step-11-the-demo-commands)
- [Step 12: Presentation-day checklist](#step-12-presentation-day-checklist)
- [Step 13: Stop everything](#step-13-stop-everything)
- [Troubleshooting](#troubleshooting)
- [Where things live on Windows](#where-things-live-on-windows)

---

## What you're setting up

```text
 Terminal pane 3                trailmate-search          trailmate-embedder        Hugging Face models
 Invoke-RestMethod / eval    →  127.0.0.1:8002        →   127.0.0.1:8001        →   all-MiniLM-L6-v2 (vectors)
                                Terminal pane 2            Terminal pane 1           ms-marco-MiniLM-L-6-v2 (rerank)
                                reads data\index\  (memory backend)
                                 or Postgres :5433 (pgvector backend, needs Docker Desktop + WSL 2)

 Optional pane 4: trailmate-search-java on 127.0.0.1:8003 (needs JDK 21 and pgvector)
```

- **The embedder** turns text into vectors and reranks candidates. It loads both models once.
- **The ingest job** (run once, not a server) turns the 16 trail files into 51 chunks with vectors.
- **The search service** answers `POST /search`. Without Docker it reads the JSONL index; with Docker it reads Postgres + pgvector.
- **The Java service** has the same contract, but reads only from pgvector.

**Phase 2 needs no Ollama and no LiteLLM.** The models run inside the embedder, on the CPU, so the laptop's graphics chip doesn't matter here.

### Everything that gets downloaded or installed

| What | Why | How it gets installed | Admin rights? |
|---|---|---|---|
| PowerShell 7, Windows Terminal, winget, uv | The shell, the installer, Python and packages | [Phase 1, Steps 0 and 2](../phase-1/RUN-ON-WINDOWS.md#step-0-prepare-windows-one-time) | No |
| Python 3.14 and the packages (FastAPI, sentence-transformers, PyTorch ~127 MB, numpy, psycopg, …) | Run the three Python projects | Automatic: `uv sync --all-packages` ([Step 2](#step-2-install-the-python-packages-and-run-the-tests)) | No |
| The two models (about 180 MB) | Vectors and reranking | Automatic: the embedder's first start | No |
| JDK 21 | Compiles and runs the Java service | [Step 7](#step-7-install-jdk-21) | The MSI installer asks |
| Gradle 9.9.2 and the Java libraries | Build the Java service | Automatic: `.\gradlew.bat` | No |
| WSL 2 and Docker Desktop | Run Postgres + pgvector | [Step 9](#step-9-pgvector-with-docker) (optional) | **Yes**, and a restart |

**Time needed:** about 30 minutes the first time without Docker, plus 20–30 minutes for WSL 2 and Docker Desktop.

### Same commands as the Mac, different shell

Every `uv run …` command is the same as on the Mac. Only the shell around them differs:

| Task | Mac (zsh) | Windows (PowerShell 7) |
|---|---|---|
| Go to the repo root | `cd ~/IterForge/"AI Engineer"/ai-engineering` | `Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering` |
| Set a variable for one command | `SEARCH_BACKEND=memory uv run trailmate-search` | `$env:SEARCH_BACKEND = "memory"; uv run trailmate-search` (it stays set in that pane) |
| Remove it | `unset SEARCH_BACKEND` | `Remove-Item Env:SEARCH_BACKEND` |
| Send a JSON request | `curl -s -X POST … -d '{…}'` | `Invoke-RestMethod -Method Post -Uri … -ContentType 'application/json' -Body '{…}'` |
| Pretty-print JSON | `… \| python3 -m json.tool` | `… \| ConvertTo-Json -Depth 5` |
| First / last lines | `head -8` / `tail -1` | `Select-Object -First 8` / `Select-Object -Last 1` |
| Gradle | `./gradlew test` | `.\gradlew.bat test` (the `.\` is required) |
| Which program uses port 8002 | `lsof -nP -iTCP:8002 -sTCP:LISTEN` | `Get-NetTCPConnection -LocalPort 8002 -State Listen` |

---

## Step 0: The Phase 1 basics

Phase 2 reuses Phase 1's setup. Follow these steps in [the Phase 1 Windows guide](../phase-1/RUN-ON-WINDOWS.md), and skip the rest of that guide:

- [Step 0: Prepare Windows](../phase-1/RUN-ON-WINDOWS.md#step-0-prepare-windows-one-time): PowerShell 7 in Windows Terminal, winget, **`PYTHONUTF8=1`** (the evaluation prints `·` and the chunks contain `—`), and a project folder at `C:\1-PROJECTS\AI-ENGINEERING` outside OneDrive.
- [Step 2: Install uv](../phase-1/RUN-ON-WINDOWS.md#step-2-install-uv). uv also installs Python 3.14 for you.

You **don't** need Phase 1's Ollama, models, `.env` key or LiteLLM proxy for Phase 2.

**Check:**
```powershell
$PSVersionTable.PSVersion.Major      # → 7
uv --version                         # → uv 0.13.x or newer
$env:PYTHONUTF8                      # → 1
```

## Step 1: Copy the project from the Mac

Phase 2 spans several folders, and the embedder and search import a sibling folder (`trailmate-observability`), so copy the **whole repo**. Leave out anything machine-specific: Python environments, Java build output, and every `.env` (your private keys and passwords; this laptop makes its own).

**On the Mac**, in Terminal:
```bash
cd ~/IterForge/"AI Engineer"
zip -qr ~/Desktop/ai-engineering.zip ai-engineering \
  -x '*/.venv/*' '*/__pycache__/*' '*/.pytest_cache/*' '*/.ruff_cache/*' '*/.mypy_cache/*' \
     '*/build/*' '*/.gradle/*' '*/.env' '*.DS_Store'
ls -lh ~/Desktop/ai-engineering.zip
```

Move the zip to the laptop (USB stick, OneDrive, Teams). It contains no secrets.

**On Windows**, in PowerShell. If you already have a Phase 1 copy, keep its key first, as in [Phase 1's update steps](../phase-1/RUN-ON-WINDOWS.md#updating-the-copy-after-changes-on-the-mac):
```powershell
Expand-Archive -Path "$HOME\Downloads\ai-engineering.zip" -DestinationPath C:\1-PROJECTS\AI-ENGINEERING -Force
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering
Get-ChildItem -Name
```
You should see `data`, `docs`, `infra`, `trailmate-embedder`, `trailmate-ingest`, `trailmate-observability`, `trailmate-search`, `trailmate-search-java`, and the other phases' folders. There's **no** `infra\.env` yet.

**Every command from here on starts in `C:\1-PROJECTS\AI-ENGINEERING\ai-engineering`** unless it says otherwise.

**Optional shortcut:** typing `ae` in any new pane jumps to the repo root.
```powershell
if (-not (Test-Path $PROFILE)) { New-Item -ItemType File -Force $PROFILE | Out-Null }
Add-Content $PROFILE 'function ae { Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering }'
```

## Step 2: Install the Python packages and run the tests

```powershell
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering
uv sync --all-packages      # one shared .venv for all six Python services
```

- All the services share the repo root's `.venv` (a uv workspace). Always sync with `--all-packages`: a plain `uv sync` inside one service folder removes the other services' packages.

- The embedder is the big one: PyTorch and sentence-transformers. Allow 3–10 minutes the first time; Windows Defender scanning the new files makes it slower.
- Every package comes as a ready-made Windows build, so you don't need Visual Studio.

**Run the tests.** None of them needs a model, a server or a database:
```powershell
Set-Location trailmate-embedder; uv run pytest -q; Set-Location ..   # → 12 passed, 2 skipped
Set-Location trailmate-ingest;   uv run pytest -q; Set-Location ..   # → 13 passed
Set-Location trailmate-search;   uv run pytest -q; Set-Location ..   # → 14 passed
```

These are the Mac's numbers. If Windows differs, look at which test fails before going further.

## Step 3: Start the embedder

Split Windows Terminal into panes with **Alt + Shift + D** (move between them with **Alt + arrow keys**).

**Pane 1:**
```powershell
ae          # or: Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering
Set-Location trailmate-embedder
uv run trailmate-embedder
```

- **The first start downloads both models** (about 180 MB) into `%USERPROFILE%\.cache\huggingface\hub`. It needs the internet once.
- You may see a warning that the Hugging Face cache "uses symlinks" that your machine doesn't support. It's harmless: files are copied instead, using a little more disk.
- It's ready when it logs `Application startup complete`. For coloured lines instead of JSON, set `$env:EMBEDDER_LOG_JSON = "false"` before starting it.
- If **Windows Security** asks whether to allow Python on networks, **Cancel** is fine: everything stays on `127.0.0.1`.

**Check** (pane 3):
```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
```
Expect `status ok`, `model sentence-transformers/all-MiniLM-L6-v2`, `dimensions 384`, and the reranker's name.

## Step 4: Build the search index (JSONL)

Once, and again after any change to the trail files. Needs the embedder from Step 3.

**Pane 2:**
```powershell
ae; Set-Location trailmate-ingest
uv run trailmate-ingest --dry-run          # → 16 trails -> 51 chunks, then one line per chunk
uv run trailmate-ingest --target jsonl     # → embedded 51 chunks …, wrote …\data\index\chunks.jsonl …
```

## Step 5: Start the search service (no Docker)

**Pane 2:**
```powershell
ae; Set-Location trailmate-search
$env:SEARCH_BACKEND = "memory"
uv run trailmate-search
```
Wait for `Application startup complete`. It listens on `127.0.0.1:8002`.

**Check (pane 3):**
```powershell
Invoke-RestMethod http://127.0.0.1:8002/health          # backend memory, chunks 51
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8002/search -ContentType 'application/json' `
  -Body '{"query":"easy walk past old ruins","k":3}' | ConvertTo-Json -Depth 5
```
The first result should be `old-mill-loop`, score `8.2173`, as on the Mac.

Without `SEARCH_BACKEND=memory`, startup stops with `SEARCH_BACKEND=pgvector needs DATABASE_URL (or use =memory)`.

## Step 6: Run the evaluation

**Pane 3:**
```powershell
ae; Set-Location trailmate-search
uv run trailmate-search-eval --url http://127.0.0.1:8002
```
The last line should read:
```text
hit@1 10/10 · hit@3 10/10 · near-duplicate pairs 5/6
```

And without reranking (in-process; needs only the embedder and the index):
```powershell
$env:RERANK = "false"; uv run trailmate-search-eval | Select-Object -Last 1; Remove-Item Env:RERANK
# → hit@1 6/10 · hit@3 10/10 · near-duplicate pairs 4/6
```

If you see `?` instead of `·`, do Phase 1's [Step 0.3 (PYTHONUTF8)](../phase-1/RUN-ON-WINDOWS.md#03-make-python-use-utf-8-everywhere-recommended) and open a new window.

## Step 7: Install JDK 21

**Check:**
```powershell
java -version            # → openjdk version "21.x"
```

**Install** (choose one):
```powershell
winget install --id EclipseAdoptium.Temurin.21.JDK -e
# or
winget install --id Microsoft.OpenJDK.21 -e
```
Or download the **Temurin 21 JDK** MSI from [adoptium.net](https://adoptium.net/). Pick the **JDK**, not a JRE.

**Close every Windows Terminal window and open a new one**, then run the check again.

If `java -version` still isn't found, point `JAVA_HOME` at the JDK folder. For Temurin:
```powershell
$jdk = (Get-ChildItem 'C:\Program Files\Eclipse Adoptium' -Directory -Filter 'jdk-21*' | Select-Object -First 1).FullName
[Environment]::SetEnvironmentVariable('JAVA_HOME', $jdk, 'User')
```
Then open a new window. (For Microsoft's build, the folder is under `C:\Program Files\Microsoft\`.)

## Step 8: Run the Java tests

They need no database, no Docker and no embedder.

```powershell
ae; Set-Location trailmate-search-java
.\gradlew.bat clean test
```

- **Write `.\gradlew.bat`, with the `.\`.** PowerShell doesn't run programs from the current folder by name alone. (The service README's `gradlew.bat test` works in cmd, not PowerShell.)
- The first run downloads Gradle 9.9.2 and the libraries into `%USERPROFILE%\.gradle`: a few minutes, once.
- On the Mac it ends with:
  ```text
  Tests: 26 run, 26 passed, 0 failed, 0 skipped
  BUILD SUCCESSFUL
  ```
- The report: `Invoke-Item build\reports\tests\test\index.html`.

---

## Step 9: pgvector with Docker

> **Untested on both machines.** Docker wasn't available on the Mac where this project was built, and this guide has never run on Windows. The commands come from the project's files ([docker-compose.yml](../../infra/docker-compose.yml) and the READMEs). Rehearse this step fully before relying on it.

This step is **optional**. Without it, the Python service runs on the memory backend (Steps 4–6). You need it to show the pgvector path and to run the Java service.

### 9.1 Install WSL 2 and Docker Desktop (needs administrator rights)

Docker Desktop on Windows runs Linux containers inside **WSL 2**, a lightweight Linux VM built into Windows. Both installs need administrator rights and a restart. If your company manages the laptop, ask IT.

**Check:**
```powershell
wsl --status              # → Default Version: 2
docker version            # both "Client" and "Server" sections → installed and running
docker compose version    # → Docker Compose version v2.x
```

**Install:**
1. Open Windows Terminal **as administrator** and run:
   ```powershell
   wsl --install --no-distribution
   ```
   Restart Windows when it asks. (Docker needs WSL 2 itself, not a Linux distribution.)
2. Install Docker Desktop, from [docker.com](https://www.docker.com/products/docker-desktop/) or with:
   ```powershell
   winget install --id Docker.DockerDesktop -e
   ```
3. Start **Docker Desktop** from the Start menu and accept the terms. In **Settings → General**, make sure **Use the WSL 2 based engine** is ticked.
4. Wait until the whale icon in the tray says Docker is running, then run the check again in a **new** window.

Docker Desktop is free for personal use and small companies; larger companies need a paid subscription.

### 9.2 Choose your database password, once

The password lives only in `infra\.env`, which git ignores. This laptop gets its own, different from the Mac's. It's never printed.

**Check:**
```powershell
if (Test-Path infra\.env) { (Select-String -Path infra\.env -Pattern '^POSTGRES_PASSWORD=').Count } else { 0 }
```
`1` means done: skip to 9.3.

**Create it** (from the repo root):
```powershell
Copy-Item infra\.env.example infra\.env
uv run --no-project python -c "import secrets; print('POSTGRES_PASSWORD=' + secrets.token_hex(16))" | Add-Content infra\.env
```

Rules:
- Don't paste it anywhere or open `infra\.env` on screen during the demo.
- Postgres sets the password **when the data volume is first created**. Changing `infra\.env` later doesn't change the database (see [Troubleshooting](#troubleshooting)).

### 9.3 Start Postgres + pgvector

```powershell
docker compose -f infra\docker-compose.yml --env-file infra\.env up -d
docker compose -f infra\docker-compose.yml ps        # wait for STATUS "… (healthy)"
```

The first start pulls `pgvector/pgvector:0.8.7-pg17` and runs `infra\postgres\init\001_schema.sql`, which creates the tables and the HNSW index. It listens on `127.0.0.1:5433`.

### 9.4 Load the trails and search on pgvector

Every pane that talks to the database needs these lines first. They read the password from `infra\.env` without printing it:
```powershell
ae
Get-Content infra\.env | Where-Object { $_ -match '^POSTGRES_PASSWORD=' } |
  ForEach-Object { $env:POSTGRES_PASSWORD = $_.Split('=', 2)[1] }
$env:DATABASE_URL = "postgresql://trailmate:$($env:POSTGRES_PASSWORD)@127.0.0.1:5433/trailmate"
```

Then, with the embedder running:
```powershell
Set-Location trailmate-ingest; uv run trailmate-ingest --target postgres; Set-Location ..   # → … loaded into Postgres
```

Start the Python service on pgvector. Stop the memory one in pane 2 first (Ctrl + C), and clear its setting:
```powershell
Remove-Item Env:SEARCH_BACKEND -ErrorAction SilentlyContinue      # default is pgvector
Set-Location trailmate-search; uv run trailmate-search
```
```powershell
Invoke-RestMethod http://127.0.0.1:8002/health        # expect backend pgvector, chunks 51
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\trailmate-search; uv run trailmate-search-eval --url http://127.0.0.1:8002
```

### 9.5 Run the Java service

In pane 4, with the lines from 9.4 first (Java reads `POSTGRES_PASSWORD` directly):
```powershell
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\trailmate-search-java
.\gradlew.bat bootRun
```
Ready when the log shows `Tomcat started on port 8003`. Then, from pane 3:
```powershell
Invoke-RestMethod http://127.0.0.1:8003/health
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8003/search -ContentType 'application/json' `
  -Body '{"query":"easy walk past old ruins","k":3}' | ConvertTo-Json -Depth 5
Set-Location C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\trailmate-search; uv run trailmate-search-eval --url http://127.0.0.1:8003
```

Expect the same trails, in the same order, as the Python service. Write down what you see: it closes the last open item in [BUILD-GUIDE's Definition of Done](BUILD-GUIDE.md#definition-of-done-evidence).

---

## Step 10: Start everything for the demo

Do this every time you present. **The order matters:** embedder first, then search.

**Pane 1, the embedder:**
```powershell
ae; Set-Location trailmate-embedder; uv run trailmate-embedder
```

**Pane 2, search.** Without Docker:
```powershell
ae; Set-Location trailmate-search; $env:SEARCH_BACKEND = "memory"; uv run trailmate-search
```
With Docker: start Docker Desktop, then 9.3, the lines from 9.4, and `Set-Location trailmate-search; uv run trailmate-search`.

**Pane 3, your demo terminal. Warm it up** (the first query is slower while PyTorch warms up):
```powershell
ae
Invoke-RestMethod http://127.0.0.1:8002/health
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8002/search -ContentType 'application/json' -Body '{"query":"warm up"}' | Out-Null
```

**Time one search during your rehearsal**, so you know what to expect on stage (the Mac took 30–85 ms warm):
```powershell
(Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8002/search -ContentType 'application/json' -Body '{"query":"easy walk past old ruins"}').took_ms
```

**Pane 4, optional, Java** (needs Docker): 9.5.

## Step 11: The demo commands

Run these in pane 3, in this order. [walkthrough.md](walkthrough.md) has what to point at and what to say for each.

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health                                                  # 1. embedder + models
$r = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8001/embed -ContentType 'application/json' `
  -Body '{"texts":["easy lake walk"],"input_type":"query"}'; $r.dimensions; $r.embeddings[0][0..4]   # 2. a real vector
Set-Location trailmate-ingest; uv run trailmate-ingest --dry-run | Select-Object -First 8; Set-Location ..   # 3. 51 chunks
Select-String -Path data\index\chunks.jsonl -Pattern 'old-mill-loop' | Select-Object -First 2 |
  ForEach-Object { $_.Line.Substring(0, 400) }                                                  # 3b. what is embedded
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8002/search -ContentType 'application/json' `
  -Body '{"query":"easy walk past old ruins","k":3}' | ConvertTo-Json -Depth 5                 # 4. a search
Set-Location trailmate-search
uv run trailmate-search-eval --url http://127.0.0.1:8002 | Select-Object -Last 12              # 5. validation
$env:RERANK = "false"; uv run trailmate-search-eval | Select-Object -Last 1; Remove-Item Env:RERANK   # 6. no rerank
Set-Location ..\trailmate-search-java; .\gradlew.bat test -q; Set-Location ..                  # 7. Java tests
```

With Docker running, also show `Invoke-RestMethod http://127.0.0.1:8003/health` and the same search on port 8003.

## Step 12: Presentation-day checklist

**The day before:**
- [ ] Do a full rehearsal on **this laptop**: Steps 10 and 11, start to finish. This guide is untested on Windows, so the rehearsal is where you find out.
- [ ] If you'll show pgvector or Java live, rehearse Step 9 end to end.
- [ ] Rehearse once with Wi-Fi off (see below).
- [ ] Pause Windows Update for a week.

**On the day:**
- [ ] Charger in, **Power mode → Best performance** (the models run on the CPU).
- [ ] Do not disturb on. Close Teams, Outlook and extra tabs; pause OneDrive.
- [ ] Make the text big: **Ctrl + =** in Windows Terminal.
- [ ] 10 minutes before: Step 10, including the warm-up search. If you use Docker, start Docker Desktop first: it takes a minute.
- [ ] Open [walkthrough.md](walkthrough.md) and [BUILD-GUIDE.md](BUILD-GUIDE.md).

### No internet at the venue

After one full rehearsal, everything is cached. In **each** pane, before Step 10:
```powershell
$env:UV_OFFLINE = "1"          # uv uses its cache only
$env:HF_HUB_OFFLINE = "1"      # the embedder never checks Hugging Face
```
For Gradle, add `--offline`: `.\gradlew.bat --offline test`.

## Step 13: Stop everything

1. **Panes 1, 2 and 4:** Ctrl + C stops the embedder, search, and the Java service.
2. **Postgres** (if started): `docker compose -f infra\docker-compose.yml down`. The data stays in its volume. Add `-v` only to **delete** it.
3. Quit Docker Desktop from the tray if you like. It also frees the memory WSL 2 holds.

---

## Troubleshooting

| What you see | What it means, and the fix |
|---|---|
| `uv`, `java` or `docker` is "not recognized as a name of a cmdlet …" | The installer changed the PATH, but only new windows see it. Close **every** Windows Terminal window and open a new one. For Java, see the `JAVA_HOME` lines in [Step 7](#step-7-install-jdk-21). |
| `gradlew.bat : The term 'gradlew.bat' is not recognized` | Write `.\gradlew.bat`, with the `.\`. |
| `chunks.jsonl not found: run uv run trailmate-ingest --target jsonl first` | No index yet: [Step 4](#step-4-build-the-search-index-jsonl). |
| `SEARCH_BACKEND=pgvector needs DATABASE_URL (or use =memory)` | Set `$env:SEARCH_BACKEND = "memory"` in that pane, or do Step 9. |
| Ingest fails with `ConnectError`, or `/search` returns an error 500 | The embedder isn't running (pane 1), or hasn't finished starting. |
| `UnicodeEncodeError`, or `?` where `·` or `—` should be | Phase 1's [Step 0.3 (PYTHONUTF8)](../phase-1/RUN-ON-WINDOWS.md#03-make-python-use-utf-8-everywhere-recommended), then new windows. |
| `[WinError 10013] … forbidden by its access permissions` on 8001–8003 | Windows reserved a port range that includes it (common with Hyper-V or WSL). `netsh interface ipv4 show excludedportrange protocol=tcp` lists the ranges. Move the service: embedder `$env:EMBEDDER_PORT = "8101"`, then for ingest and search `$env:EMBEDDER_URL = "http://127.0.0.1:8101"`; search `$env:PORT = "8102"` and pass that URL to the evaluation. |
| Docker: `ports are not available` for 5433 | The same port-reservation problem. Pick a free port outside the listed ranges, change the left side of `127.0.0.1:5433:5432` in `infra\docker-compose.yml` on this laptop, and use that port in `DATABASE_URL` and in `$env:SPRING_DATASOURCE_URL = "jdbc:postgresql://127.0.0.1:<port>/trailmate"`. |
| `error during connect` / `The system cannot find the file specified` from `docker` | Docker Desktop isn't running. Start it and wait for the whale icon to settle. |
| Docker Desktop says WSL 2 is missing or out of date | Run `wsl --update` as administrator, then restart Docker Desktop. |
| `required variable POSTGRES_PASSWORD is missing a value` | Do [9.2](#92-choose-your-database-password-once), and pass `--env-file infra\.env`. |
| `password authentication failed for user "trailmate"` | The volume was created with an earlier password. Restore that one, or delete the data and start fresh: `docker compose -f infra\docker-compose.yml down -v`, then 9.3 and 9.4 again. |
| `relation "trail_chunks" does not exist` | The init script runs only on a brand-new volume. `down -v`, `up -d`, then re-ingest. |
| Gradle: it can't find a Java installation matching language version 21 | No JDK 21, or Gradle can't see it: [Step 7](#step-7-install-jdk-21). |
| `bootRun` can't connect, or complains about the datasource password | Postgres isn't running, or this pane never ran the 9.4 lines. Spring doesn't read `.env` files. |
| `uv sync` fails with "The process cannot access the file because it is being used by another process" | A service is running from that environment. Stop it with Ctrl + C, then `uv sync` again. |
| Certificate errors while downloading | A company network inspects traffic. For uv: `[Environment]::SetEnvironmentVariable('UV_SYSTEM_CERTS', '1', 'User')` and new windows. Hugging Face and Gradle may need IT's proxy settings. |
| The first `uv sync` or the embedder's first start is very slow | Windows Defender is scanning thousands of new files. It only happens once. |

## Where things live on Windows

| What | Where |
|---|---|
| The project | `C:\1-PROJECTS\AI-ENGINEERING\ai-engineering` |
| The JSONL index (generated) | `C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\data\index\` |
| Your database password (private) | `C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\infra\.env` |
| The Python environment | `C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\.venv`, shared by every Python service |
| The models | `%USERPROFILE%\.cache\huggingface\hub` |
| uv's cache / its Pythons | `uv cache dir` / `uv python dir` |
| Gradle and the Java libraries | `%USERPROFILE%\.gradle` |
| Java build output and test report | `C:\1-PROJECTS\AI-ENGINEERING\ai-engineering\trailmate-search-java\build\` |
| The Postgres data | the Docker volume `infra_pgdata` (`docker volume ls`) |
