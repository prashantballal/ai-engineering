# trailmate-observability (Phase 4)

A small shared library that every TrailMate service imports, so all of them log and trace the same way.

| Export | What it does |
|---|---|
| `configure_logging(service, level, json=True)` | structlog + stdlib through one renderer. Every line is JSON with `timestamp`, `level`, `service`, `logger`, `event`, and `request_id` during a request. uvicorn's access log is replaced by the middleware's line. |
| `RequestIdMiddleware` | Pure ASGI, so it never buffers a stream. It reuses a safe incoming `X-Request-ID` (8–64 of `[A-Za-z0-9_-]`) or makes a 32-hex one, binds it to the logs, echoes it on the response, and logs `http_request` (method, path, status, duration_ms). |
| `outgoing_headers()` / `current_request_id()` | Forward the id on calls to other services. |
| `Tracing.from_env(mask=...)` / `.request(...)` | One Langfuse trace per request. Trace id = request id (the same 32 hex), session = conversation thread. It yields LangChain callbacks for the graph run, so every node, LLM call and tool is a span, and `finish(output)` records the outcome on the root span. It's a no-op unless `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are set. |

Rules it enforces by design:
- Logs carry metadata only, never user or model text.
- Trace values pass through a mask: Phase 1's PII redaction plus the canary.

## Used by

`trailmate-workflow` (Phase 1), `trailmate-embedder`, `trailmate-search`, `trailmate-agent`. Each depends on it as a uv workspace dependency (`{ workspace = true }`), installed editable.

## Test

```bash
uv run pytest -q && uv run ruff check . && uv run mypy src
```

Tracing tests export spans to an in-memory OpenTelemetry exporter, so no Langfuse server is needed. The local Langfuse stack itself is in [infra/langfuse](../infra/langfuse/docker-compose.yml).
