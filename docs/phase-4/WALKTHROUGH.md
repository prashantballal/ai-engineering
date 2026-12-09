# Phase 4 live walkthrough: one request, fully visible (5–7 minutes)

**What the PDF asks you to show:** pick a genuinely interesting request (a tool call, an ambiguous message, or both) and follow its full trace and its log trail live.

## One-time setup: local Langfuse (needs Docker)

```bash
uv run --no-project python infra/langfuse/make_env.py          # writes infra/langfuse/.env + app.env; prints no secrets
docker compose -f infra/langfuse/docker-compose.yml --env-file infra/langfuse/.env up -d
docker compose -f infra/langfuse/docker-compose.yml ps         # wait until langfuse-web is "running"/healthy
```

Open http://localhost:3000 and log in as `trailmate@example.com`. The password is `LANGFUSE_INIT_USER_PASSWORD` in `infra/langfuse/.env`; open the file to read it. The `trailmate` project and its API keys already exist.

## Before you present

Start every service with Langfuse's variables loaded and the logs saved to files. The full Mac and Windows commands are in [RUN-PHASES-2-4.md](../RUN-PHASES-2-4.md#phase-4-observability). The short version for macOS:

```bash
mkdir -p logs
set -a; source infra/langfuse/app.env; set +a          # LANGFUSE_PUBLIC_KEY / SECRET_KEY / BASE_URL
(cd trailmate-embedder && uv run trailmate-embedder) > logs/embedder.log 2>&1 &
(cd trailmate-search && SEARCH_BACKEND=memory uv run trailmate-search) > logs/search.log 2>&1 &
(cd trailmate-agent && LITELLM_BASE_URL=http://127.0.0.1:11434/v1 LITELLM_API_KEY=ollama \
   AGENT_TIER=qwen3:4b-instruct uv run trailmate-agent) > logs/agent.log 2>&1 &
grep -m1 '"startup"' logs/agent.log        # must show "tracing": true
```

## The script

### 1. Send one interesting request with a known id (≈30 s)

```bash
curl -s localhost:8010/chat -H 'content-type: application/json' -H 'X-Request-ID: feedface000000000000000000000001' \
     -d '{"message":"an easy waterfall walk where my dog is welcome"}'
```

(Or use the chat page at http://127.0.0.1:8010. Open an answer's trace panel: it shows the **Request ID** and a **View in Langfuse ↗** link straight to that trace. The id is also in the `done` event and the `X-Request-ID` response header.)

**Say:** "Every TrailMate service accepts a caller's `X-Request-ID` or makes one, and forwards it on every call it makes. Langfuse's trace id *is* that id."

> Use a **32-character hex** id like this one, as the services generate themselves. Any other safe id still works for the logs, but Langfuse needs a 32-hex trace id, so it is hashed into a different one, and searching Langfuse for your text then finds nothing.

### 2. The log trail: one id, three services (≈90 s)

```bash
cd trailmate-observability && uv run python scripts/log_trail.py feedface000000000000000000000001 ../logs/*.log
```

**Point at, in order:**
1. `agent_step decision=search tool=search_trails`
2. the embedder's `embed` and `rerank`
3. `search results=[…] took_ms=…`
4. `tool_call outcome=searched results=3 close_call=…`
5. `agent_step decision=answer`
6. `chat decisions=['search','answer'] nodes=[…] total_ms=…`

**Say:** "Every line is JSON with `service`, `event` and `request_id`. One filter gives the whole story, across three processes. There is no user text anywhere: lengths, ids, counts and timings only. That's the rule since Phase 1."

### 3. The trace: what ran (≈60 s)

In Langfuse go to **Tracing**, then search for `feedface000000000000000000000001` (it's the trace id).

**Point at the tree:**
- the root `chat`
- `graph` under it
- the nodes `receive`, `input_guardrail`, `agent`, `tools`, `agent`, `output_guardrail` and `respond`
- the two LLM generations, with model, latency and tokens

**Say:** "Every node is a span. The model calls are *generations*, which hold prompt, completion, model and token usage. The difference matters: spans show where time went, generations show what the model was given and what it said."

### 4. The trace: what was decided, and why (≈90 s)

Click the root `chat` span and look at its **Output**:

```json
{ "decisions": ["search", "answer"],
  "tool_calls": [{"tool": "search_trails", "query": "easy waterfall walk dog-friendly",
                  "reason": "The user wants a trail recommendation…"}],
  "searches": 1, "route": "agent", ... }
```

Then open the first `agent` generation and find the same tool call with its `reason` in the model's raw output. Open `tools` to see the three results and `close_call`.

**Say:** "You can tell what the agent decided and why without reading any code. The tool schema *requires* a `reason`, so the model has to justify each call, and that justification lands in the trace."

### 5. What's *not* in the trace (≈30 s)

Send a message containing a made-up `@example.com` address, then open its trace.

**Point at:** `[EMAIL]` in every span, including the `receive` node's input, *before* the input guardrail ran. The system prompt shows `[CANARY]`.

**Say:** "Langfuse records prompts, so without a mask the trace store would hold the personal data the guardrail removes from the model's input. The client masks every value before export, using Phase 1's own redaction rules."

### Optional: Phase 1 is traced too

Run the Phase 1 workflow (`trailmate-workflow`) with the same `app.env` loaded. Its traces show `classify` with the matched rule ids, the deterministic counterpart to the agent's `reason`.

## Likely questions

| Question | Answer |
|---|---|
| *Why is the trace id the request id?* | One id to paste into both tools: Langfuse and the logs. A 32-hex request id is already a valid W3C trace id. A custom caller id is hashed into one (`create_trace_id(seed=…)`). |
| *Why not log the user's message? It would help debugging.* | The trace has it (masked), behind Langfuse's login. Logs get shipped, retained and grepped by many people. Keep text out of them. |
| *What does tracing cost when it's off?* | Nothing. Without `LANGFUSE_*` keys, `Tracing` yields an empty config and no SDK is even imported. |
| *How was it tested without a server?* | The Langfuse client accepts an OpenTelemetry exporter. Tests use an in-memory one and assert span names, trace id = request id, decisions with reasons on the root, and that no PII or canary survives. |
| *Why a pure-ASGI middleware?* | `BaseHTTPMiddleware` can buffer streaming responses and run the endpoint in a different context. A pure ASGI wrapper keeps SSE streaming and keeps the request id visible inside the endpoint and the graph. |
