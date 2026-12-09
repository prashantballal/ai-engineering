# AI Engineer program: cheatsheet

A study reference for every module in `Training Module/`: Phase 0 (Foundational Python), Phase 1 (LangGraph workflow), Phase 2 (vector search), Phase 3 (agent), Phase 4 (observability). It maps each concept to the real file in this repo that uses it.

All links are relative to `ai-engineering/`. Secrets are always shown as `${VAR}` placeholders; real values live only in git-ignored `.env` files on your machine.

---

## Contents

0. [How to use this](#how-to-use-this)
1. [The whole system on one page](#the-whole-system-on-one-page)
2. [Phase 0: Foundational Python (BookVerse)](#phase-0-foundational-python-bookverse)
3. [Phase 1: Workflow orchestration with LangGraph](#phase-1-workflow-orchestration-with-langgraph)
4. [Phase 2: Applied vector search](#phase-2-applied-vector-search)
5. [Phase 3: Agentic systems design](#phase-3-agentic-systems-design)
6. [Phase 4: Observability and instrumentation](#phase-4-observability-and-instrumentation)
7. [Cross-cutting: tests, config and secrets, async, security rules](#cross-cutting-tests-config-and-secrets-async-security-rules)
8. [Glossary](#glossary)
9. [Which file does what](#which-file-does-what)
10. [Self-check questions](#self-check-questions)
11. [What the PDFs ask for that this repo doesn't build](#what-the-pdfs-ask-for-that-this-repo-doesnt-build)

---

## How to use this

- **You skipped building Phase 0, so start there.** Every later phase assumes those Python habits. The Phase 0 section covers each topic the PDF lists, in its day order, and points to where TrailMate uses it.
- **For each phase, work in this order:**
  1. Read the "Concepts" list. Each item should make sense in one read; if it doesn't, open the linked file.
  2. Run the "Key commands".
  3. Read the "Pitfalls". Each one is a bug someone actually hit in this build.
  4. Answer that phase's [self-check questions](#self-check-questions) without notes.
- **Deeper material:**
  - Phase 1 has a full day-by-day guide: [docs/phase-1/BUILD-GUIDE.md](docs/phase-1/BUILD-GUIDE.md).
  - Phase 2's Python vs Java notes: [docs/phase-2/PYTHON_VS_JAVA.md](docs/phase-2/PYTHON_VS_JAVA.md).
  - Curated links: [RESOURCES.md](RESOURCES.md).
- **One idea runs through all four phases:** *code decides limits and safety; the model only does what it's uniquely good at.*
  - Phase 1: the model writes text.
  - Phase 3: the model picks tools.
  - Throughout: guardrails, caps and fallbacks stay in plain code.

---

## The whole system on one page

```text
 browser chat UI / curl / trailmate chat
        │  POST /chat/stream (SSE)            X-Request-ID flows along every arrow →
        ▼
 trailmate-agent :8010  (Phase 3; Phase 1 nodes reused)
   │ ChatOpenAI(tier "smart")             │ httpx POST /search (tool call)
   ▼                                      ▼
 LiteLLM proxy :4000 ──► Ollama :11434   trailmate-search :8002 (Python)  or  trailmate-search-java :8003
                          llama3.2:1b      │ POST /embed, /rerank          │ psycopg / JPA
                          qwen3:4b-instruct▼                               ▼
                                         trailmate-embedder :8001        Postgres+pgvector :5433
                                         (MiniLM + cross-encoder)        (infra/docker-compose.yml)
 trailmate-ingest (CLI): markdown → chunks → /embed → Postgres or data/index/*.jsonl
 Langfuse :3000 (infra/langfuse): traces from the agent and the workflow (Phase 4)
 trailmate-workflow :8000: the Phase 1 deterministic service (still runs on its own)
```

| Service | Port | Start it with (from its folder) |
|---|---|---|
| Ollama | 11434 | the Ollama app; `ollama list` |
| LiteLLM proxy | 4000 | `uv run python scripts/run_proxy.py` (in `trailmate-workflow/`) |
| trailmate-workflow | 8000 | `uv run uvicorn trailmate_workflow.api:app --host 127.0.0.1 --port 8000` |
| trailmate-embedder | 8001 | `uv run trailmate-embedder` |
| trailmate-search | 8002 | `uv run trailmate-search` (`SEARCH_BACKEND=memory` without Postgres) |
| trailmate-search-java | 8003 | `./gradlew bootRun` |
| trailmate-agent | 8010 | `uv run trailmate-agent`, then open http://127.0.0.1:8010 |
| Postgres + pgvector | 5433 | `docker compose -f infra/docker-compose.yml --env-file infra/.env up -d` |
| Langfuse | 3000 | `docker compose -f infra/langfuse/docker-compose.yml --env-file infra/langfuse/.env up -d` |

---

## Phase 0: Foundational Python (BookVerse)

The PDF is a 14-day bootcamp that builds **BookVerse**, a bookstore REST API: plain Python, then Pydantic, then a CLI, FastAPI, PostgreSQL, SQLAlchemy/Alembic, JWT auth, Docker. This repo didn't build BookVerse. Below is every topic the PDF lists, with idiomatic snippets and the TrailMate file where you can see it used for real.

### Day 0: setup

| Tool | Check | Notes |
|---|---|---|
| uv | `uv --version` | Manages Python, the venv, dependencies and the lockfile |
| Python 3.12+ | `uv python install 3.12` | TrailMate pins 3.14 (`.python-version`) |
| PostgreSQL, Docker Desktop | `docker info` | You can run Postgres in Docker instead of installing it |
| Git + GitHub | `git config --global user.name "…"` | Commit daily; your history should tell the story |

```bash
uv init bookverse && cd bookverse && uv venv   # PDF's flow
uv init --package --python 3.14 my-service      # TrailMate's flow: src layout + build backend
```

### Day 1: Python core refresher

- **Types you use every day:** `str`, `int`, `float`, `bool`, `None`, `list`, `tuple` (immutable), `dict`, `set`.
- **Slicing:** `seq[start:stop:step]`. `stop` is excluded; negative indexes count from the end.
- **Comprehensions:** build a list, dict or set in one expression. Use them when the body is a simple filter or map.
- **f-strings:** `f"{price:.2f}"` and `f"{name!r}"`. `f"{x=}"` prints `x=…`, which is handy for debugging.
- **`*args` / `**kwargs`:** collect extra positional / keyword arguments. Use a bare `*` to force keyword-only arguments.

```python
books = [{"title": "Dune", "author": "Herbert", "price": 18.0, "stock": 3}, ...]
cheap = [b for b in books if b["price"] < 20]                    # filter
by_title = sorted(books, key=lambda b: b["title"])                # sort with a key
titles_by_author = {b["author"]: b["title"] for b in books}      # dict comprehension
last_three = books[-3:]; every_other = books[::2]; reversed_ = books[::-1]

def report(title: str, *rows: dict, sep: str = " | ", **meta: str) -> None:
    print(f"== {title} ({len(rows)} rows) ==")
    for r in rows:
        print(sep.join(f"{k}={v}" for k, v in r.items()))
    for k, v in meta.items():
        print(f"{k}: {v}")
report("Cheap books", *cheap, generated_by="day1")
```

**In the repo:** comprehensions everywhere, for example `best_chunk_per_trail` in [retrieval.py](trailmate-search/src/trailmate_search/retrieval.py) and `summarize_results` in [tools.py](trailmate-agent/src/trailmate_agent/tools.py). Slicing: `messages[-self._max_messages :]` in [memory.py](trailmate-agent/src/trailmate_agent/memory.py).

### Day 2: object-oriented Python

- **Class basics:** `__init__` sets up an instance; `self` is that instance.
- **Inheritance:** `class Ebook(Book)`, with `super().__init__(...)` to call the parent.
- **Magic methods:** `__str__` is for humans (`print`); `__repr__` is for developers (debugger, logs). Also `__eq__`, `__len__`, `__iter__`.
- **`@dataclass`:** generates `__init__`, `__repr__` and `__eq__` for you. `frozen=True` makes instances immutable and hashable. Use `field(default_factory=list)` for mutable defaults.
- **Type hints:**
  - Modern syntax: `list[str]`, `dict[str, int]`, `X | None`.
  - The PDF's `List`, `Dict`, `Optional` from `typing` are the old spellings of the same thing.
- **`Protocol`:** structural typing. Any class with matching methods fits; no inheritance needed. TrailMate uses this for fakes.

```python
from dataclasses import dataclass, field

@dataclass(frozen=True)
class Book:
    title: str
    author: str
    price: float
    stock: int = 0

class Order:
    def __init__(self, books: list[Book] | None = None) -> None:
        self.books = books or []          # never use a mutable default argument
    def total_price(self) -> float:
        return sum(b.price for b in self.books)
    def __repr__(self) -> str:
        return f"Order(books={len(self.books)}, total={self.total_price():.2f})"
```

**In the repo:**
- Frozen dataclasses: `Trail`, `Section` in [parse.py](trailmate-ingest/src/trailmate_ingest/parse.py), `Chunk` in [chunking.py](trailmate-ingest/src/trailmate_ingest/chunking.py), `ChunkHit` in [retrieval.py](trailmate-search/src/trailmate_search/retrieval.py). `dataclasses.replace` makes a modified copy.
- `Protocol`: `Embedder` and `Reranker` in [model.py](trailmate-embedder/src/trailmate_embedder/model.py), `ChunkRepository` in [repository.py](trailmate-search/src/trailmate_search/repository.py).

### Day 3: errors, files, logging

- **`try / except / else / finally`:**
  - `else` runs only if nothing was raised.
  - `finally` always runs.
  - Catch the narrowest exception you can.
- **Custom exceptions:** subclass `Exception` (or `ValueError`) so callers can catch *your* error on purpose.
- **Files:** use `pathlib.Path`, always pass `encoding="utf-8"`, and use `with` so the file is closed.
- **`json`:** `json.loads`/`json.dumps` for strings, `json.load`/`json.dump` for files.
- **`logging` vs `print`:** logging has levels, destinations, timestamps and can be configured once. `print` is for CLI output only.

```python
import json, logging
from pathlib import Path

log = logging.getLogger("bookverse")
logging.basicConfig(filename="catalog.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")

class InvalidBookError(ValueError):
    """A catalog record failed validation."""

def validate(rec: dict) -> dict:
    if not rec.get("title") or rec.get("price", 0) <= 0 or rec.get("stock", -1) < 0:
        raise InvalidBookError(f"bad record: {rec.get('title')!r}")
    return rec

def load_catalog(path: Path = Path("books.json")) -> list[dict]:
    if not path.exists():
        path.write_text("[]", encoding="utf-8")
    good = []
    for rec in json.loads(path.read_text(encoding="utf-8")):
        try:
            good.append(validate(rec))
        except InvalidBookError as exc:
            log.warning("skipped record: %s", exc)     # lazy %-formatting, not an f-string
    return good
```

**In the repo:**
- `pathlib` + `json`: `write_jsonl` in [load.py](trailmate-ingest/src/trailmate_ingest/load.py) and `from_index_dir` in [repository.py](trailmate-search/src/trailmate_search/repository.py).
- `raise ValueError(...)` on bad input: [parse.py](trailmate-ingest/src/trailmate_ingest/parse.py).
- `except Exception` (never `BaseException`) as a deliberate fallback: [model_nodes.py](trailmate-workflow/src/trailmate_workflow/graph/model_nodes.py).
- Logging grows into structured JSON in Phase 4: [logs.py](trailmate-observability/src/trailmate_observability/logs.py).

### Day 4: uv, project structure, Pydantic v2

| Command | Does |
|---|---|
| `uv add fastapi` / `uv remove x` | Edit `[project].dependencies`, update `uv.lock`, sync `.venv` |
| `uv add --dev pytest ruff` | Dev-only dependency group |
| `uv run <cmd>` | Run inside the project's venv (syncs first) |
| `uv lock` / `uv sync` | Re-resolve the lockfile / install exactly what it says |
| `uv python pin 3.14` | Write `.python-version` |
| `uvx tool` | Run a tool in its own throwaway env (TrailMate runs LiteLLM this way) |

- **Src layout** (`src/<package>/`): you can only import the package once it's installed, so tests exercise what you ship. `uv init --package` creates it.
- **`[project.scripts]`:** `name = "pkg.module:function"` creates a command. Run `uv sync --all-packages` after adding one.
- **uv workspace:** the repo root's [pyproject.toml](pyproject.toml) lists the six Python services as members, so they share one `.venv` and one `uv.lock` at the root. Sync with `uv sync --all-packages`; a plain `uv sync` in one service folder removes the others' packages.
- **`[tool.uv.sources]`:** `name = { workspace = true }` points a dependency at another member. The agent depends on the workflow and observability this way: [trailmate-agent/pyproject.toml](trailmate-agent/pyproject.toml).
- **Pydantic v2:**
  - `BaseModel` validates when it's built.
  - `Field(min_length=…, ge=…, le=…)` adds rules; `X | None = None` makes a field optional; models can nest.
  - `@field_validator` holds custom rules.
  - `model_dump()` gives you a dict and `model_validate(data)` parses one.

```python
from pydantic import BaseModel, Field, field_validator

class Author(BaseModel):
    name: str = Field(min_length=1)
    bio: str | None = None

class Book(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    isbn: str
    price: float = Field(gt=0)
    stock: int = Field(ge=0, default=0)
    author: Author                                   # nested model

    @field_validator("isbn")
    @classmethod
    def isbn_digits(cls, v: str) -> str:
        digits = v.replace("-", "")
        if not (digits.isdigit() and len(digits) in (10, 13)):
            raise ValueError("ISBN must be 10 or 13 digits")
        return digits
```

**In the repo:** request contracts in [trailmate-search/models.py](trailmate-search/src/trailmate_search/models.py) (`Field(ge=1, le=10)`), [trailmate-agent/schemas.py](trailmate-agent/src/trailmate_agent/schemas.py) (a regex `pattern=` on `thread_id`), [trailmate-embedder/api.py](trailmate-embedder/src/trailmate_embedder/api.py) (`list[Annotated[str, Field(...)]]`, `Literal[...]`).

### Day 5: HTTP with requests, httpx and asyncio

- **`requests`:** synchronous calls, e.g. `requests.get(url, params=…, headers=…, timeout=10).json()`. **Always set a timeout.**
- **`asyncio`:**
  - `async def` defines a coroutine; `await` pauses it until the result is ready, so other work runs meanwhile.
  - `asyncio.run(main())` is the entry point.
  - `asyncio.gather(*coros)` runs coroutines concurrently.
- **`httpx`:** one library for both sync (`httpx.Client`) and async (`httpx.AsyncClient`). Reuse one client: it pools connections. Use `raise_for_status()` to turn a 4xx/5xx into an exception.

```python
import asyncio, httpx, requests

def fetch_sync(q: str) -> list[dict]:
    r = requests.get("https://openlibrary.org/search.json", params={"q": q}, timeout=10)
    r.raise_for_status()
    return r.json()["docs"][:20]

async def fetch_many(queries: list[str]) -> list[list[dict]]:
    async with httpx.AsyncClient(base_url="https://openlibrary.org", timeout=10) as client:
        async def one(q: str) -> list[dict]:
            r = await client.get("/search.json", params={"q": q})
            r.raise_for_status()
            return r.json()["docs"][:20]
        return await asyncio.gather(*(one(q) for q in queries))   # concurrent, not sequential

results = asyncio.run(fetch_many(["dune", "foundation"]))
```

**Sync vs async, in one line:** async wins when you wait on many I/O calls at once; for one call at a time it's the same speed with more ceremony.

**In the repo:**
- Sync `httpx.Client` with batching: [trailmate-ingest/embedding.py](trailmate-ingest/src/trailmate_ingest/embedding.py).
- Async `httpx.AsyncClient`, reused and closed at shutdown: [embedder_client.py](trailmate-search/src/trailmate_search/embedder_client.py), [tools.py](trailmate-agent/src/trailmate_agent/tools.py).
- Streaming a response: `httpx.stream("POST", …)` in [trailmate-workflow/cli.py](trailmate-workflow/src/trailmate_workflow/cli.py).

### Day 6: Git and pytest

- **Git flow:** `git switch -c feature/x`, then small commits with clear messages, then push, open a PR, review and merge. Never push straight to main.
- **`.gitignore`:** must exclude `.venv/`, `.env`, `__pycache__/`, and build output.
- **pytest basics:**
  - Test discovery: files named `test_*.py`, functions named `test_*`.
  - Use plain `assert`.
  - `pytest.raises(Err)` checks that an error is raised.
  - `@pytest.fixture` provides setup.
  - `@pytest.mark.parametrize` turns a table of cases into tests.

```python
import pytest
from bookverse.catalog_store import validate, InvalidBookError

@pytest.fixture
def good() -> dict:
    return {"title": "Dune", "author": "Herbert", "price": 18.0, "stock": 3}

def test_valid_book_passes(good):
    assert validate(good) == good

@pytest.mark.parametrize("field,value", [("price", 0), ("price", -1), ("stock", -1), ("title", "")])
def test_invalid_book_raises(good, field, value):
    with pytest.raises(InvalidBookError):
        validate(good | {field: value})
```

**In the repo:**
- Parametrized tables are the routing spec: [test_classifier.py](trailmate-workflow/tests/test_classifier.py) and [test_input_checks.py](trailmate-workflow/tests/test_input_checks.py).
- Built-in fixtures in use: `tmp_path`, `monkeypatch`, `capsys` ([test_ingest.py](trailmate-ingest/tests/test_ingest.py)).

### Day 7: a CLI with argparse (or typer)

```python
import argparse, sys
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="bookverse")
    sub = p.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add"); add.add_argument("title"); add.add_argument("--price", type=float, required=True)
    sub.add_parser("list")
    s = sub.add_parser("search"); s.add_argument("term")
    args = p.parse_args(argv)
    ...
    return 0
if __name__ == "__main__":
    sys.exit(main())
```

- **Testability:** accept `argv` as a parameter so tests can call `main(["list"])`, and **return** an exit code instead of calling `sys.exit` inside.
- **typer** builds the same CLI from type hints. The PDF lists it as optional.

**In the repo:** [trailmate-ingest/cli.py](trailmate-ingest/src/trailmate_ingest/cli.py) (`--dry-run`, `choices=`, env-var defaults), [evaluate.py](trailmate-search/src/trailmate_search/evaluate.py), [trailmate-workflow/cli.py](trailmate-workflow/src/trailmate_workflow/cli.py).

### Day 8: FastAPI basics

- **Path parameters** (`/books/{book_id}`) and **query parameters** (`?limit=10`) come from the function signature.
- **Request bodies** are Pydantic models. FastAPI validates them and returns **422** on bad input.
- **Docs:** `/docs` (Swagger) and `/redoc` are generated from your types.
- **Running it:** `uvicorn main:app --reload` for development.

```python
from fastapi import FastAPI, HTTPException, status
app = FastAPI(title="BookVerse")
BOOKS: dict[int, Book] = {}

@app.get("/books")
async def list_books(limit: int = 20, max_price: float | None = None) -> list[Book]:
    items = [b for b in BOOKS.values() if max_price is None or b.price <= max_price]
    return items[:limit]

@app.get("/books/{book_id}")
async def get_book(book_id: int) -> Book:
    if book_id not in BOOKS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "book not found")
    return BOOKS[book_id]

@app.post("/books", status_code=201)
async def create_book(book: Book) -> Book: ...
```

**In the repo:** every service's `api.py`, for example [trailmate-search/api.py](trailmate-search/src/trailmate_search/api.py).

### Day 9: FastAPI structure and dependency injection

- **`APIRouter`:** split endpoints into `routers/books.py` and friends, then `app.include_router(router, prefix="/books")`.
- **`Depends(fn)`:** FastAPI calls `fn` for each request and passes the result in. Use it for settings, DB sessions and the current user. Tests swap it with `app.dependency_overrides[fn] = fake`.
- **Middleware:** wraps every request (timing, request IDs, CORS).
- **Exception handlers:** `@app.exception_handler(MyError)` gives you one consistent error JSON shape.
- **Settings:** `pydantic-settings` `BaseSettings` reads environment variables and `.env`. Cache it with `@lru_cache`.

```python
from functools import lru_cache
from typing import Annotated
from fastapi import Depends, Request
from fastapi.responses import JSONResponse
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str                      # from DATABASE_URL; no default for secrets
    jwt_secret: str                        # from JWT_SECRET=${JWT_SECRET}

@lru_cache
def get_settings() -> Settings: return Settings()
SettingsDep = Annotated[Settings, Depends(get_settings)]

@app.exception_handler(InvalidBookError)
async def invalid_book(_: Request, exc: InvalidBookError) -> JSONResponse:
    return JSONResponse({"error": {"type": "invalid_book", "message": str(exc)}}, status_code=422)
```

**In the repo:**
- The app factory, lifespan and `Annotated[..., Depends(get_x)]` pattern in every service: [trailmate-agent/api.py](trailmate-agent/src/trailmate_agent/api.py).
- Settings: [trailmate-agent/config.py](trailmate-agent/src/trailmate_agent/config.py).
- Pure ASGI middleware: [request_id.py](trailmate-observability/src/trailmate_observability/request_id.py).
- A global error handler, the Java version: [ApiExceptionHandler.java](trailmate-search-java/src/main/java/com/iterforge/trailmate/search/api/ApiExceptionHandler.java).

### Day 10: PostgreSQL fundamentals

```sql
CREATE TABLE authors (id SERIAL PRIMARY KEY, name TEXT NOT NULL, bio TEXT);
CREATE TABLE books (
  id SERIAL PRIMARY KEY,
  title TEXT NOT NULL,
  isbn TEXT UNIQUE NOT NULL,
  price NUMERIC(8,2) NOT NULL CHECK (price > 0),
  stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
  author_id INTEGER NOT NULL REFERENCES authors(id)
);
CREATE INDEX books_author_id_idx ON books (author_id);          -- index foreign keys you join on

SELECT a.name, count(b.id) AS books FROM authors a
LEFT JOIN books b ON b.author_id = a.id GROUP BY a.name ORDER BY books DESC;   -- books per author
SELECT title, price FROM books WHERE price < 20 ORDER BY price;                  -- filter
```

- **Keys:**
  - A primary key identifies a row.
  - A foreign key enforces that a reference exists; `ON DELETE CASCADE` removes the children with it.
  - `UNIQUE` and `CHECK` push rules into the database.
- **`psql`:** `\dt` lists tables, `\d books` describes one, `\x` toggles expanded output.

**In the repo:** [infra/postgres/init/001_schema.sql](infra/postgres/init/001_schema.sql) has a PK, an FK with cascade, `UNIQUE (trail_id, section)`, an `IF NOT EXISTS`-idempotent schema, and a pgvector HNSW index.

### Day 11: SQLAlchemy 2.0 ORM and Alembic

- **Moving parts:**
  - **Engine:** the connection pool.
  - **Session:** a unit of work. Use one per request, and `commit()` once.
  - **Declarative models:** classes mapped to tables.
- **Alembic owns schema changes.**
  - `alembic revision --autogenerate -m "..."` *drafts* a migration.
  - You **review and edit** the draft; it goes through code review like any code.
  - Then `alembic upgrade head` applies it.
  - Never let the app create or alter tables at startup (`Base.metadata.create_all` in production is the ORM-changes-schema anti-pattern). The Java service shows the same rule: `spring.jpa.hibernate.ddl-auto=none`.

```python
from decimal import Decimal
from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase): pass

class Author(Base):
    __tablename__ = "authors"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    books: Mapped[list["Book"]] = relationship(back_populates="author")

class Book(Base):
    __tablename__ = "books"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    price: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    stock: Mapped[int] = mapped_column(default=0)
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"))
    author: Mapped[Author] = relationship(back_populates="books")
```

```bash
uv add sqlalchemy alembic psycopg2-binary      # PDF's driver; asyncpg on Day 12
alembic init migrations                         # then set sqlalchemy.url from ${DATABASE_URL} in env.py
alembic revision --autogenerate -m "create books and authors"   # READ the generated file
alembic upgrade head
```

**In the repo:** there is no SQLAlchemy. TrailMate uses raw SQL via psycopg ([repository.py](trailmate-search/src/trailmate_search/repository.py)), a hand-written schema file, and JPA in Java ([TrailChunkRepository.java](trailmate-search-java/src/main/java/com/iterforge/trailmate/search/data/TrailChunkRepository.java)). The ideas carry over: parameterized queries, pools, and a schema owned by a reviewed file.

### Day 12: async DB access and authentication

- **Async SQLAlchemy:**
  - Build the engine with `create_async_engine("postgresql+asyncpg://…")` and sessions with `async_sessionmaker`.
  - Provide the session through a dependency that `yield`s one per request.
  - Every query is awaited: `await session.execute(select(Book).where(...))`.
- **Passwords:** store a **hash** (bcrypt or argon2), never the password. The PDF names passlib; pwdlib is a maintained alternative.
- **JWTs:**
  - A JWT is a signed, *not encrypted*, token. Put only an id (`sub`) and an expiry (`exp`) in it, never secrets or personal data.
  - Sign it with a key from `${JWT_SECRET}`.
  - The PDF names python-jose; PyJWT is a common alternative.
- **`OAuth2PasswordBearer(tokenUrl="login")`:** a dependency that reads `Authorization: Bearer <token>`. Your `get_current_user` decodes the token and loads the user.
- **Stock decrement:** inside **one transaction**, lock the row first (`select(...).with_for_update()`), check the stock, then decrement. Otherwise two orders can both take the last copy.

```python
oauth2 = OAuth2PasswordBearer(tokenUrl="login")

async def get_current_user(token: Annotated[str, Depends(oauth2)], s: SettingsDep,
                           db: Annotated[AsyncSession, Depends(get_session)]) -> User:
    try:
        payload = jwt.decode(token, s.jwt_secret, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(401, "invalid token", headers={"WWW-Authenticate": "Bearer"})
    user = await db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(401, "invalid token")
    return user

@app.post("/orders", status_code=201)
async def place_order(body: OrderIn, user: Annotated[User, Depends(get_current_user)],
                      db: Annotated[AsyncSession, Depends(get_session)]) -> OrderOut:
    async with db.begin():                                   # one transaction
        book = (await db.execute(select(Book).where(Book.id == body.book_id)
                                 .with_for_update())).scalar_one()
        if book.stock < body.quantity:
            raise HTTPException(409, "insufficient stock")
        book.stock -= body.quantity
        ...
```

**In the repo:** no auth exists (every service binds to 127.0.0.1). Async DB access *does* exist: `psycopg_pool.AsyncConnectionPool` in [repository.py](trailmate-search/src/trailmate_search/repository.py). LiteLLM's master key is the closest thing to a credential check ([litellm/config.yaml](trailmate-workflow/litellm/config.yaml)).

### Day 13: testing APIs and Docker

- **Testing without a server:** `httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")` calls the app in-process.
  - `ASGITransport` **does not run the lifespan**. Override dependencies instead.
- **Test database:** point tests at a separate DB, e.g. `DATABASE_URL=${TEST_DATABASE_URL}`. Roll back or truncate between tests. Never use the dev DB.
- **Docker:**
  - A `Dockerfile` builds an image of your app.
  - `docker-compose.yml` runs the app and Postgres together.
  - Use `depends_on` with `condition: service_healthy` so the app waits for a healthy DB.

```dockerfile
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev
CMD ["uv", "run", "uvicorn", "bookverse.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**In the repo:**
- In-process API tests: [trailmate-workflow/tests/helpers.py](trailmate-workflow/tests/helpers.py), [trailmate-search/tests/test_search.py](trailmate-search/tests/test_search.py).
- Compose with a healthcheck, a `${VAR:?}` required secret and a 127.0.0.1-only port: [infra/docker-compose.yml](infra/docker-compose.yml).

### Day 14: demo and v1.0

- **Ship it:** finish the README (setup, architecture, endpoint list), tag a release (`git tag v1.0 && git push --tags`), and run a live walkthrough (register → login → browse → order → history → review).
- **Keep a decision log as you go.** TrailMate's "Decisions and why" tables in [BUILD-GUIDE.md](docs/phase-1/BUILD-GUIDE.md) are the model to copy.

### Phase 0 pitfalls

- Mutable default arguments (`def f(x=[])`): the list is shared across calls. Use `None` and create it inside.
- `except:` or `except BaseException:` swallows `KeyboardInterrupt` and `asyncio.CancelledError`.
- Calling blocking code (`requests`, `time.sleep`, CPU-heavy loops) inside `async def` freezes every request on that event loop.
- No `timeout=` on HTTP calls means a hung request waits forever.
- Floats for money: use `Decimal` / `NUMERIC`.
- A committed `.env` or a hard-coded JWT secret. Rotate it if it ever happens.
- Forgetting `uv sync` after adding `[project.scripts]` gives "command not found".

---

## Phase 1: Workflow orchestration with LangGraph

**Goal:** a deterministic chat service. Plain code classifies and routes; a model only writes text, through LiteLLM tiers over Ollama; replies stream over SSE; guardrail nodes check input and output. **Built in:** [trailmate-workflow/](trailmate-workflow/). **Full guide:** [docs/phase-1/BUILD-GUIDE.md](docs/phase-1/BUILD-GUIDE.md).

```text
START → receive → input_guardrail ─(blocked)→ blocked_reply ───────────┐
                                  └(allowed)→ classify ─→ trail_reply ──┤
                                                        ├→ general_reply┤
                                                        └→ reject_reply ┴→ output_guardrail → respond → END
```

### Concepts

| Concept | One-to-three line explanation | Where it lives |
|---|---|---|
| State | One `TypedDict` that every node reads; nodes return **partial updates** (only the keys they change) | [graph/state.py](trailmate-workflow/src/trailmate_workflow/graph/state.py) |
| Reducer | `Annotated[list, operator.add]` makes a key **accumulate** instead of being replaced; `trace` uses it so each node appends a step | [graph/state.py](trailmate-workflow/src/trailmate_workflow/graph/state.py) |
| Node | An async function: state in, partial update out | [graph/nodes.py](trailmate-workflow/src/trailmate_workflow/graph/nodes.py) |
| Edge / conditional edge | A fixed next step / a plain function that reads state and returns the next node's name (`Literal[...]` return type) | [graph/routing.py](trailmate-workflow/src/trailmate_workflow/graph/routing.py), [graph/builder.py](trailmate-workflow/src/trailmate_workflow/graph/builder.py) |
| Compile once | `graph.compile()` in the FastAPI lifespan; one compiled graph serves all requests | [api.py](trailmate-workflow/src/trailmate_workflow/api.py) |
| Rule-based classifier | Regex rules as data (`rule_id → pattern`), priority **reject → trail → general → default**, `\b` word boundaries, every matched rule id recorded | [classifier.py](trailmate-workflow/src/trailmate_workflow/classifier.py) |
| Node computes, edge reads | `classify` stores `category` in state and the trace; `route_by_category` only looks it up. A routing function's return value isn't saved, so a decision made there would be invisible | [graph/routing.py](trailmate-workflow/src/trailmate_workflow/graph/routing.py) |
| Normalization first | NFKC, delete every Unicode `Cf` (invisible) character, straighten apostrophes, collapse whitespace, so rules can't be dodged with odd characters | [normalize.py](trailmate-workflow/src/trailmate_workflow/normalize.py) |
| LiteLLM tiers | The app asks for `fast` or `smart`; [litellm/config.yaml](trailmate-workflow/litellm/config.yaml) maps them to `ollama_chat/llama3.2:1b` and `ollama_chat/qwen3:4b-instruct`, with a `smart → fast` fallback | [llm.py](trailmate-workflow/src/trailmate_workflow/llm.py) |
| `tier` vs `model` | `tier` = what the app requested; `model` = what the server reports answered | [llm.py](trailmate-workflow/src/trailmate_workflow/llm.py) |
| Model node factory | `make_model_reply_node(...)`: one implementation configured per path; on failure it returns a fixed fallback template (a code decision) | [graph/model_nodes.py](trailmate-workflow/src/trailmate_workflow/graph/model_nodes.py) |
| Custom stream | Nodes push `token`/`retract` with `get_stream_writer()`; a no-op under `ainvoke`, so the same node serves `/chat` and `/chat/stream` | [graph/events.py](trailmate-workflow/src/trailmate_workflow/graph/events.py) |
| `astream` v2 | `stream_mode=["updates","custom","values"], version="v2"` yields `{"type","ns","data"}`. `step` events are built **only from trace steps**, never raw updates | [streaming.py](trailmate-workflow/src/trailmate_workflow/streaming.py) |
| SSE | One long `text/event-stream` response with `event:`/`data:` lines and a blank line per event; POST, not GET (`EventSource` is GET-only and would leak text into URLs) | [streaming.py](trailmate-workflow/src/trailmate_workflow/streaming.py), [sse.py](trailmate-workflow/src/trailmate_workflow/sse.py) |
| Templates stream too | A templated path sends **exactly one** `token`; no fake typing. `done.response` is authoritative | [templates.py](trailmate-workflow/src/trailmate_workflow/templates.py) |
| Input guardrail | Blocks empty, too long, injection or abuse; **redacts** email, phone or a Luhn-valid card and continues | [guardrails/input_checks.py](trailmate-workflow/src/trailmate_workflow/guardrails/input_checks.py), [guardrails/patterns.py](trailmate-workflow/src/trailmate_workflow/guardrails/patterns.py) |
| Output guardrail | Runs on every reply, templates included: blocks a canary leak or abuse; redacts PII and links | [guardrails/output_checks.py](trailmate-workflow/src/trailmate_workflow/guardrails/output_checks.py), [graph/guardrail_nodes.py](trailmate-workflow/src/trailmate_workflow/graph/guardrail_nodes.py) |
| StreamGuard | Holds back the last 48 chars, releases at whitespace, never cuts through a pattern, redacts before release, can stop the stream | [guardrails/stream_guard.py](trailmate-workflow/src/trailmate_workflow/guardrails/stream_guard.py) |
| `retract` | "Discard the tokens shown so far and show `replacement`": used when the final check changes text already on screen | [graph/guardrail_nodes.py](trailmate-workflow/src/trailmate_workflow/graph/guardrail_nodes.py) |
| Canary | A secret marker appended to every system prompt; if it appears in output, the prompt leaked, so block and retract | [prompts.py](trailmate-workflow/src/trailmate_workflow/prompts.py) |
| Reject vs block | *Reject* (classifier) = "not what we do", polite and names the topic. *Block* (guardrail) = "won't process", generic for security | [classifier.py](trailmate-workflow/src/trailmate_workflow/classifier.py) vs [input_checks.py](trailmate-workflow/src/trailmate_workflow/guardrails/input_checks.py) |
| Metadata-only trace | Trace steps hold `{node, outcome, details, duration_ms}`, never user or model text; tests enforce it | [graph/state.py](trailmate-workflow/src/trailmate_workflow/graph/state.py) |

```python
# the whole Phase 1 graph in 10 lines (builder.py)
graph = StateGraph(TrailState)
graph.add_edge(START, "receive")
graph.add_edge("receive", "input_guardrail")
graph.add_conditional_edges("input_guardrail", route_after_input, ["blocked_reply", "classify"])
graph.add_conditional_edges("classify", route_by_category, list(REPLY_NODES))
for reply_node in (*REPLY_NODES, "blocked_reply"):
    graph.add_edge(reply_node, "output_guardrail")       # EVERY reply is checked
graph.add_edge("output_guardrail", "respond")
graph.add_edge("respond", END)
return graph.compile()
```

**SSE events:** `start {request_id}` → `step {node,outcome,details,duration_ms}` (one per node) → `token {text}` (many, or exactly one for a template) → optional `retract {reason,replacement}` → `done {…same as /chat}` or `error {message}`. There's a keep-alive `: ping` every 15 s.

### Key commands (from `trailmate-workflow/`)

```bash
uv sync --all-packages
ollama pull llama3.2:1b && ollama pull qwen3:4b-instruct
uv run python scripts/setup_env.py              # writes LITELLM_MASTER_KEY=${LITELLM_MASTER_KEY} into .env, never printed
uv run python scripts/run_proxy.py              # terminal 1: LiteLLM on :4000
uv run python scripts/warm_up.py                # avoid cold-start latency
uv run uvicorn trailmate_workflow.api:app --host 127.0.0.1 --port 8000
uv run trailmate chat "easy hike near a lake?"  # streamed, with steps
uv run trailmate chat --raw "hello!"            # raw SSE wire format
uv run trailmate graph                          # Mermaid diagram (computed locally)
uv run python scripts/demo_retract.py           # watch a canary leak get retracted
curl -N -X POST 127.0.0.1:8000/chat/stream -H 'content-type: application/json' -d '{"message":"hi"}'
uv run pytest -q                                # hermetic: no Ollama or proxy needed
RUN_INTEGRATION=1 uv run pytest -m integration -q
uv run ruff check . && uv run ruff format --check .
```

### Pitfalls

- **Matching:**
  - Substring matching: `"hi" in text` matches "hiking". Use `\b…\b`.
  - Rule order is policy: put trail before reject and "write a script to scrape trail data" slips through.
  - Over-broad reject or injection words (`function`, `tomorrow`, `act as`, case-insensitive `DAN`) block real hikers. Keep an ALLOW table.
- **Models:**
  - Use `ollama_chat/`, not `ollama/` (the old generate API).
  - Plain `qwen3:4b` is a *thinking* model: long silences. Use `qwen3:4b-instruct`.
  - Retries stack: app retries × proxy retries × timeout.
  - LiteLLM 1.110 refuses to start without a strong master key.
- **Async and streaming:**
  - `except Exception`, never `BaseException`: a client disconnect raises `CancelledError`, and swallowing it keeps burning model time.
  - `curl` without `-N` buffers the stream.
  - Forwarding raw `updates` leaks unredacted reply text. Adding `messages` mode duplicates every token.
- **Testing:** `ASGITransport` skips the lifespan; use `app.dependency_overrides[get_graph]`.
- **StreamGuard:**
  - One StreamGuard shared across requests mixes users' replies. Create it per call.
  - `finditer(text[start:])` creates a fake `\b` at the slice start. Use `finditer(text, start)`.
- **Logging:** your log lines don't appear under uvicorn unless the root level is set (`logging.basicConfig` in the lifespan; Phase 4's `configure_logging`).

---

## Phase 2: Applied vector search

**Goal:**
- An embedding service and a similarity search service over 16 trail write-ups.
- Your own chunking and retrieval design, validated on test queries and near-duplicate pairs.
- The search service rebuilt in Java with the same contract, plus written notes comparing the two.

**Built in:** [trailmate-embedder/](trailmate-embedder/), [trailmate-ingest/](trailmate-ingest/), [trailmate-search/](trailmate-search/), [trailmate-search-java/](trailmate-search-java/), [infra/](infra/), [data/phase-2/](data/phase-2/).

### The retrieval pipeline (as built)

```text
INGEST (once)                                       QUERY (per search)
trails/*.md                                         "a waterfall hike but not too crowded"
  │ parse.py: # title, *tagline*, ## sections,        │ embed_query (input_type="query")
  │           Details "- Key: Value" facts            ▼
  │ chunking.py: 1 chunk per ## section             vector (384 floats, unit length)
  │   label "<Trail> — <Section>: " + text            │ pgvector: ORDER BY embedding <=> query LIMIT 15
  │   Details rewritten as words                      ▼
  │ embed (input_type="document")                   15 candidate chunks (similarity = 1 - distance)
  ▼                                                   │ /rerank: cross-encoder reads (query, chunk) pairs
trails + trail_chunks (Postgres)                      ▼
  or data/index/{trails.json,chunks.jsonl}          best chunk per trail → top k trails (default 3)
```

### Concepts

| Concept | Explanation | Where it lives |
|---|---|---|
| Embedding | Text → a fixed-length vector where similar meaning means nearby vectors. **all-MiniLM-L6-v2**: 384 dimensions, ~90 MB, CPU-friendly | [model.py](trailmate-embedder/src/trailmate_embedder/model.py), [config.py](trailmate-embedder/src/trailmate_embedder/config.py) |
| Normalization | `normalize_embeddings=True` makes every vector length 1, so **cosine similarity = dot product** | [model.py](trailmate-embedder/src/trailmate_embedder/model.py) |
| Query vs document prefix | Some models (e5, bge) want different prefixes; MiniLM doesn't, so both default to empty, but the API already carries `input_type` | [trailmate-embedder/api.py](trailmate-embedder/src/trailmate_embedder/api.py) |
| Sync route for CPU work | `/embed` is a plain `def`, so FastAPI runs it in a thread pool and it never blocks the event loop | [trailmate-embedder/api.py](trailmate-embedder/src/trailmate_embedder/api.py) |
| Bi-encoder vs cross-encoder | Bi-encoder: embed query and chunk separately and compare vectors (fast, can be precomputed). **Cross-encoder** (ms-marco-MiniLM-L-6-v2): reads query + chunk *together* and scores them (accurate, slow), so use it only on the top candidates | [model.py](trailmate-embedder/src/trailmate_embedder/model.py) |
| Chunk by section | One chunk per `##` section; sections are short and single-topic, so no overlap is needed. Oversized sections split on sentences, keeping the label | [chunking.py](trailmate-ingest/src/trailmate_ingest/chunking.py) |
| Labelled chunks | Embed `"<Trail> — <Section>: <text>"` so the vector remembers which trail it came from; this is what keeps near-duplicates apart | [chunking.py](trailmate-ingest/src/trailmate_ingest/chunking.py) |
| Facts as words | Details rewritten: distance <4 km "short", ≤10 "medium length", else "long"; gain <50 m "flat", <200 "gentle", <600 "moderate", else "steep"; "dog-friendly" / "no dogs allowed". Embeddings understand words, not `Elevation Gain: 10 m` | `describe_details` in [chunking.py](trailmate-ingest/src/trailmate_ingest/chunking.py) |
| Structured columns too | Facts are also stored as columns (`difficulty`, `distance_km`…), so answers quote exact numbers | [001_schema.sql](infra/postgres/init/001_schema.sql), [load.py](trailmate-ingest/src/trailmate_ingest/load.py) |
| Idempotent load | Upsert the trail, delete its chunks, insert the new ones, all in **one transaction**. Running it twice gives the same rows | [load.py](trailmate-ingest/src/trailmate_ingest/load.py) |
| pgvector | `vector(384)` column; `<=>` = cosine **distance**; similarity = `1 - distance`; **HNSW** index with `vector_cosine_ops` for approximate nearest neighbours | [001_schema.sql](infra/postgres/init/001_schema.sql), [repository.py](trailmate-search/src/trailmate_search/repository.py) |
| Two backends, one interface | `PgvectorRepository` (async pool) and `InMemoryRepository` (numpy dot product over JSONL) both satisfy `ChunkRepository` | [repository.py](trailmate-search/src/trailmate_search/repository.py) |
| Two-stage retrieval | 15 vector candidates → cross-encoder rerank → **best chunk per trail** → top k | [service.py](trailmate-search/src/trailmate_search/service.py), [retrieval.py](trailmate-search/src/trailmate_search/retrieval.py) |
| Dedupe by trail | Several sections of one trail often match; returning three chunks of one trail hides the alternatives | `best_chunk_per_trail` in [retrieval.py](trailmate-search/src/trailmate_search/retrieval.py) |
| `score` vs `similarity` | `score` = the ranking score (rerank logit, unbounded); `similarity` = cosine of the best chunk (≤1) | [models.py](trailmate-search/src/trailmate_search/models.py) |
| Evaluation | hit@1 / hit@3 over 10 queries, plus 6 near-duplicate **pair** checks (does the right twin rank higher?) | [evaluate.py](trailmate-search/src/trailmate_search/evaluate.py), [test_queries.md](data/phase-2/test_queries.md) |

```python
# the whole search policy (service.py)
vector = await self._embedder.embed_query(query)
hits = await self._repository.nearest(vector, max(self._candidates, k))      # 15 candidates
if self._rerank and hits:
    scores = await self._embedder.rerank(query, [h.embedded_text for h in hits])
    hits = rescored(hits, scores)
results = best_chunk_per_trail(hits, k)                                       # dedupe, then top k
```

```sql
-- NEAREST_SQL (same in Python and Java)
SELECT c.trail_id, c.section, c.content, 1 - (c.embedding <=> %(query)s) AS similarity, t.name, ...
FROM trail_chunks c JOIN trails t ON t.trail_id = c.trail_id
ORDER BY c.embedding <=> %(query)s LIMIT %(limit)s;
```

### Measured results (10 test queries)

| Setup | hit@1 | hit@3 | Near-duplicate pairs |
|---|---|---|---|
| Vector only (no rerank) | 6/10 | — | 4/6 |
| **Vector + cross-encoder rerank** (default) | **10/10** | **10/10** | **5/6** |

- **The one remaining miss:** "quiet version of the popular waterfall hike" should favour Cascade Falls Extension over Cascade Falls Loop. It's left for the Phase 3 agent to disambiguate (the close-call flag).
- **The dataset's traps:**
  - one very short doc (`meadowbrook-path`);
  - one long, six-section doc (`thunder-gorge-trail`);
  - two near-duplicate pairs: Cascade Falls Loop / Extension, and Willow Creek Wander / Old Mill Loop.
- **Chunk count:** 51 chunks in total (`test_whole_dataset_gives_51_chunks`).

### Python vs Java (what genuinely differs)

| Topic | Python | Java (Spring Boot) |
|---|---|---|
| Concurrency | one event loop, `async`/`await`; a blocking call stalls everyone | a thread per request (Tomcat); optional virtual threads |
| DI | built by hand in `create_app` + `Depends` | Spring container builds beans, constructor injection |
| Validation status | FastAPI → 422 | Spring → 400 by default; `ApiExceptionHandler` maps it to 422 |
| Vector parameter | `register_vector` adapter sends numpy arrays | vector sent as text `'[0.1,…]'` + `CAST(:query AS vector)` in a **native** query (JPQL can't express `<=>`) |
| HTTP client | httpx, imperative | **Feign** interface, declarative; a `RequestInterceptor` adds headers |
| JSON names | snake_case fields | camelCase + `spring.jackson.property-naming-strategy=SNAKE_CASE` |
| Schema | never touched | `spring.jpa.hibernate.ddl-auto=none` |
| Tests | pytest + hand-written fakes + ASGITransport | JUnit + Mockito + `@WebMvcTest` slice + MockMvc |
| Build | uv + `uv.lock` | Gradle wrapper + Spring BOMs |

Full notes: [PYTHON_VS_JAVA.md](docs/phase-2/PYTHON_VS_JAVA.md). Java layout: [SearchService.java](trailmate-search-java/src/main/java/com/iterforge/trailmate/search/service/SearchService.java), [TrailChunkRepository.java](trailmate-search-java/src/main/java/com/iterforge/trailmate/search/data/TrailChunkRepository.java), [EmbedderClient.java](trailmate-search-java/src/main/java/com/iterforge/trailmate/search/embedder/EmbedderClient.java), [application.properties](trailmate-search-java/src/main/resources/application.properties).

### Key commands

```bash
# Postgres + pgvector (first start runs infra/postgres/init/001_schema.sql)
cp infra/.env.example infra/.env                 # then add POSTGRES_PASSWORD=${POSTGRES_PASSWORD} (your own value)
docker compose -f infra/docker-compose.yml --env-file infra/.env up -d

cd trailmate-embedder && uv run trailmate-embedder               # :8001, /docs
cd trailmate-ingest && uv run trailmate-ingest --dry-run         # show chunks, embed nothing
uv run trailmate-ingest --target jsonl                           # → data/index/ (no DB needed)
DATABASE_URL=postgresql://trailmate:${POSTGRES_PASSWORD}@127.0.0.1:5433/trailmate \
  uv run trailmate-ingest --target postgres
cd trailmate-search && SEARCH_BACKEND=memory uv run trailmate-search   # or DATABASE_URL=… for pgvector
uv run trailmate-search-eval                                     # hit@1, hit@3, pairs (in-process)
uv run trailmate-search-eval --url http://127.0.0.1:8002         # against a running service
curl -s -X POST 127.0.0.1:8002/search -H 'content-type: application/json' -d '{"query":"easy walk past old ruins","k":3}'
cd trailmate-search-java && ./gradlew test                       # no DB or Docker needed
set -a; source ../infra/.env; set +a; ./gradlew bootRun          # :8003, password from env, never printed
```

### Pitfalls

- **Changing the embedding model changes the vector size.** Then the `vector(384)` column and every stored embedding must change too. Re-ingest.
- **Embed queries and documents the same way** (same model, same normalization, the right prefix).
- **Raw facts like `Dogs Allowed: Yes` embed poorly.** Phrase them the way users ask.
- **Returning chunks instead of trails** hides alternatives. Dedupe by trail.
- **`<=>` is a distance (lower is closer)**, not a similarity. Sort ascending on distance.
- **CPU work in an `async def` route** blocks the event loop. Use a sync route or a thread.
- **Java:**
  - Unquoted aliases fold to lowercase (`trailid`), so the projection getters return null. Double-quote them.
  - Jackson 3 lives in the `tools.jackson` package, not `com.fasterxml`.
- **Never let Hibernate/JPA create tables.** The schema file is the single owner.

---

## Phase 3: Agentic systems design

**Goal:**
- Replace Phase 1's rule-based classifier with a model that decides: answer directly, call the search tool, or ask a clarifying question.
- Handle ambiguity, and add a chat UI.
- Write a retro.

**Built in:** [trailmate-agent/](trailmate-agent/).

```text
START → receive → input_guardrail ─(blocked)→ blocked_reply ───────────────┐
                                  └(allowed)→ agent ─(answer)───────────────┤
                                               ↑  └─(search)→ tools ─┐      │
                                               └─────────────────────┘      │
                                                  └─(clarify)→ clarify ─────┤
                                                      output_guardrail → respond → END
```

### Concepts

| Concept | Explanation | Where it lives |
|---|---|---|
| Workflow vs agent | Workflow: code chose the path in advance. Agent: the model chooses the next step at runtime (tool or answer). Guardrails stay deterministic | [builder.py](trailmate-agent/src/trailmate_agent/builder.py) |
| Reuse, don't rewrite | `receive`, `input_guardrail`, `blocked_reply`, `output_guardrail` and `respond` are Phase 1's nodes, unchanged; `AgentState` keeps Phase 1's keys | [state.py](trailmate-agent/src/trailmate_agent/state.py), [builder.py](trailmate-agent/src/trailmate_agent/builder.py) |
| Tool schemas | Pydantic models → OpenAI tool JSON (`convert_to_openai_tool`); names `search_trails` and `ask_clarifying_question`, **each with a `reason` argument** so the model states why | [tools.py](trailmate-agent/src/trailmate_agent/tools.py) |
| `bind_tools` | `model.bind_tools(TOOLS)` offers tools; the model *asks* for a call (`AIMessage.tool_calls`); a graph node decides whether to run it | [nodes.py](trailmate-agent/src/trailmate_agent/nodes.py) |
| Decision from the message | `route_after_agent` reads `tool_calls`: none → answer; `ask_clarifying_question` → clarify; else → tools. Plain code, no second model call | [nodes.py](trailmate-agent/src/trailmate_agent/nodes.py) |
| Agent loop | `tools → agent` edge: results go back as `ToolMessage`s and the model decides again | [builder.py](trailmate-agent/src/trailmate_agent/builder.py) |
| Limits in code | `max_searches=2` per message; once reached, the model is called **without tools bound**, so it must answer. Extra or parallel calls get an error `ToolMessage` | `make_agent_node`, `make_tools_node` in [nodes.py](trailmate-agent/src/trailmate_agent/nodes.py), [config.py](trailmate-agent/src/trailmate_agent/config.py) |
| `add_messages` reducer | The turn's messages (question, tool calls, results) accumulate with LangGraph's message reducer; `decisions` accumulate with `operator.add` | [state.py](trailmate-agent/src/trailmate_agent/state.py) |
| Close call | `close_call = top1.score - top2.score < 1.0` is passed to the model, which then describes both options and asks the user to pick | `summarize_results` in [tools.py](trailmate-agent/src/trailmate_agent/tools.py) |
| Ambiguity strategies | (1) clarifying question for vague requests; (2) disambiguate between close results; (3) state an assumption if picking anyway | [prompts.py](trailmate-agent/src/trailmate_agent/prompts.py) |
| Grounding prompt | "You know NO trails yourself: every trail name and fact must come from search_trails results" | [prompts.py](trailmate-agent/src/trailmate_agent/prompts.py) |
| Multi-turn memory | `ConversationStore` keyed by `thread_id`: the last 12 messages (normalized and redacted user text + final replies), LRU over 1000 threads, saved in SQLite (`data/agent/conversations.sqlite3`) with each turn's trace for the page. Tool calls aren't replayed to the model. Blocked messages never enter history | [memory.py](trailmate-agent/src/trailmate_agent/memory.py), [api.py](trailmate-agent/src/trailmate_agent/api.py) |
| Tool failure ≠ user failure | Search down → an error `ToolMessage` to the model, which tells the user honestly; model down → a fixed `FALLBACK_REPLY` | [nodes.py](trailmate-agent/src/trailmate_agent/nodes.py) |
| Streaming | SSE `start`/`step`/`token`/`tool`/`retract`/`done`; `tool` events (`start`, `done` with result names and close_call, `error`) let the UI show "searching…". A StreamGuard per agent step | [streaming.py](trailmate-agent/src/trailmate_agent/streaming.py), `emit_tool` in [nodes.py](trailmate-agent/src/trailmate_agent/nodes.py) |
| Chat UI | One HTML file: `fetch` POST + `response.body.getReader()` + `TextDecoder`, handles `retract`. History sidebar from `GET /conversations`; a trace panel per answer built from `step`/`tool`/`done` events plus the saved turn; "View in Langfuse" links by request id | [static/index.html](trailmate-agent/src/trailmate_agent/static/index.html) |
| Decision eval | 8 cases × N runs; prints expected vs actual first decision | [scripts/decision_check.py](trailmate-agent/scripts/decision_check.py) |

```python
# limits live in code, not the prompt (nodes.py)
searches_left = state.get("searches", 0) < settings.max_searches
llm = with_tools if searches_left else model          # no tools bound → the model must answer
...
def route_after_agent(state) -> Literal["tools", "clarify", "output_guardrail"]:
    last = state["messages"][-1]
    if state.get("fallback_used") or not last.tool_calls:
        return "output_guardrail"
    return "clarify" if last.tool_calls[0]["name"] == CLARIFY_TOOL else "tools"
```

### Live finding: the prompt fix

- **Before the fix:** qwen3:4b-instruct answered "a short flat walk for a toddler" **without searching** and invented trail facts. A small model treats a vague-sounding request as "general advice".
- **The fix:**
  - Tell it it knows *no* trails ("You know NO trails yourself…").
  - Name that exact kind of request as one that needs `search_trails`.
- **After the fix:** **16/16** correct decisions on `scripts/decision_check.py` (8 cases × 2 runs).
- **Lesson:** measure prompt changes with a decision table, not by eyeballing one chat. Model output varies, so run each case more than once.

### Key commands (from `trailmate-agent/`; needs the proxy, search and embedder running)

```bash
uv sync --all-packages
uv run trailmate-agent                                   # :8010; open http://127.0.0.1:8010 for the chat UI
curl -s -X POST 127.0.0.1:8010/chat -H 'content-type: application/json' \
  -d '{"message":"a short flat walk for a toddler"}' | jq '{decisions, searches, response}'
curl -N -X POST 127.0.0.1:8010/chat/stream -H 'content-type: application/json' \
  -d '{"message":"recommend a trail","thread_id":"demo-thread-1"}'
uv run python scripts/decision_check.py --runs 2         # the 8-case decision table
uv run pytest -q                                         # fakes only: no model or search needed
```

### Pitfalls

- **Trusting the prompt to enforce limits.** The cap is enforced by unbinding tools and by the `tools` node. The prompt only explains the cap.
- **Small models skip tools and hallucinate.** Ground them explicitly and test the borderline phrasings.
- **Feeding the whole search JSON to the model.** `summarize_results` trims it to quotable facts plus a 280-char snippet, which saves context and reduces invention.
- **Keeping tool messages in long-term history** fills a small model's context. Keep only user text and final replies.
- **Storing raw user text in memory.** Store the normalized, *redacted* `text`, never `message`.
- **A `thread_id` from the client is untrusted.** It's validated by a regex pattern and a max length in [schemas.py](trailmate-agent/src/trailmate_agent/schemas.py).
- **Separators between steps:** text from two agent steps in one reply needs a separator (`"\n\n"`), or the words run together.

---

## Phase 4: Observability and instrumentation

**Goal:**
- A local Langfuse instance with every node, tool call and decision traced.
- structlog JSON logs correlated by one request ID across services.
- A live walkthrough and a retro.

**Built in:** [trailmate-observability/](trailmate-observability/) (shared package), wired into the workflow, agent, search and embedder; [infra/langfuse/](infra/langfuse/).

### Concepts

| Concept | Explanation | Where it lives |
|---|---|---|
| Structured logging | Every line is one JSON object: `service`, `level`, `timestamp`, `event`, `request_id`, plus metadata fields. stdlib `logging` (uvicorn, httpx) goes through the same formatter | [logs.py](trailmate-observability/src/trailmate_observability/logs.py) |
| Metadata only | Logs hold ids, routes, counts, timings, never the user's message or the model's reply (e.g. `query_chars=len(query)`, not the query) | [trailmate-search/api.py](trailmate-search/src/trailmate_search/api.py), `finished` in [trailmate-agent/api.py](trailmate-agent/src/trailmate_agent/api.py) |
| Request ID | One per chat: the caller's `X-Request-ID` if it matches a safe alphabet (8–64 chars), else `uuid4().hex` (32 hex). Echoed in the response header | [request_id.py](trailmate-observability/src/trailmate_observability/request_id.py) |
| `ContextVar` + structlog contextvars | The middleware binds `request_id` once; every log line in that request (and its tasks) gets it automatically; it's cleared afterwards so ids never leak between requests | [request_id.py](trailmate-observability/src/trailmate_observability/request_id.py) |
| Pure ASGI middleware | Not `BaseHTTPMiddleware`, so streaming responses aren't buffered | [request_id.py](trailmate-observability/src/trailmate_observability/request_id.py) |
| Propagation | `outgoing_headers()` adds `X-Request-ID` to calls **agent → search → embedder**. Java: `RequestIdFilter` (MDC) + Feign `RequestIdForwarder` | [tools.py](trailmate-agent/src/trailmate_agent/tools.py), [embedder_client.py](trailmate-search/src/trailmate_search/embedder_client.py), [RequestIdFilter.java](trailmate-search-java/src/main/java/com/iterforge/trailmate/search/requestid/RequestIdFilter.java), [RequestIdForwarder.java](trailmate-search-java/src/main/java/com/iterforge/trailmate/search/requestid/RequestIdForwarder.java) |
| Trace = request | The Langfuse trace id **is** the request id (both 32 hex), so a log line finds its trace and vice versa; non-hex ids get a stable derived trace id. Session id = `thread_id` | [tracing.py](trailmate-observability/src/trailmate_observability/tracing.py) |
| Spans from callbacks | Langfuse's LangChain `CallbackHandler` in the graph `config` turns every node, LLM call (a *generation*) and tool call into nested observations under the root span `chat` (observation type `agent`), with the graph run as `graph` beneath it | [tracing.py](trailmate-observability/src/trailmate_observability/tracing.py) |
| Span vs generation | Span = a unit of work (a node, a tool). Generation = a model call, with model name, prompt and completion, and token usage | Langfuse concepts; created by the handler |
| Decisions, not just steps | The root span's output is `decision_record`: route, `decisions` in order, each tool call with its `query` and `reason`, searches, blocked, fallback, response | [trailmate-agent/tracing.py](trailmate-agent/src/trailmate_agent/tracing.py) |
| Masking | Langfuse's `mask=` hook runs on every input, output and metadata value before it leaves the process: Phase 1's PII redaction + canary removal, walking nested dicts and lists | [trace_mask.py](trailmate-workflow/src/trailmate_workflow/guardrails/trace_mask.py) |
| Off by default | No `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` → `Tracing(None)`, and every call is a cheap no-op | `Tracing.from_env` in [tracing.py](trailmate-observability/src/trailmate_observability/tracing.py) |
| Flush on shutdown | Spans are batched; `tracer.shutdown()` in the lifespan flushes them | [trailmate-agent/api.py](trailmate-agent/src/trailmate_agent/api.py) |
| Local Langfuse stack | web + worker + Postgres + ClickHouse + Redis + MinIO; every secret is a `${VAR:?}` from a generated, git-ignored `.env`; ports bound to 127.0.0.1 | [infra/langfuse/docker-compose.yml](infra/langfuse/docker-compose.yml), [make_env.py](infra/langfuse/make_env.py) |

```python
# one chat = one trace (trailmate-agent/api.py)
with tracer.request(request_id=state["request_id"], session_id=state["thread_id"], name="chat") as trace:
    final = await graph.ainvoke(state, config=trace.config)     # config carries the CallbackHandler
    trace.finish(decision_record(final))                        # decisions + tool calls + reasons
```

```json
{"service":"trailmate-search","level":"info","timestamp":"…","event":"search","request_id":"<32 hex>","query_chars":31,"k":3,"results":["old-mill-loop","…"],"took_ms":131.2}
```

### What was verified, and how

| Claim | Verified how |
|---|---|
| One request ID correlates log lines across **agent, search and embedder** | **Live**, with 3 running services |
| Each node is a span in one trace named by the request id; decisions and tool `reason` appear in the root output; masking applies | **Only with an in-memory OpenTelemetry exporter** in tests ([test_observability.py](trailmate-agent/tests/test_observability.py), [test_tracing.py](trailmate-workflow/tests/test_tracing.py), [observability tests](trailmate-observability/tests/test_observability.py)) |
| The Langfuse UI showing a real trace | **Not run.** Docker wasn't available, so the Langfuse stack was never started. This is yours to do |

### Key commands

```bash
uv run --no-project python infra/langfuse/make_env.py            # once: writes infra/langfuse/.env + app.env, prints no secrets
docker compose -f infra/langfuse/docker-compose.yml --env-file infra/langfuse/.env up -d
open http://localhost:3000                                       # log in with the generated local user
set -a; source infra/langfuse/app.env; set +a                    # exports LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL
cd trailmate-agent && uv run trailmate-agent                     # startup log shows tracing=true

# follow one request end to end
curl -s -X POST 127.0.0.1:8010/chat -H 'content-type: application/json' \
  -H 'X-Request-ID: 0123456789abcdef0123456789abcdef' -d '{"message":"something with a waterfall"}' >/dev/null
grep 0123456789abcdef0123456789abcdef agent.log search.log embedder.log   # if you tee'd each service's stdout
LOG_JSON=false uv run trailmate-agent                            # colored console logs for local reading
uv run pytest -q                                                 # in trailmate-observability/: middleware, logs, in-memory spans
```

### Pitfalls

- **`BaseHTTPMiddleware` buffers streaming responses** and can break SSE. Write the middleware as pure ASGI.
- **Not clearing contextvars or the MDC** at the end of a request: reused threads and tasks leak the previous request's id.
- **Echoing a caller's header unchecked** lets anyone write arbitrary text into your logs. Validate it against a safe alphabet and length.
- **Traces without a mask** contain the raw message (before redaction) and the system prompt's canary.
- **Logging the query "for debugging"** is a PII leak. Log `query_chars`.
- **Forgetting to flush or shut down** the tracer loses the last spans.
- **A "step ran" trace isn't enough.** Put *what was decided and why* (tool, query, reason) where you can read it without the code.
- **Langfuse secrets:**
  - `make_env.py` refuses to overwrite; the DB volumes keep the first passwords.
  - To start over: `down -v`, delete both files, rerun.

---

## Cross-cutting: tests, config and secrets, async, security rules

### Testing with fakes (no network, no model, no DB)

| Technique | Example | Where |
|---|---|---|
| Dependency override | `app.dependency_overrides[get_graph] = lambda: graph` | [trailmate-workflow/tests/helpers.py](trailmate-workflow/tests/helpers.py) |
| In-process HTTP | `httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")` | [test_search.py](trailmate-search/tests/test_search.py) |
| Scripted chat model | A real `BaseChatModel` subclass that streams scripted chunks, can `fail_after=N`, and records `seen` prompts | `ScriptedChatModel` in [helpers.py](trailmate-workflow/tests/helpers.py) |
| Scripted tool model | Plays `says(...)` / `calls(tool, **args)` turns; records whether tools were offered | `ScriptedToolModel` in [fakes.py](trailmate-agent/tests/fakes.py) |
| Fake service | `FakeSearch(results=…, down=True)` records queries and headers | [fakes.py](trailmate-agent/tests/fakes.py) |
| Protocol + fake | Anything with `.embed()` satisfies `Embedder`; inject it through `create_app(load_embedder=...)` | [model.py](trailmate-embedder/src/trailmate_embedder/model.py), [test_api.py](trailmate-embedder/tests/test_api.py) |
| Mock HTTP transport | `EmbedderClient(url, transport=httpx.MockTransport(handler))` | [test_search.py](trailmate-search/tests/test_search.py), [embedder_client.py](trailmate-search/src/trailmate_search/embedder_client.py) |
| In-memory span exporter | OpenTelemetry `InMemorySpanExporter` captures Langfuse spans in tests | [trailmate-observability/tests](trailmate-observability/tests/test_observability.py) |
| Table tests | `@pytest.mark.parametrize` rows for ALLOW, BLOCK and REDACT | [test_input_checks.py](trailmate-workflow/tests/test_input_checks.py) |
| Property / fuzz tests | 200 random chunkings: stream output == full check | [test_stream_guard.py](trailmate-workflow/tests/test_stream_guard.py) |
| Mutation check | Put a bug in by hand; the test must fail (the shared-StreamGuard test) | BUILD-GUIDE "The review" |
| Synthetic PII | Reserved values only (example.com, 555-01xx, a network test card) in one file | [tests/fake_pii.py](trailmate-workflow/tests/fake_pii.py) |
| Opt-in live tests | `@pytest.mark.integration`, run with `RUN_INTEGRATION=1` | [test_integration.py](trailmate-workflow/tests/test_integration.py) |
| Java equivalents | Mockito `@Mock`, `@WebMvcTest` + MockMvc, `@MockitoBean`, `@ParameterizedTest` | [trailmate-search-java/src/test](trailmate-search-java/src/test/java/com/iterforge/trailmate/search/) |

**Rule:** TDD. Write the test, watch it fail for the right reason, then make it pass. A test you've never seen fail proves nothing.

### Config and secrets

- **Settings come from the environment** via `pydantic-settings` (or Spring's `${ENV:default}`). Defaults are only for non-secrets.
- **Secret handling:**
  - Secrets go in git-ignored `.env` files that scripts generate on your machine (`setup_env.py`, `make_env.py`, `openssl rand`). The scripts never print them.
  - Hold keys in `SecretStr`, so they don't show in reprs or logs.
  - `AliasChoices("LITELLM_API_KEY", "LITELLM_MASTER_KEY")` lets one key serve two names.
  - Compose's `${VAR:?message}` refuses to start without the variable, instead of silently using a blank.
- **Java:** the datasource password has no default: `${SPRING_DATASOURCE_PASSWORD:${POSTGRES_PASSWORD}}`.
- **Precedence:** an exported shell variable beats `.env`. If the app and the proxy disagree on a key (`AuthenticationError`), `unset` the shell variables.
- **If a real secret ever lands in git:** remove it, **rotate it**, and treat the old value as public.

```bash
# placeholders only; real values are generated into .env
LITELLM_MASTER_KEY=${LITELLM_MASTER_KEY}
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
DATABASE_URL=postgresql://trailmate:${POSTGRES_PASSWORD}@127.0.0.1:5433/trailmate
LANGFUSE_PUBLIC_KEY=${LANGFUSE_PUBLIC_KEY}
LANGFUSE_SECRET_KEY=${LANGFUSE_SECRET_KEY}
LANGFUSE_BASE_URL=http://localhost:3000
```

### Async essentials

| Rule | Why | Example |
|---|---|---|
| Never block the loop in `async def` | One event loop serves every request | `/embed` is a sync `def` (thread pool); psycopg's **async** pool |
| Reuse clients; close them in the lifespan | Connection pooling; no leaked sockets | `await embedder.close()` after `yield` |
| Catch `Exception`, not `BaseException` | `CancelledError` must propagate on disconnect | [model_nodes.py](trailmate-workflow/src/trailmate_workflow/graph/model_nodes.py) |
| Per-request state stays per request | Shared mutable objects mix users' data | StreamGuard created per call/step |
| `ContextVar` for request-scoped data | Follows the task, not the thread | `_request_id` in [request_id.py](trailmate-observability/src/trailmate_observability/request_id.py) |
| Lifespan for startup and shutdown | Load models and compile graphs once | every `api.py` |
| Keep per-chunk work constant when streaming | Quadratic rescans stall the loop | StreamGuard tracks how far it has checked |
| Sync vs async in Java | Spring MVC blocks a thread per request; virtual threads park cheaply | [application.properties](trailmate-search-java/src/main/resources/application.properties) |

### Security rules used in this build

1. **Fail closed:** reject beats trail; injection is blocked with a generic reply.
2. **Normalize before checking** (NFKC, invisible characters, apostrophes).
3. **Redact PII before the model, the logs and the traces.** Block attacks; redact the user's own data.
4. **Check output too:** a canary for prompt leaks, links (invented without data), PII, abuse. Stream through a holdback; `retract` if needed.
5. **The model never routes refusals or enforces limits;** code does (fixed reject templates, search cap, fallback).
6. **Logs and traces are metadata only;** traces are masked.
7. **Validate everything that crosses a boundary:** request bodies (Pydantic, Bean Validation), `thread_id`, incoming `X-Request-ID`.
8. **Bind services to 127.0.0.1;** compose ports too.
9. **No secrets in files you commit;** generated `.env` files; `${VAR}` placeholders.
10. **Schema changes go through the reviewed schema file** (or reviewed migrations): `ddl-auto=none`, never ORM auto-create.
11. **Branch and PR;** never push to main or force-push.
12. **`draw_mermaid()` locally,** not `draw_mermaid_png()`, which sends your graph to an external service.

---

## Glossary

| Term | Meaning here |
|---|---|
| Agent | A model that chooses its next step (tool or answer) at runtime |
| ANN / HNSW | Approximate nearest neighbour search; HNSW is the graph-based index pgvector uses |
| ASGI | Python's async web server interface (uvicorn ↔ FastAPI/Starlette) |
| Bi-encoder / cross-encoder | Embed separately and compare / score a (query, passage) pair together |
| Canary | A secret marker in the system prompt; seeing it in output means the prompt leaked |
| Checkpointer | LangGraph's persistence for state per thread (the next step up from `ConversationStore`) |
| Chunk | A piece of a document embedded as one vector (here: one `##` section) |
| Close call | Top-2 rerank scores differ by less than 1.0, so the agent asks the user to choose |
| Conditional edge | A function that picks the next node from state |
| Contextvar | A per-task variable (`contextvars.ContextVar`); async-safe request scope |
| Cosine similarity | The angle-based similarity of two vectors; equals the dot product for unit vectors |
| Fallback | A fixed reply when a model call fails, or LiteLLM's `smart → fast` model switch |
| Feign | A declarative Java HTTP client generated from an interface |
| Generation | A Langfuse observation for one model call |
| Guardrail | A node that allows, blocks or redacts text by rule |
| hit@k | Was a correct answer in the top k results? |
| Holdback | The characters the StreamGuard keeps unreleased (48) |
| Lifespan | FastAPI's startup/shutdown context manager |
| MDC | Java's per-thread logging context (SLF4J), the Java twin of a contextvar |
| Reducer | How a state key merges updates (`operator.add`, `add_messages`) |
| Request ID | One id per chat, carried in `X-Request-ID`, logs and the trace id |
| Rerank | Re-scoring candidates with a slower, better model |
| Retract | An SSE event replacing text already shown |
| Span | A traced unit of work with a start, an end and attributes |
| SSE | Server-Sent Events: one streamed HTTP response of `event:`/`data:` blocks |
| Tier | A model alias in LiteLLM (`fast`, `smart`) |
| Tool call | The model's structured request to run a function with arguments |
| Trace | All spans for one request; here the trace id is the request id |

---

## Which file does what

| File | Phase | What it does |
|---|---|---|
| [trailmate-workflow/.../graph/state.py](trailmate-workflow/src/trailmate_workflow/graph/state.py) | 1 | `TrailState`, `trace_step`, the trace reducer |
| [trailmate-workflow/.../graph/builder.py](trailmate-workflow/src/trailmate_workflow/graph/builder.py) | 1 | Wires the 9-node graph |
| [trailmate-workflow/.../graph/nodes.py](trailmate-workflow/src/trailmate_workflow/graph/nodes.py) | 1 | `receive`, `classify`, `reject_reply`, `respond` |
| [trailmate-workflow/.../graph/model_nodes.py](trailmate-workflow/src/trailmate_workflow/graph/model_nodes.py) | 1 | Streaming model reply nodes + fallback |
| [trailmate-workflow/.../graph/guardrail_nodes.py](trailmate-workflow/src/trailmate_workflow/graph/guardrail_nodes.py) | 1 | Input/output guardrail and blocked-reply nodes (reused in Phase 3) |
| [trailmate-workflow/.../graph/routing.py](trailmate-workflow/src/trailmate_workflow/graph/routing.py) | 1 | `route_after_input`, `route_by_category` |
| [trailmate-workflow/.../graph/events.py](trailmate-workflow/src/trailmate_workflow/graph/events.py) | 1 | `emit_token`, `emit_retract` |
| [trailmate-workflow/.../classifier.py](trailmate-workflow/src/trailmate_workflow/classifier.py) | 1 | Regex rules and priority order |
| [trailmate-workflow/.../guardrails/patterns.py](trailmate-workflow/src/trailmate_workflow/guardrails/patterns.py) | 1 | Shared regexes, `redact_pii`, Luhn, digit runs |
| [trailmate-workflow/.../guardrails/stream_guard.py](trailmate-workflow/src/trailmate_workflow/guardrails/stream_guard.py) | 1 | Holdback buffer for streamed text |
| [trailmate-workflow/.../guardrails/trace_mask.py](trailmate-workflow/src/trailmate_workflow/guardrails/trace_mask.py) | 4 | Langfuse mask: PII + canary |
| [trailmate-workflow/.../streaming.py](trailmate-workflow/src/trailmate_workflow/streaming.py) | 1 | Graph stream → SSE events |
| [trailmate-workflow/litellm/config.yaml](trailmate-workflow/litellm/config.yaml) | 1 | Tiers, fallback, timeouts, master key from env |
| [trailmate-embedder/.../api.py](trailmate-embedder/src/trailmate_embedder/api.py) | 2 | `POST /embed`, `POST /rerank`, `/health` |
| [trailmate-embedder/.../model.py](trailmate-embedder/src/trailmate_embedder/model.py) | 2 | `Embedder`/`Reranker` protocols, sentence-transformers wrappers |
| [trailmate-ingest/.../parse.py](trailmate-ingest/src/trailmate_ingest/parse.py) | 2 | Markdown → `Trail` (sections + facts) |
| [trailmate-ingest/.../chunking.py](trailmate-ingest/src/trailmate_ingest/chunking.py) | 2 | Labelled section chunks, facts as words |
| [trailmate-ingest/.../load.py](trailmate-ingest/src/trailmate_ingest/load.py) | 2 | Idempotent Postgres load, or JSONL |
| [trailmate-ingest/.../cli.py](trailmate-ingest/src/trailmate_ingest/cli.py) | 2 | `trailmate-ingest` command |
| [trailmate-search/.../service.py](trailmate-search/src/trailmate_search/service.py) | 2 | Embed → nearest → rerank → best per trail |
| [trailmate-search/.../retrieval.py](trailmate-search/src/trailmate_search/retrieval.py) | 2 | `ChunkHit`, `rescored`, `best_chunk_per_trail` |
| [trailmate-search/.../repository.py](trailmate-search/src/trailmate_search/repository.py) | 2 | pgvector and in-memory backends, `NEAREST_SQL` |
| [trailmate-search/.../evaluate.py](trailmate-search/src/trailmate_search/evaluate.py) | 2 | hit@1, hit@3 and pair evaluation |
| [trailmate-search/.../models.py](trailmate-search/src/trailmate_search/models.py) | 2 | The search contract (shared with Java) |
| [trailmate-search-java/](trailmate-search-java/) | 2, 4 | Same contract in Spring Boot; request-id filter + Feign forwarder |
| [infra/postgres/init/001_schema.sql](infra/postgres/init/001_schema.sql) | 2 | `trails`, `trail_chunks`, `vector(384)`, HNSW |
| [trailmate-agent/.../builder.py](trailmate-agent/src/trailmate_agent/builder.py) | 3 | The agent graph |
| [trailmate-agent/.../nodes.py](trailmate-agent/src/trailmate_agent/nodes.py) | 3 | `agent`, `tools`, `clarify` nodes; routing |
| [trailmate-agent/.../tools.py](trailmate-agent/src/trailmate_agent/tools.py) | 3 | Tool schemas, `SearchClient`, `summarize_results` (close call) |
| [trailmate-agent/.../prompts.py](trailmate-agent/src/trailmate_agent/prompts.py) | 3 | The agent system prompt |
| [trailmate-agent/.../memory.py](trailmate-agent/src/trailmate_agent/memory.py) | 3 | `ConversationStore` by `thread_id` |
| [trailmate-agent/.../api.py](trailmate-agent/src/trailmate_agent/api.py) | 3, 4 | Endpoints, UI, memory, tracing, metadata log |
| [trailmate-agent/.../tracing.py](trailmate-agent/src/trailmate_agent/tracing.py) | 4 | `decision_record` for the trace's root output |
| [trailmate-agent/.../static/index.html](trailmate-agent/src/trailmate_agent/static/index.html) | 3 | Chat UI |
| [trailmate-agent/scripts/decision_check.py](trailmate-agent/scripts/decision_check.py) | 3 | Live decision-quality table |
| [trailmate-observability/.../logs.py](trailmate-observability/src/trailmate_observability/logs.py) | 4 | `configure_logging`, `get_logger` |
| [trailmate-observability/.../request_id.py](trailmate-observability/src/trailmate_observability/request_id.py) | 4 | Middleware, `current_request_id`, `outgoing_headers` |
| [trailmate-observability/.../tracing.py](trailmate-observability/src/trailmate_observability/tracing.py) | 4 | `Tracing`, `RequestTrace`, the Langfuse wiring |
| [infra/langfuse/](infra/langfuse/) | 4 | Langfuse compose + secret generator |

---

## Self-check questions

Answer without notes. If you can't, the linked section above has the answer.

### Phase 0

1. What's the difference between `__str__` and `__repr__`, and which one does a debugger show?
2. Why is `def add(item, items=[])` a bug? Write the fix.
3. When does the `else` of a `try` block run? When does `finally`?
4. Why use `logging` instead of `print` for validation errors?
5. What does `uv run` do that plain `python` doesn't? What is `uv.lock` for?
6. Why does a src layout make tests more honest?
7. Write a Pydantic model where `price` must be positive and `author` is a nested model.
8. When does async beat sync for HTTP calls, and when is it just more ceremony?
9. What does `@pytest.mark.parametrize` give you over a loop inside one test?
10. What does `Depends()` do, and how do tests replace a dependency?
11. Write a query for "books per author", including authors with zero books.
12. Why must `alembic revision --autogenerate` output be reviewed before `upgrade head`?
13. What belongs inside a JWT, and why isn't it encrypted?
14. How do you stop two concurrent orders from both taking the last copy of a book?
15. Why should tests use a separate database?

### Phase 1

1. What does a node return, and how does a reducer change what happens to it?
2. Where exactly is the routing decision made, and why is it deterministic?
3. Why does reject run before trail in the classifier?
4. Why is `classify` (a node) separate from `route_by_category` (an edge)?
5. What's the difference between `tier` and `model`?
6. What does a templated path send on `/chat/stream`, and which event is authoritative?
7. Why do nodes push tokens through the custom stream instead of using `messages` mode?
8. How can streamed text be checked when the output guardrail is the last node?
9. Why block injection but redact personal data?
10. What does a canary catch and miss?
11. Why `except Exception` and not `BaseException` in a model node?

### Phase 2

1. Why normalize embeddings, and what does that make cosine similarity equal to?
2. Why one chunk per section with a "Trail — Section:" label? What breaks without the label?
3. Why rewrite "Elevation Gain: 10 m" as "flat" before embedding?
4. Bi-encoder vs cross-encoder: which is fast, which is accurate, and how does the pipeline use each?
5. Why fetch 15 candidates when the user wants 3 trails?
6. What does `<=>` return, and how do you turn it into a similarity?
7. What did reranking change in hit@1 and in the pair checks, and which query still fails?
8. Why does the embedder's `/embed` route use `def` and not `async def`?
9. Name three genuine Python vs Java differences, and two that were only syntax.
10. Why a native query in JPA, and why are the column aliases double-quoted?
11. What has to change if you switch to an embedding model with 768 dimensions?

### Phase 3

1. In one sentence: what makes this an agent and not a workflow?
2. How does the graph know which tool the model chose, without a second model call?
3. How is the two-search cap enforced, and why not rely on the prompt?
4. What is `close_call`, how is it computed, and what should the agent do with it?
5. Why do both tools take a `reason` argument?
6. What went wrong with "a short flat walk for a toddler", and how was the fix measured?
7. What does `ConversationStore` keep, what does it leave out, and why?
8. What happens when the search service is down? When the model is down?
9. Which Phase 1 nodes were reused, and what made reuse possible?

### Phase 4

1. Where is the request ID created, and how does it reach the embedder?
2. Why is the Langfuse trace id the same as the request id?
3. What goes into a log line, and what never does?
4. Why is the request-ID middleware pure ASGI?
5. What does `decision_record` add that node spans alone don't show?
6. What does the trace mask remove, and why is it needed even though the input guardrail redacts?
7. Span vs generation: what's the difference?
8. Which parts of Phase 4 were verified live, and which only with an in-memory exporter?
9. Pick one past bug in this repo. How would the trace and logs have helped you find it?

---

## What the PDFs ask for that this repo doesn't build

| PDF item | Status in this repo |
|---|---|
| **Phase 0, all of BookVerse** | Not built (you skipped it). Concepts are covered above with snippets. |
| Phase 0: `requests` library | Not used; TrailMate uses `httpx` (sync and async) throughout |
| Phase 0: inheritance, `super()`, `__str__`/`__repr__`, custom exception classes | Not used in TrailMate's code (dataclasses and Protocols instead); see the snippets above |
| Phase 0: typer | Not used; argparse only |
| Phase 0: `APIRouter`, a Python global exception handler | Not used (each service is one `api.py`); the Java service has `@RestControllerAdvice` |
| Phase 0: SQLAlchemy ORM, Alembic, asyncpg | Not used; psycopg 3 with raw SQL, and a hand-written schema file |
| Phase 0: passlib, JWT, OAuth2PasswordBearer, `/register`, `/login`, `/orders` | No authentication anywhere; services bind to 127.0.0.1 |
| Phase 0: app `Dockerfile`, test database | No Dockerfile; compose runs only infrastructure (Postgres, Langfuse); tests use fakes, not a test DB |
| Phase 0: git branching / PR / `v1.0` tag | Process only. Phases 2–4 are still uncommitted on `master`: create a branch and open a PR for them |
| Phase 1: the live LiteLLM proxy check | Open: verify what LiteLLM reports as `model` ([Closing the live proxy check](docs/phase-1/BUILD-GUIDE.md#closing-the-live-proxy-check)) |
| Phase 3: LangGraph checkpointer | Memory is a custom `ConversationStore` in SQLite: it survives restarts, but keeps only final turns (not every intermediate state) and one process's file |
| Phase 4: a real trace in the Langfuse UI | **Never run** (no Docker); spans verified only with an in-memory OpenTelemetry exporter |
| Phase 4: tracing in search and embedder | They log with the request id but send no Langfuse spans; only the workflow and agent trace |
| Phase 4: Java service in Langfuse | Log correlation only (MDC + Feign forwarder), no tracing |

Written docs for the phases you built: [RETRIEVAL_NOTES.md](docs/phase-2/RETRIEVAL_NOTES.md) · [PYTHON_VS_JAVA.md](docs/phase-2/PYTHON_VS_JAVA.md) · Phase 3 [walkthrough](docs/phase-3/WALKTHROUGH.md) and [retro](docs/phase-3/RETRO.md) · Phase 4 [walkthrough](docs/phase-4/WALKTHROUGH.md) and [retro](docs/phase-4/RETRO.md) · [running Phases 2–4](docs/RUN-PHASES-2-4.md).
