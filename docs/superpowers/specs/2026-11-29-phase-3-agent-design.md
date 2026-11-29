# Phase 3 design: trailmate-agent (a tool-using agent inside Phase 1's graph)

- **Date:** 2026-11-29
- **Source brief:** `Phase 3 - Agentic Systems Design.pdf` (IterForge training program, Phase 3 of 4)
- **Status:** as built. This document describes the code in `trailmate-agent/` as it stands, written after the build, in the style of the [Phase 1 design](2026-11-18-phase-1-trailmate-workflow-design.md). Every number in it was measured on the Mac on 2026-11-29.
- **Companion docs:** [build guide](../../phase-3/BUILD-GUIDE.md) · [run on Mac](../../phase-3/RUN-ON-MAC.md) · [run on Windows](../../phase-3/RUN-ON-WINDOWS.md) · [walkthrough](../../phase-3/WALKTHROUGH.md) · [retro](../../phase-3/RETRO.md)

## 1. Intent and why

Phase 1 built a deterministic workflow: regex rules chose one of three fixed paths, and a model only wrote text. Phase 2 built a trail search service (embed → 15 vector candidates → cross-encoder rerank). Phase 3 joins them and hands the model **one real decision**: for each message, answer directly, search for trails, or ask a clarifying question.

The PDF's framing is the design's framing: *a workflow follows a path the code decided in advance; an agent decides its own path.* The goal isn't to throw away determinism. Guardrails, limits, fallbacks and stream checks stay in code. Only the genuinely ambiguous decision (what does this message need?) moves to the model.

The trainee's learning goals carry over from Phase 1: build what the Definition of Done asks for, understand every line well enough to explain it, and present a live demo.

## 2. Goals

From the PDF's Definition of Done:

1. The agent node makes real decisions using the model, not fixed rules.
2. Phase 2's search service is wired in as a genuine tool, called only when needed.
3. At least one ambiguity strategy is implemented and demonstrated. Built: all three (clarify, disambiguate, state an assumption).
4. A working chat UI sends messages and renders streamed responses.
5. A live demo covers a direct question, an ambiguous one, and one requiring a tool call.
6. A short written retro on the agent's decision quality.

Added by this design:

7. Phase 1's guardrail nodes and StreamGuard are **reused unchanged**, not copied.
8. The agent's decisions are **measurable** on the live model, not just tested with fakes.
9. Multi-turn conversations, so a clarifying question can get its answer in the next message.

## 3. Non-goals

- Persistent memory. Conversations live in the process and are lost on restart.
- More than one model-facing tool beyond search and clarify (no booking, maps, weather).
- Model-based guardrails or an LLM judge.
- Authentication, rate limiting, deployment. Everything binds to `127.0.0.1`.
- A polished front end: no framework, no Markdown rendering.
- Grading answer text. Phase 3 measures *decisions*; checking that every trail named came from the results is listed as next work in the retro.

## 4. Anti-goals (failures even if everything "works")

- A limit that lives only in the prompt (for example "search at most twice").
- The model choosing a graph node by writing its name as text.
- Model text reaching the screen without passing a StreamGuard, or being rendered as HTML.
- A tool failure crashing the request.
- Raw user text (`message`) reaching the model, the logs, or long-term memory.
- A wrong guess presented as certain when the results are a close call.

## 5. Constraints

- Same machine and models as Phase 1: a 16 GB Mac, Ollama, `qwen3:4b-instruct` (non-thinking, supports tool calling). `llama3.2:1b` is too small to choose tools reliably.
- The model is reached over the OpenAI protocol, either through Phase 1's LiteLLM proxy (tier `smart`) or Ollama's `/v1` directly.
- Phase 2's search contract: `POST /search {query, k}` → results with `score` (rerank logit), facts (difficulty, distance, elevation, dogs, best_for), and a matched snippet. The Python and Java services share it.
- Python 3.14, uv, LangGraph 1.2, langchain-core 1.x, FastAPI, sse-starlette (as in Phase 1).

## 6. Approaches considered

The real fork is **how the model's decision becomes a path through the graph, and where the limits live.**

| # | Approach | Trade-offs | Verdict |
|---|---|---|---|
| 1 | **Agent node + tools node + a routing function, inside Phase 1's graph.** The model gets tools via `bind_tools`; a plain function reads `AIMessage.tool_calls` and picks `tools`, `clarify` or `output_guardrail`; `tools → agent` loops back. | **Pro:** guardrails stay as graph nodes around the agent; every step is traced and streamed; limits are code (unbind tools). **Con:** more code than a prebuilt agent. | **Picked** |
| 2 | **LangGraph's prebuilt ReAct agent** (`create_react_agent`) as one subgraph node. | **Pro:** little code. **Con:** its loop and tool execution are inside the prebuilt; per-step StreamGuard, `tool` events, the search cap and close-call summaries would need hooks; harder to explain line by line. | Rejected |
| 3 | **Model-based classifier feeding Phase 1's router.** The model outputs a category; the old routing function picks a node. | **Pro:** minimal change. **Con:** still a workflow with a fuzzier rule; no tool use, no loop; fails the PDF's "real tool" day. | Rejected |
| 4 | **Clarify as plain text only** (no clarify tool). | **Pro:** simpler. **Con:** "ask" becomes invisible to metrics and traces. | Rejected, but the live model often does it anyway (see 10) |

## 7. Design

### 7.1 Repo layout

```text
trailmate-agent/
  pyproject.toml          # trailmate-workflow and trailmate-observability as editable path deps
  scripts/decision_check.py
  src/trailmate_agent/
    __init__.py           # `trailmate-agent` command: uvicorn on 127.0.0.1:8010
    api.py  builder.py  config.py  llm.py  memory.py  nodes.py
    prompts.py  schemas.py  state.py  streaming.py  tools.py  tracing.py (Phase 4)
    static/index.html     # the chat UI
  tests/  fakes.py  test_agent.py  test_observability.py (Phase 4)  fake_pii_bridge.py
```

### 7.2 Graph

```mermaid
graph TD;
    __start__([__start__]) --> receive;
    receive --> input_guardrail;
    input_guardrail -.-> blocked_reply;
    input_guardrail -.-> agent;
    agent -.-> tools;
    agent -.-> clarify;
    agent -.-> output_guardrail;
    tools --> agent;
    clarify --> output_guardrail;
    blocked_reply --> output_guardrail;
    output_guardrail --> respond;
    respond --> __end__([__end__]);
```

| Node | Source | Job |
|---|---|---|
| `receive`, `input_guardrail`, `blocked_reply`, `output_guardrail`, `respond` | Phase 1, unchanged | Normalize; block/redact input; fixed blocked replies; check every final reply and retract if needed; set `response` |
| `agent` | Phase 3 | Calls the model (tools bound while searches remain), streams text through a per-step StreamGuard, records the decision |
| `tools` | Phase 3 | Runs `search_trails` calls within the cap, summarizes results, flags `close_call`, emits `tool` events |
| `clarify` | Phase 3 | Sends the clarifying question (from the tool's arguments) as one checked token |

Routing functions, both plain code:
- `route_after_input`: `blocked` → `blocked_reply`, else `agent`.
- `route_after_agent`: fallback or no tool call → `output_guardrail`; first tool call is `ask_clarifying_question` → `clarify`; otherwise → `tools`.

### 7.3 State

`AgentState` keeps every Phase 1 key with its Phase 1 meaning (that's what makes reuse work) and adds:

| Key | Reducer | Meaning |
|---|---|---|
| `thread_id` | replace | The conversation |
| `history` | replace | Earlier turns, loaded by the API; oldest first |
| `messages` | `add_messages` | This turn only: question, tool calls, tool results, answer |
| `decisions` | `operator.add` | One word per agent step: `answer`, `search`, `clarify`, `fallback` |
| `searches` | replace | Searches run this message |

`reply` and `streamed_text` accumulate across agent steps (joined with `"\n\n"`), so the output guardrail compares one complete reply with everything shown.

### 7.4 Tools

Defined as Pydantic models, converted with `convert_to_openai_tool`, renamed to snake_case:

| Tool | Arguments (all required) | Runs |
|---|---|---|
| `search_trails` | `query` (the model's own short description), `reason` (why a search is needed) | `POST {SEARCH_URL}/search {query, k: SEARCH_K}` |
| `ask_clarifying_question` | `question` (one question), `reason` (what is missing) | Nothing: the question becomes the reply |

- **`reason` is required** so every decision is explained in the model's words. It's recorded in the Phase 4 trace (`decision_record`) and never logged (it's model text).
- **What the model gets back** (`summarize_results`): `close_call`, and per result `name`, `difficulty`, `distance_km`, `elevation_gain_m`, `dogs_allowed`, `best_for`, `summary` (tagline), and `matched` (section + snippet, cut to 280 characters). No ids or scores.
- **Every tool call is answered** with a `ToolMessage` carrying its `tool_call_id`. Refused calls (not `search_trails`, or over the cap) get `{"error": "not run: …"}`; a search failure gets `{"error": "trail search is unavailable right now"}`.

### 7.5 Limits and defaults

| Setting | Default | Enforced by |
|---|---|---|
| `MAX_SEARCHES` | 2 per message | The agent node calls the **unbound** model once the cap is reached, so it can't request a tool; the tools node also refuses over-cap calls |
| `SEARCH_K` | 3 | Tools node |
| `CLOSE_CALL_MARGIN` | 1.0 (rerank score gap) | `summarize_results` |
| `HISTORY_MESSAGES` | 12 | `ConversationStore` |
| `STREAM_HOLDBACK_CHARS` | 48 | Phase 1 StreamGuard, one per agent step |
| `MAX_INPUT_CHARS` | 1000 | Phase 1 input guardrail |
| `MODEL_TEMPERATURE` / `MODEL_MAX_TOKENS` | 0.2 / 400 | `ChatOpenAI` |
| Search client timeout | 30 s | `SearchClient` |
| Memory size | 1,000 threads, least recently used dropped | `ConversationStore` |

The graph has exactly one back-edge (`tools → agent`), and the cap bounds it: at most 3 agent steps per message.

### 7.6 Prompt

[prompts.py](../../../trailmate-agent/src/trailmate_agent/prompts.py): who TrailMate is; **"You know NO trails yourself: every trail name and fact must come from search_trails results"**; when to use each tool (search for any recommendation, "even a vague-sounding one like 'a short flat walk for a toddler'"; clarify only when too vague to search, ONE question); answer directly for greetings, thanks and general advice; after a search, quote only result facts, and on `close_call` describe the options and ask, or state the assumption; under 120 words; Phase 1's canary line at the end.

The prompt shapes decisions. It enforces nothing: limits are in 7.5.

### 7.7 Ambiguity strategies

| Situation | Strategy | Mechanism |
|---|---|---|
| Nothing to search on ("recommend a trail") | Ask one clarifying question | Prompt + `ask_clarifying_question` (or plain text) |
| Top two results within 1.0 | Disambiguate: one line each, how they differ, ask | `close_call` from code; prompt tells the model what to do |
| The model picks one of near-equal options | State the assumption | Prompt |

The split follows Phase 2's retrieval notes: retrieval ranks; the agent resolves ambiguity.

### 7.8 Memory

`ConversationStore`, in-process: per `thread_id`, the last 12 messages, made of the user's normalized and redacted `text` and TrailMate's final `response`. Tool calls and results are not stored (context size; the agent re-searches when needed). Blocked turns are not stored. A LangGraph checkpointer was considered and deferred: it stores the full state, including tool messages, and isn't needed for one process.

### 7.9 Model client

`ChatOpenAI(model=AGENT_TIER, base_url=LITELLM_BASE_URL, api_key=${LITELLM_API_KEY})`, one tier. Two supported routes:

| Route | `LITELLM_BASE_URL` | `AGENT_TIER` | Key |
|---|---|---|---|
| Phase 1 proxy (default) | `http://127.0.0.1:4000/v1` | `smart` | `${LITELLM_API_KEY}` (falls back to `${LITELLM_MASTER_KEY}`) |
| Ollama directly | `http://127.0.0.1:11434/v1` | `qwen3:4b-instruct` | any placeholder (ignored) |

## 8. API

| Method and path | Body / response |
|---|---|
| `GET /` | The chat page |
| `GET /health` | `{status, tier, search_url}` |
| `POST /chat` | `ChatRequest` → `ChatResponse` (JSON) |
| `POST /chat/stream` | `ChatRequest` → SSE (below), `ping=15` |

**`ChatRequest`:** `message` (1–10,000 chars), `thread_id` (optional, ≤ 64 chars, `^[A-Za-z0-9_-]+$`; omitted → a new 32-hex id is created and returned). Invalid → 422.

**`ChatResponse`:** `request_id`, `thread_id`, `response`, `route` (`agent` or `blocked`), `decisions`, `searches`, `tier`, `model`, `fallback_used`, `blocked`, `trace` (metadata-only steps).

**SSE events on `/chat/stream`:**

| Event | Data |
|---|---|
| `start` | `request_id`, `thread_id` |
| `step` | one trace step (`node`, `outcome`, `details`, `duration_ms`); never the raw node update |
| `token` | `text` (checked by a StreamGuard, or a fixed/one-shot text) |
| `tool` | `name`, `status` (`start` / `done` / `error`); on `done` also `results` (names) and `close_call` |
| `retract` | `reason`, `replacement` |
| `done` | the same body as `/chat`; `response` is authoritative |
| `error` | generic `message` |

The `tool` event is the only addition to Phase 1's protocol. It passes through `chat_events` unchanged, because the custom stream forwards any payload a node pushes.

## 9. Chat UI

One static file, [static/index.html](../../../trailmate-agent/src/trailmate_agent/static/index.html), served at `/` (same origin: no CORS):
- `fetch` POST to `/chat/stream`, read with `response.body.getReader()` + `TextDecoder({stream: true})`, split on blank lines, `\r\n` normalized, `:` pings skipped, `data:` lines joined.
- Every piece of text is set with `textContent`, never `innerHTML`.
- `token` appends, `retract` replaces, `done` sets the final text, `tool` shows "Searching trails…" / "Searched trails: … (close call)" / "Trail search is unavailable", `error` shows the generic message.
- A meta line shows the decisions and elapsed seconds.
- One `thread_id` per tab (`crypto.randomUUID`, kept in `sessionStorage`); **New conversation** starts another. Send is disabled while a reply streams. Light and dark themes.

## 10. Testing and measurement

**Hermetic tests** (no model, no search, no network): `ScriptedToolModel` (a real `BaseChatModel` that streams scripted text and `tool_call_chunks`, records every prompt in `seen` and whether tools were bound in `offered`) and `FakeSearch`. 15 agent tests cover: direct answer with tools offered; search then answer; clarify; history in the prompt; the cap (`offered == [True, True, False]`); close-call arithmetic; search down; model down; injection blocked before the model; PII redacted before the model; streamed `tool` events; a two-message conversation; canary retract; `/chat` and the UI page; bad `thread_id`. Five more Phase 4 tests cover logs and traces. `uv run pytest -q` → 20 passed.

**Live decision measurement:** `scripts/decision_check.py` sends 8 cases (2 must answer, 5 must search, 1 may clarify or answer), each on a fresh thread, and compares the first decision.

| When | Result |
|---|---|
| Before the "You know NO trails yourself" prompt line | The toddler case answered without searching, with an invented distance |
| After it (8 cases × 2 runs) | 16/16 |
| Re-run 2026-11-29 (1 run) | 8/8, 27 s |

## 11. Open items

1. **The proxy route is unmeasured for the agent.** All live numbers used Ollama's `/v1`. Run `decision_check.py` through LiteLLM (`ollama_chat/` provider, tier `smart`) once to confirm tool calling works there.
2. **Clarifying in plain text is labelled `answer`.** The live model often writes its question as text instead of calling `ask_clarifying_question`. Users see the right thing; metrics undercount clarifications. Possible fix: label question-only replies `clarify`.
3. **The verbatim "quiet version of the popular waterfall hike" is not a close call.** Sent as-is to search, the gap is about 4 (Loop 2.51, Extension −1.77), so `close_call` is false and the reranker is confidently wrong. Close calls do occur for the model's rewritten queries (for example "quiet waterfall hike", gap 0.28). Live, the model usually clarified this sentence before searching, which avoids the problem. The agent README, the Phase 3 walkthrough and RETRIEVAL_NOTES.md were corrected on 2026-11-29 to say this. The gap varies a little between runs (about 3.7 to 4.3), always far above the 1.0 margin.
4. **No answer grading.** Nothing checks that every trail named in a reply appears in that turn's results. It's deterministic and could become an output-guardrail rule.
5. **Memory is in-process and single-node.** Lost on restart; two concurrent requests on one thread can overwrite each other's turn. A LangGraph checkpointer is the next step.
6. **The proxy route has no `.env` in `trailmate-agent/`.** The key must be put into the agent's environment from `trailmate-workflow/.env` (the run guides show how, without printing it).
7. **Windows is untested** for Phases 2–3.
8. **Minor code notes:** the tools node's error text for an over-cap or non-search call says "only one search at a time is allowed", which doesn't describe the cap; and when one message carries several tool calls, the trace keeps only the last call's details.
