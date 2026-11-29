# Phase 4 retro: what would have been hard to debug without this

## Three real problems, and what would have found them

1. **The agent that answered without searching** (Phase 3). The reply looked plausible and nothing errored.
   - *Without instrumentation:* you'd need a user to notice that a trail's distance was wrong.
   - *With it:* the `chat` log line reads `decisions=['answer'] searches=0` for a trail request, a pattern you can alert on, and the trace shows the model's raw output with no tool call.
   - The decision log made this a query, not an anecdote.
2. **Stale services after a code change.** During this phase a "restart" silently failed: the old search and embedder processes still held ports 8001 and 8002, so the new code never ran.
   - The symptom was a request whose log trail stopped at the agent: no `search` or `embed` lines carried its id.
   - Without correlated logs, that looks like "the feature doesn't work". With them, it's obviously "those processes aren't the new ones".
3. **Personal data in the trace store.** The input guardrail redacts emails before the model sees them, but the first trace test showed the raw address in the `receive` node's span input. Tracing records state *before* the guardrail node runs.
   - Without a test asserting "no PII in any exported span", this would have shipped.
   - Fix: a mask on the Langfuse client that reuses Phase 1's redaction, plus the canary.

## What went well

- **One id everywhere:** the response, the SSE `start` event, every log line in three services, and the Langfuse trace id.
- **Instrumentation as a shared library.** Four services (Phase 1 workflow, embedder, search, agent) got identical logging and middleware from one small package, so they can't drift apart.
- **Tests without infrastructure.** An in-memory OpenTelemetry exporter let the trace shape be asserted in unit tests: span names, trace id, decisions and masking.

## Gotchas worth remembering

- Langfuse keeps **one client per public key**. A LangChain `CallbackHandler()` without `public_key=` picks a default client, so in tests (or any process with two clients) spans can go to the wrong place or nowhere. Pass the key explicitly.
- A mask must be given **when the client is constructed**. Setting it afterwards doesn't reach the handler's spans.
- Name the graph run differently from the root span (`graph` under `chat`), or the trace has two `chat` spans and readers can't tell which holds the outcome.

## Not verified on this machine

Docker isn't installed here, so the Langfuse UI itself never ran. Everything up to the exporter is tested, and the logs were verified live across three services. The first `docker compose up` on a machine with Docker is the remaining check. Note the version rule found while checking resources: the Python SDK v5 needs a Langfuse **server ≥ 4.59.0**, and v3 servers are unsupported. The compose file first pinned v3 and would have failed. It now uses the `4` tag from Langfuse's registry.
