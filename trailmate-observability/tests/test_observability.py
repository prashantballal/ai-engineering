"""Phase 4 plumbing: JSON logs carry the request id, the id crosses service hops, traces use it."""

import io
import json
import logging
import uuid
from collections.abc import Iterator

import httpx
import pytest
import structlog
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from trailmate_observability import (
    REQUEST_ID_HEADER,
    RequestIdMiddleware,
    Tracing,
    configure_logging,
    current_request_id,
    outgoing_headers,
)

HEX_ID = "0123456789abcdef0123456789abcdef"


@pytest.fixture
def log_lines() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    configure_logging("test-service", "INFO", stream=stream)
    yield stream
    logging.getLogger().handlers.clear()


def lines(stream: io.StringIO) -> list[dict[str, object]]:
    return [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]


def app() -> Starlette:
    async def echo(request: Request) -> JSONResponse:
        structlog.get_logger("test").info("inside_endpoint", answer=42)
        logging.getLogger("plain.stdlib").info("stdlib line %s", "works")
        return JSONResponse({"seen": current_request_id(), "outgoing": outgoing_headers()})

    return Starlette(routes=[Route("/echo", echo)])


def client() -> httpx.AsyncClient:
    wrapped = RequestIdMiddleware(app())
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=wrapped), base_url="http://t")


async def test_a_valid_incoming_request_id_is_reused_and_echoed(log_lines: io.StringIO) -> None:
    async with client() as c:
        r = await c.get("/echo", headers={REQUEST_ID_HEADER: HEX_ID})
    assert r.headers[REQUEST_ID_HEADER] == HEX_ID
    assert r.json() == {"seen": HEX_ID, "outgoing": {REQUEST_ID_HEADER: HEX_ID}}


async def test_a_missing_or_unsafe_request_id_is_replaced(log_lines: io.StringIO) -> None:
    async with client() as c:
        missing = await c.get("/echo")
        unsafe = await c.get("/echo", headers={REQUEST_ID_HEADER: "bad id\nwith newline"})
    for r in (missing, unsafe):
        rid = r.headers[REQUEST_ID_HEADER]
        assert len(rid) == 32 and all(ch in "0123456789abcdef" for ch in rid)
    assert missing.headers[REQUEST_ID_HEADER] != unsafe.headers[REQUEST_ID_HEADER]


async def test_every_log_line_of_a_request_is_json_with_the_same_id(
    log_lines: io.StringIO,
) -> None:
    async with client() as c:
        await c.get("/echo", headers={REQUEST_ID_HEADER: HEX_ID})
    records = lines(log_lines)
    events = [r["event"] for r in records]
    assert "inside_endpoint" in events and "stdlib line works" in events
    assert "http_request" in events  # one access line per request, from the middleware
    assert {r["request_id"] for r in records} == {HEX_ID}
    assert {r["service"] for r in records} == {"test-service"}
    access = next(r for r in records if r["event"] == "http_request")
    assert access["status"] == 200 and access["path"] == "/echo"
    assert isinstance(access["duration_ms"], float)


async def test_request_ids_never_leak_between_requests(log_lines: io.StringIO) -> None:
    async with client() as c:
        await c.get("/echo", headers={REQUEST_ID_HEADER: HEX_ID})
    assert current_request_id() is None
    assert outgoing_headers() == {}


# ---------- tracing ----------


def test_tracing_is_off_without_langfuse_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)
    tracing = Tracing.from_env()
    assert not tracing.enabled
    with tracing.request(request_id=HEX_ID, session_id="s1", name="chat") as trace:
        assert trace.config == {}
        trace.finish(output={"route": "agent"})  # a no-op, never an error


@pytest.fixture
def exporter() -> InMemorySpanExporter:
    return InMemorySpanExporter()


def make_tracing(exporter: InMemorySpanExporter) -> Tracing:
    from langfuse import Langfuse

    key = f"pk-lf-local-test-{uuid.uuid4().hex}"
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    client = Langfuse(
        # Langfuse keeps one client per public key: a fresh key per test isolates exporters.
        public_key=key,
        secret_key="sk-lf-local-test",  # noqa: S106 - a fake key for an in-memory exporter
        base_url="http://127.0.0.1:9",
        tracer_provider=provider,
        span_exporter=exporter,
        mask=lambda data, **_: str(data).replace("secret-word", "[MASKED]"),
    )
    return Tracing(client, key)


def test_a_request_becomes_one_trace_keyed_by_the_request_id(
    exporter: InMemorySpanExporter,
) -> None:
    tracing = make_tracing(exporter)
    with tracing.request(request_id=HEX_ID, session_id="thread-1", name="chat") as trace:
        assert trace.config["callbacks"]  # a LangChain callback handler for the graph
        assert trace.config["metadata"]["request_id"] == HEX_ID
        trace.finish(output={"decisions": ["search", "answer"], "note": "secret-word"})
    tracing.flush()
    spans = exporter.get_finished_spans()
    assert spans, "no spans exported"
    assert {format(s.context.trace_id, "032x") for s in spans} == {HEX_ID}
    root = next(s for s in spans if s.name == "chat")
    attributes = dict(root.attributes or {})
    assert "search" in str(attributes) and "[MASKED]" in str(attributes)
    assert "secret-word" not in str(attributes)
    assert "thread-1" in str(attributes)  # the session groups a conversation's turns
