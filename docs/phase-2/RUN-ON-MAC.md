# Run TrailMate search on a Mac (Phase 2)

This guide covers installing, checking, and presenting the Phase 2 project on macOS, step by step. Every step starts with a **check**, so you only do what's missing.

> **This Mac, checked on 2026-11-29:** Apple silicon, macOS 27.0.1, zsh.
> - **Already installed and working:** Homebrew, uv 0.13.7, OpenJDK 21 (Homebrew; 17 and 25 are also installed), the three Python environments, both models in the Hugging Face cache. The embedder (:8001) and the search service (:8002, memory backend) ran live, the evaluation gave hit@1 10/10, and `./gradlew clean test` gave 26/26.
> - **Not installed: Docker** (and not Colima either). So [Step 9](#step-9-pgvector-with-docker), pgvector, has **never been run** on this Mac, and neither has the Java service against a database. Everything else works without it.

For the Windows laptop, see [RUN-ON-WINDOWS.md](RUN-ON-WINDOWS.md). For what to *say* during the demo, see [walkthrough.md](walkthrough.md). For how it all works, see [BUILD-GUIDE.md](BUILD-GUIDE.md).

## Contents

- [What you're setting up](#what-youre-setting-up)
- [Step 1: The Phase 1 basics](#step-1-the-phase-1-basics)
- [Step 2: Go to the project](#step-2-go-to-the-project)
- [Step 3: Install the Python packages and run the tests](#step-3-install-the-python-packages-and-run-the-tests)
- [Step 4: Start the embedder](#step-4-start-the-embedder)
- [Step 5: Build the search index (JSONL)](#step-5-build-the-search-index-jsonl)
- [Step 6: Start the search service (no Docker)](#step-6-start-the-search-service-no-docker)
- [Step 7: Run the evaluation](#step-7-run-the-evaluation)
- [Step 8: Java 21 and the Java tests](#step-8-java-21-and-the-java-tests)
- [Step 9: pgvector with Docker](#step-9-pgvector-with-docker)
- [Step 10: Start everything for the demo](#step-10-start-everything-for-the-demo)
- [Step 11: The demo commands](#step-11-the-demo-commands)
- [Step 12: Presentation-day checklist](#step-12-presentation-day-checklist)
- [Step 13: Stop everything](#step-13-stop-everything)
- [Troubleshooting](#troubleshooting)
- [Where things live on this Mac](#where-things-live-on-this-mac)

---

## What you're setting up

```text
 Terminal tab 3                 trailmate-search          trailmate-embedder        Hugging Face models
 curl / trailmate-search-eval → 127.0.0.1:8002        →   127.0.0.1:8001        →   all-MiniLM-L6-v2 (vectors)
                                Terminal tab 2             Terminal tab 1            ms-marco-MiniLM-L-6-v2 (rerank)
                                reads data/index/  (memory backend)
                                 or Postgres :5433 (pgvector backend, needs Docker)

 Optional tab 4: trailmate-search-java on 127.0.0.1:8003 (needs JDK 21 and pgvector)
```

- **The embedder** turns text into vectors and reranks candidates. It loads both models once.
- **The ingest job** (run once, not a server) turns the 16 trail files into 51 chunks with vectors.
- **The search service** answers `POST /search`. Without Docker it reads the JSONL index; with Docker it reads Postgres + pgvector.
- **The Java service** has the same contract, but reads only from pgvector.

**Phase 2 needs no Ollama and no LiteLLM.** The models here run inside the embedder, on the CPU.

Everything listens on `127.0.0.1` (this Mac only). After the first downloads, nothing needs the internet.

### Everything that gets downloaded or installed

| What | Why | How it gets installed | On this Mac |
|---|---|---|---|
| Homebrew, uv | Install tools; uv installs Python and every package | [Phase 1, Steps 2–3](../phase-1/RUN-ON-MAC.md#step-2-homebrew) | ✅ uv 0.13.7 |
| Python 3.14 and the packages (FastAPI, sentence-transformers, PyTorch, numpy, psycopg, …) | Run the three Python projects | Automatic: `uv sync` ([Step 3](#step-3-install-the-python-packages-and-run-the-tests)) | ✅ |
| The two models (about 180 MB) | Vectors and reranking | Automatic: the embedder's first start ([Step 4](#step-4-start-the-embedder)) | ✅ cached |
| JDK 21 | Compiles and runs the Java service | [Step 8](#step-8-java-21-and-the-java-tests) | ✅ OpenJDK 21.0.13 |
| Gradle 9.9.2 and the Java libraries | Build the Java service | Automatic: `./gradlew` downloads them into `~/.gradle` | ✅ |
| Docker Desktop **or** Colima | Runs Postgres + pgvector | [Step 9](#step-9-pgvector-with-docker) (optional) | ❌ not installed |
| The `pgvector/pgvector:0.8.7-pg17` image | Postgres with the vector extension | Automatic: `docker compose up` | ❌ |

**Time needed:**
- From a Mac that already did Phase 1: about 15 minutes, plus 10–15 for Docker.
- Starting the demo once everything is set up: about 2 minutes.

---

## Step 1: The Phase 1 basics

Phase 2 reuses Phase 1's setup. Don't repeat it here: follow these steps in [the Phase 1 Mac guide](../phase-1/RUN-ON-MAC.md), and skip the rest of that guide.

- [Step 1: Open Terminal](../phase-1/RUN-ON-MAC.md#step-1-open-terminal): you'll use three or four tabs.
- [Step 2: Homebrew](../phase-1/RUN-ON-MAC.md#step-2-homebrew)
- [Step 3: uv](../phase-1/RUN-ON-MAC.md#step-3-uv). uv also installs Python 3.14 for you; you never install Python yourself.

You **don't** need Phase 1's Ollama, models, `.env` key or LiteLLM proxy for Phase 2.

**Check:**
```bash
brew --version          # → Homebrew 4.x or newer
uv --version            # → uv 0.13.7 (or newer)
```

## Step 2: Go to the project

Phase 2 has several folders, so this guide works from the **repo root**, `ai-engineering/`, and says which folder each command runs in.

```bash
cd ~/IterForge/"AI Engineer"/ai-engineering
ls      # → … data  docs  infra  trailmate-embedder  trailmate-ingest  trailmate-observability  trailmate-search  trailmate-search-java …
```

The path contains a space ("AI Engineer"), so keep the quotes.

**Optional shortcut:** after this, typing `ae` in any new tab jumps to the repo root.
```bash
cat >> ~/.zshrc <<'EOF'
ae() { cd "$HOME/IterForge/AI Engineer/ai-engineering"; }
EOF
source ~/.zshrc
```

## Step 3: Install the Python packages and run the tests

Each Python service has its own environment. `trailmate-observability` (a Phase 4 package the embedder and search import) is installed automatically as a local dependency.

```bash
(cd trailmate-embedder && uv sync)
(cd trailmate-ingest && uv sync)
(cd trailmate-search && uv sync)
```

- **First time:** uv downloads Python 3.14 if needed and installs everything from each `uv.lock`. The embedder is the big one: PyTorch and sentence-transformers. Allow 2–5 minutes.
- **Already installed:** it finishes in well under a second.

**Run the tests.** None of them needs a model, a server or a database:

```bash
(cd trailmate-embedder && uv run pytest -q)   # → 12 passed, 2 skipped
(cd trailmate-ingest && uv run pytest -q)     # → 13 passed
(cd trailmate-search && uv run pytest -q)     # → 14 passed
```

The 2 skipped tests load the real models. To run them too: `(cd trailmate-embedder && RUN_MODEL_TESTS=1 uv run pytest -q)`.

Optional lint and type checks, in each folder: `uv run ruff check . && uv run mypy src` → `All checks passed!` and `Success: no issues found`.

## Step 4: Start the embedder

**Tab 1:**
```bash
ae          # or the cd from Step 2
cd trailmate-embedder
uv run trailmate-embedder
```

- **The first start downloads both models** from Hugging Face (about 180 MB) into `~/.cache/huggingface/hub`. It needs the internet once. This Mac already has them.
- It's ready when it logs `Application startup complete`. It logs JSON lines; for coloured lines instead, start it with `EMBEDDER_LOG_JSON=false`.
- Leave it running.

**Check** (in another tab):
```bash
curl -s http://127.0.0.1:8001/health
```
```text
{"status":"ok","model":"sentence-transformers/all-MiniLM-L6-v2","dimensions":384,"reranker":"cross-encoder/ms-marco-MiniLM-L-6-v2"}
```

The interactive API docs are at [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs).

## Step 5: Build the search index (JSONL)

This runs once, and again after any change to the trail files. It needs the embedder from Step 4.

**Tab 2:**
```bash
ae && cd trailmate-ingest
uv run trailmate-ingest --dry-run          # → 16 trails -> 51 chunks, then one line per chunk
uv run trailmate-ingest --target jsonl
```

Expected:
```text
16 trails -> 51 chunks
embedded 51 chunks in …s
wrote …/data/index/chunks.jsonl and …/data/index/trails.json
```

## Step 6: Start the search service (no Docker)

**Tab 2:**
```bash
ae && cd trailmate-search
SEARCH_BACKEND=memory uv run trailmate-search
```

Wait for `Application startup complete`. Leave it running. It listens on `127.0.0.1:8002`.

**Check (tab 3):**
```bash
curl -s http://127.0.0.1:8002/health
# → {"status":"ok","backend":"memory","chunks":51}
curl -s -X POST http://127.0.0.1:8002/search -H 'content-type: application/json' \
  -d '{"query":"easy walk past old ruins","k":3}' | python3 -m json.tool
```

The first result is `old-mill-loop` with `"score": 8.2173`. The full answer is in [BUILD-GUIDE, Day 2](BUILD-GUIDE.md#day-2-how-to-verify).

`SEARCH_BACKEND=memory` matters: the default is `pgvector`, which stops at startup with `SEARCH_BACKEND=pgvector needs DATABASE_URL (or use =memory)` when no database is set up.

## Step 7: Run the evaluation

**Tab 3:**
```bash
ae && cd trailmate-search
uv run trailmate-search-eval --url http://127.0.0.1:8002
```

It prints a table per query and per near-duplicate pair, then:
```text
hit@1 10/10 · hit@3 10/10 · near-duplicate pairs 5/6
```

To see what reranking buys, run the same check in-process with reranking off. This needs only the embedder and the JSONL index, not the running search service:
```bash
RERANK=false uv run trailmate-search-eval
# → hit@1 6/10 · hit@3 10/10 · near-duplicate pairs 4/6
```

The one pair miss ("quiet version of the popular waterfall hike") is expected. [BUILD-GUIDE, Day 4](BUILD-GUIDE.md#45-the-remaining-miss-and-why-its-left-alone) explains why it's left alone.

## Step 8: Java 21 and the Java tests

**Check:**
```bash
java -version                 # → openjdk version "21.x"
```

If it shows another version, Gradle still works as long as a JDK 21 is installed somewhere it can find: the build asks for a Java 21 toolchain. On this Mac, `java -version` says 21, and 17 and 25 are also installed.

**Install JDK 21** (choose one):
```bash
brew install openjdk@21       # how this Mac has it
```
Then follow the `sudo ln -sfn …` line that Homebrew prints, so macOS (and Gradle) can find it. Or install **Eclipse Temurin 21** (a `.pkg` installer) from [adoptium.net](https://adoptium.net/).

**Run the tests.** They need no database, no Docker and no embedder:
```bash
ae && cd trailmate-search-java
./gradlew clean test
```
- The first run downloads Gradle 9.9.2 and the libraries into `~/.gradle`: a minute or two, once.
- It ends with:
  ```text
  Tests: 26 run, 26 passed, 0 failed, 0 skipped
  BUILD SUCCESSFUL
  ```
- The HTML report is at `build/reports/tests/test/index.html` (`open build/reports/tests/test/index.html`).

Running the Java service for real needs pgvector: [Step 9](#step-9-pgvector-with-docker).

---

## Step 9: pgvector with Docker

> **Not tested on this Mac.** Docker isn't installed here, so every command in this step is written from the project's files ([docker-compose.yml](../../infra/docker-compose.yml), the READMEs), not from a real run. Do it once before you rely on it in a presentation, and note what you see.

This step is **optional**. Without it, the Python service runs on the memory backend (Steps 5–7). You need it to show the pgvector path and to run the Java service.

### 9.1 Install Docker (choose one)

**Check:**
```bash
docker version            # both "Client" and "Server" sections → installed and running
docker compose version    # → Docker Compose version v2.x
```

**Option A: Docker Desktop.**
1. Download Docker Desktop for Mac (Apple silicon) from [docker.com](https://www.docker.com/products/docker-desktop/), or `brew install --cask docker-desktop`.
2. Open it from Applications and accept the terms. A whale icon appears in the menu bar.
3. Check: `docker version` shows a Server section.

Docker Desktop is free for personal use and small companies; larger companies need a paid subscription. If that's you and you have no licence, use Colima.

**Option B: Colima** (free, command line only):
```bash
brew install colima docker docker-compose
colima start                                   # starts a small Linux VM that runs containers
```
Homebrew's `docker-compose` is a plugin, and the `docker` command only finds it if you tell it where to look. Follow the note Homebrew prints after the install; it adds this to `~/.docker/config.json`:
```json
{ "cliPluginsExtraDirs": ["/opt/homebrew/lib/docker/cli-plugins"] }
```
Then `docker compose version` works. Colima doesn't start by itself after a restart: run `colima start` each time.

### 9.2 Choose your database password, once

The password lives only in `infra/.env`, which git ignores. You generate it yourself, and it's never printed.

**Check:**
```bash
grep -c '^POSTGRES_PASSWORD=' infra/.env     # 1 → done, skip to 9.3. 0 or "No such file" → do it
```

**Create it** (from the repo root):
```bash
cp infra/.env.example infra/.env                                         # all comment lines
printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 16)" >> infra/.env  # your own random value
chmod 600 infra/.env                                                     # readable by you only
```

Rules:
- **Don't** paste it anywhere, show `infra/.env` on screen, or copy it to the Windows laptop. That machine makes its own.
- A hex password needs no escaping inside a database URL.
- Postgres sets the password **when the data volume is first created**. Changing it in `infra/.env` later doesn't change the database's password (see [Troubleshooting](#troubleshooting)).

### 9.3 Start Postgres + pgvector

```bash
docker compose -f infra/docker-compose.yml --env-file infra/.env up -d
docker compose -f infra/docker-compose.yml ps        # wait for STATUS "… (healthy)"
```

- The first start pulls `pgvector/pgvector:0.8.7-pg17` and runs `infra/postgres/init/001_schema.sql`, which creates the two tables and the HNSW index.
- It listens on `127.0.0.1:5433`, not 5432, so it never collides with another Postgres (this Mac has the `psql` client from Homebrew).

### 9.4 Load the trails and search on pgvector

Every terminal that talks to the database needs these two lines first. They read the password from `infra/.env` without printing it:
```bash
ae
set -a; source infra/.env; set +a
export DATABASE_URL="postgresql://trailmate:${POSTGRES_PASSWORD}@127.0.0.1:5433/trailmate"
```

Then, with the embedder running (Step 4):
```bash
(cd trailmate-ingest && uv run trailmate-ingest --target postgres)   # → … loaded into Postgres
```

Start the Python service on pgvector. Stop the memory one in tab 2 first (Ctrl + C), or use another port:
```bash
cd trailmate-search && uv run trailmate-search                      # SEARCH_BACKEND defaults to pgvector
```
```bash
curl -s http://127.0.0.1:8002/health        # expect {"status":"ok","backend":"pgvector","chunks":51}
(cd trailmate-search && uv run trailmate-search-eval --url http://127.0.0.1:8002)   # expect the Step 7 numbers
```

Optional check in the database itself:
```bash
docker compose -f infra/docker-compose.yml exec postgres psql -U trailmate -d trailmate -c 'SELECT count(*) FROM trail_chunks;'
```

### 9.5 Run the Java service

In a new tab (tab 4), with the same two lines from 9.4 first:
```bash
ae
set -a; source infra/.env; set +a           # Java reads POSTGRES_PASSWORD directly
cd trailmate-search-java
./gradlew bootRun
```

It's ready when the log shows `Tomcat started on port 8003`. Then, from tab 3:
```bash
curl -s http://127.0.0.1:8003/health
curl -s -X POST http://127.0.0.1:8003/search -H 'content-type: application/json' \
  -d '{"query":"easy walk past old ruins","k":3}' | python3 -m json.tool
(cd trailmate-search && uv run trailmate-search-eval --url http://127.0.0.1:8003)
```

Expect the same trails, in the same order, as the Python service. If you see that, write it down: it closes the last open item in [BUILD-GUIDE's Definition of Done](BUILD-GUIDE.md#definition-of-done-evidence).

---

## Step 10: Start everything for the demo

Do this every time you present. **The order matters:** embedder first, then search.

**Tab 1, the embedder:**
```bash
ae && cd trailmate-embedder && uv run trailmate-embedder
```
Wait for `Application startup complete`.

**Tab 2, search.** Without Docker:
```bash
ae && cd trailmate-search && SEARCH_BACKEND=memory uv run trailmate-search
```
With Docker: `colima start` (if you use Colima), then the compose `up -d` from 9.3, the three lines from 9.4, and `cd trailmate-search && uv run trailmate-search`.

**Tab 3, your demo terminal. Warm it up** (the first query takes about 400 ms while PyTorch warms up; later ones take tens of milliseconds):
```bash
ae
curl -s http://127.0.0.1:8002/health
curl -s -X POST http://127.0.0.1:8002/search -H 'content-type: application/json' -d '{"query":"warm up"}' > /dev/null
```

**Tab 4, optional, Java** (needs Docker): 9.5.

## Step 11: The demo commands

Run these in tab 3, in this order. [walkthrough.md](walkthrough.md) has what to point at and what to say for each.

```bash
curl -s http://127.0.0.1:8001/health                                       # 1. the embedder and its models
curl -s -X POST http://127.0.0.1:8001/embed -H 'content-type: application/json' \
  -d '{"texts":["easy lake walk"],"input_type":"query"}' | head -c 300     # 2. a real vector
(cd trailmate-ingest && uv run trailmate-ingest --dry-run | head -8)       # 3. 16 trails → 51 chunks
grep -m 2 'old-mill-loop' data/index/chunks.jsonl | cut -c 1-400           # 3b. what is embedded
curl -s -X POST http://127.0.0.1:8002/search -H 'content-type: application/json' \
  -d '{"query":"easy walk past old ruins","k":3}' | python3 -m json.tool   # 4. a search
(cd trailmate-search && uv run trailmate-search-eval --url http://127.0.0.1:8002 | tail -12)   # 5. validation
(cd trailmate-search && RERANK=false uv run trailmate-search-eval | tail -1)                    # 6. without rerank
(cd trailmate-search-java && ./gradlew test -q 2>&1 | tail -3)                                 # 7. Java tests
```

With Docker running, also show `curl -s http://127.0.0.1:8003/health` and the same search on port 8003.

## Step 12: Presentation-day checklist

**The day before:**
- [ ] Do a full rehearsal: Steps 10 and 11, start to finish.
- [ ] If you'll show pgvector or Java live, rehearse Step 9 too, end to end, at least once.
- [ ] Rehearse once with Wi-Fi off (see below).
- [ ] Install or postpone macOS updates.

**On the day:**
- [ ] Charger in, Low Power Mode off, Do Not Disturb on.
- [ ] Make the text big (**Cmd + =**), use a dark profile.
- [ ] 10 minutes before: Step 10, including the warm-up search.
- [ ] Open [walkthrough.md](walkthrough.md) and [BUILD-GUIDE.md](BUILD-GUIDE.md).

### No internet at the venue

After one full rehearsal, everything is cached: the models (`~/.cache/huggingface`), Python and the packages (uv's cache), Gradle and the Java libraries (`~/.gradle`), and the Docker image. In **each** tab, before Step 10:
```bash
export UV_OFFLINE=1          # uv uses its cache only
export HF_HUB_OFFLINE=1      # the embedder never checks Hugging Face for updates
```
For Gradle, add `--offline`: `./gradlew --offline test`.

## Step 13: Stop everything

1. **Tabs 1, 2 and 4:** Ctrl + C stops the embedder, search, and the Java service.
2. **Postgres** (if you started it): `docker compose -f infra/docker-compose.yml down`. Your data stays in the `pgdata` volume. Add `-v` only if you want to **delete** it (the next start then re-creates the tables, and you re-ingest).
3. **Colima:** `colima stop`. **Docker Desktop:** quit it from the menu bar if you like.

---

## Troubleshooting

| What you see | What it means, and the fix |
|---|---|
| `chunks.jsonl not found: run uv run trailmate-ingest --target jsonl first` | No index yet: do [Step 5](#step-5-build-the-search-index-jsonl). |
| `RuntimeError: SEARCH_BACKEND=pgvector needs DATABASE_URL (or use =memory)` | You started search without `SEARCH_BACKEND=memory` and without a database. Use the Step 6 command. |
| Ingest fails with `ConnectError`, or `/search` returns 500 | The embedder isn't running (tab 1), or hasn't finished starting. |
| The embedder's first start fails while downloading | It needs the internet once. On a company network, try again on another network, then set `HF_HUB_OFFLINE=1`. |
| Search results don't change after you edit a trail file | Re-run [Step 5](#step-5-build-the-search-index-jsonl) (or `--target postgres`), then restart search: the memory backend reads the index once, at startup. |
| `address already in use` on 8001, 8002, 8003 or 5433 | Another copy is still running. `lsof -nP -iTCP:8002 -sTCP:LISTEN` shows which process. Stop it with Ctrl + C in its tab, or `kill <PID>`. |
| `required variable POSTGRES_PASSWORD is missing a value: set POSTGRES_PASSWORD in infra/.env` | Do [9.2](#92-choose-your-database-password-once), and pass `--env-file infra/.env`. |
| `Cannot connect to the Docker daemon` | Docker isn't running: open Docker Desktop, or `colima start`. |
| `docker: 'compose' is not a docker command` (Colima) | The compose plugin isn't found: the `cliPluginsExtraDirs` line in [9.1](#91-install-docker-choose-one). |
| `password authentication failed for user "trailmate"` | The volume was created with an earlier password. Either restore that password in `infra/.env`, or delete the data and start fresh: `docker compose -f infra/docker-compose.yml down -v`, then 9.3 and 9.4 again. |
| `relation "trail_chunks" does not exist` | The init script only runs on a brand-new volume. `down -v`, then `up -d` again, then re-ingest. |
| Gradle: it can't find a Java installation matching language version 21 | No JDK 21: [Step 8](#step-8-java-21-and-the-java-tests). |
| `bootRun` fails to connect to the database, or complains about the datasource password | Postgres isn't running, or this tab never ran `set -a; source infra/.env; set +a`. Spring doesn't read `.env` files. |
| Java search returns 500 | Usually the embedder is down. Read tab 4's log: a `FeignException` points at the embedder. |
| Some evaluation scores differ in the last decimals between memory and pgvector | Fine, as long as the ranking and the three totals are the same. |
| `zsh: command not found: uv`, `brew` or `ae` | Open a new tab, or `source ~/.zshrc`. |

## Where things live on this Mac

| What | Where |
|---|---|
| The project | `~/IterForge/AI Engineer/ai-engineering` |
| The trail files and test queries | `data/phase-2/` |
| The JSONL index (generated) | `data/index/chunks.jsonl`, `data/index/trails.json` |
| Your database password (private) | `infra/.env` |
| The database schema | `infra/postgres/init/001_schema.sql` |
| Each Python environment | `trailmate-embedder/.venv`, `trailmate-ingest/.venv`, `trailmate-search/.venv` (delete one and `uv sync` to rebuild) |
| The models | `~/.cache/huggingface/hub` |
| Gradle and the Java libraries | `~/.gradle` |
| Java build output and test report | `trailmate-search-java/build/` |
| The Postgres data | the Docker volume `infra_pgdata` (`docker volume ls`) |
