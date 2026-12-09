# trailmate-agent (Phase 3)

Phase 1's graph, with its fixed router replaced by a **tool-using agent**. The model decides one of three things: answer directly, search trails (the Phase 2 service, as a tool), or ask a clarifying question. Guardrails, streaming and the SSE protocol are Phase 1's, reused unchanged.

```mermaid
flowchart LR
  START --> receive --> input_guardrail
  input_guardrail -->|blocked| blocked_reply --> output_guardrail
  input_guardrail -->|ok| agent
  agent -->|search_trails| tools --> agent
  agent -->|ask_clarifying_question| clarify --> output_guardrail
  agent -->|plain answer| output_guardrail
  output_guardrail --> respond --> END
```

| Piece | File | Decision it makes |
|---|---|---|
| Tools | [tools.py](src/trailmate_agent/tools.py) | `search_trails(query, reason)`, `ask_clarifying_question(question, reason)`. Every call says *why*. |
| Agent node | [nodes.py](src/trailmate_agent/nodes.py) | Streams the model's answer through a `StreamGuard`. Tools are bound only while searches remain (`MAX_SEARCHES=2`), so a loop is impossible in code, not just discouraged in the prompt. |
| Tools node | [nodes.py](src/trailmate_agent/nodes.py) | Calls `POST /search`, summarizes results, flags `close_call` when the top two rerank scores are within `CLOSE_CALL_MARGIN` (1.0). If search is down, it tells the model instead of crashing. |
| Prompt | [prompts.py](src/trailmate_agent/prompts.py) | When to use each tool. "You know NO trails yourself." On a close call: describe both options and ask, or state the assumption. |
| Memory | [memory.py](src/trailmate_agent/memory.py) | Conversations per `thread_id`, saved in SQLite (`data/agent/conversations.sqlite3`, git-ignored; `CONVERSATIONS_DB` moves it, `:memory:` keeps it in-process). The model gets the last 12 messages, so "something with a waterfall" can answer an earlier clarifying question; the page gets every turn with its trace. Text is stored as the model saw it: normalized and redacted. Blocked messages are never saved. |
| UI | [static/index.html](src/trailmate_agent/static/index.html) | Chat page at `/`, one HTML file, no build step. A history sidebar (search, grouped by date, delete), streamed replies with a stop button, and a **trace panel** on every answer: decisions, model, each graph step with its share of the time, the search query and why, the trails found, and the request id with a "View in Langfuse" link while tracing is on. "Show traces" expands them all. |
| History API | [api.py](src/trailmate_agent/api.py) | `GET /conversations` (newest first), `GET /conversations/{thread_id}` (every turn with its trace), `DELETE /conversations/{thread_id}`. `/health` adds `langfuse_url` (set only while tracing is on), `langfuse_trace_url` (the SDK's project-scoped link, `…/project/<id>/traces/{trace_id}`; Langfuse v4 doesn't resolve the short `/trace/<id>`) and `langfuse_status` (`ok`, `off`, or `error: …` when Langfuse rejects the agent's keys). |

## Ambiguity: three strategies, all used

1. **Clarifying question.** "Recommend a trail" has nothing to search on, so the agent asks one short question.
2. **Stated assumption.** If the agent picks one of several near-equal options, it says what it assumed.
3. **Disambiguation.** When a search returns a `close_call`, the agent describes the top options in one line each and asks which. Whether a message triggers it depends on the query the model writes. "The quiet version of the popular waterfall hike" sent word for word is *not* a close call (gap 3.7: the reranker confidently picks the Loop). The model's usual rewrite, "quiet waterfall hike", is (gap 0.28). A scripted test checks that the flag reaches the model. In live runs, `qwen3:4b-instruct` usually asked a clarifying question about that message before searching, which is also acceptable.

## Run

Needs the embedder (:8001) and search (:8002) running, plus a model. Either go through Phase 1's LiteLLM proxy (default, `LITELLM_BASE_URL=http://127.0.0.1:4000/v1`, tier `smart`, your `LITELLM_API_KEY`) or point it straight at Ollama:

```bash
cd trailmate-agent
LITELLM_BASE_URL=http://127.0.0.1:11434/v1 LITELLM_API_KEY=ollama AGENT_TIER=qwen3:4b-instruct \
  uv run trailmate-agent                                  # http://127.0.0.1:8010 → open it in a browser
uv run python scripts/decision_check.py --runs 2          # did it decide as expected?
```

(Ollama ignores the key; any non-empty placeholder works.)

## Measured

`scripts/decision_check.py` checks 8 cases (thanks, packing advice, 5 trail requests, 1 vague request). With `qwen3:4b-instruct`, before the prompt said "You know NO trails yourself", the toddler request was answered **without searching**, with invented facts. After the fix it scored 16/16 (2 runs each). See the [Phase 3 retro](../docs/phase-3/RETRO.md).

## Phase 4

Each chat is one Langfuse trace, and its id is the request id. The root span's output lists `decisions` and every tool call with its `query` and `reason`. Values are masked (PII and the canary) before export. Tracing is on only when `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` are set. Logs are JSON, one `chat` line per request (decisions, searches, nodes, timing; no text). See [docs/phase-4](../docs/phase-4/WALKTHROUGH.md).

## Test

```bash
uv run pytest -q && uv run ruff check . && uv run mypy src      # 20 tests, scripted model, no network
```
