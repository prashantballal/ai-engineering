"""Phase 4: one request id across logs, the search call, and a Langfuse trace of the decisions."""

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from fakes import FakeSearch, ScriptedToolModel, calls, says
from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from trailmate_observability import REQUEST_ID_HEADER, Tracing
from trailmate_workflow.prompts import CANARY
from trailmate_workflow.sse import parse_sse

from trailmate_agent.api import create_app, get_graph
from trailmate_agent.builder import build_agent_graph
from trailmate_agent.config import Settings
from trailmate_agent.tracing import trace_mask

SETTINGS = Settings(_env_file=None, conversations_db=":memory:")
RID = "0123456789abcdef0123456789abcdef"
FAKE_EMAIL = "hiker@example.com"  # example.com is reserved for documentation


def tracing(exporter: InMemorySpanExporter) -> Tracing:
    key = f"pk-lf-local-test-{uuid.uuid4().hex}"
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    client = Langfuse(
        # Langfuse keeps one client per public key: a fresh key per test isolates exporters.
        public_key=key,
        secret_key="sk-lf-local-test",  # noqa: S106 - fake key, spans go to memory
        base_url="http://127.0.0.1:9",
        tracer_provider=provider,
        span_exporter=exporter,
        mask=trace_mask,
    )
    return Tracing(client, key)


@asynccontextmanager
async def client(
    model: ScriptedToolModel, search: FakeSearch, traced: Tracing | None = None
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(SETTINGS, tracing=traced or Tracing(None))
    compiled = build_agent_graph(model, search, SETTINGS)  # type: ignore[arg-type]
    app.dependency_overrides[get_graph] = lambda: compiled
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def searching_model() -> ScriptedToolModel:
    return ScriptedToolModel(
        turns=[
            calls("search_trails", query="quiet waterfall", reason="needs trail data"),
            says("Cascade Falls Extension is the quieter choice."),
        ]
    )


async def test_the_callers_request_id_is_the_chat_id_and_reaches_search() -> None:
    search = FakeSearch()
    async with client(searching_model(), search) as c:
        r = await c.post(
            "/chat", json={"message": "a quiet waterfall"}, headers={REQUEST_ID_HEADER: RID}
        )
    assert r.json()["request_id"] == RID
    assert r.headers[REQUEST_ID_HEADER] == RID
    assert search.headers == [{REQUEST_ID_HEADER: RID}]


async def test_logs_for_one_chat_share_its_id_and_hold_no_text(
    capsys: pytest.CaptureFixture[str],
) -> None:
    async with client(searching_model(), FakeSearch()) as c:
        await c.post(
            "/chat",
            json={"message": f"a quiet waterfall, mail {FAKE_EMAIL}"},
            headers={REQUEST_ID_HEADER: RID},
        )
    out = capsys.readouterr().out
    records = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
    chat = next(r for r in records if r["event"] == "chat")
    assert chat["decisions"] == ["search", "answer"] and chat["searches"] == 1
    steps = [r for r in records if r["event"] == "agent_step"]
    assert [(r["decision"], r.get("tool")) for r in steps] == [
        ("search", "search_trails"),
        ("answer", None),
    ]
    tool = next(r for r in records if r["event"] == "tool_call")
    assert tool["tool"] == "search_trails" and tool["outcome"] == "searched"
    assert tool["results"] == 2 and "ms" in tool
    assert {r["request_id"] for r in records if "request_id" in r} == {RID}
    assert FAKE_EMAIL not in out and "quiet waterfall" not in out


@pytest.mark.parametrize("endpoint", ["/chat", "/chat/stream"])
async def test_a_trace_shows_what_the_agent_decided_and_why(endpoint: str) -> None:
    exporter = InMemorySpanExporter()
    traced = tracing(exporter)
    async with client(searching_model(), FakeSearch(), traced) as c:
        r = await c.post(
            endpoint,
            json={"message": f"a quiet waterfall, mail {FAKE_EMAIL}", "thread_id": "t1"},
            headers={REQUEST_ID_HEADER: RID},
        )
    if endpoint == "/chat/stream":
        assert [e.event for e in parse_sse(r.text.splitlines())][-1] == "done"
    traced.flush()
    spans = exporter.get_finished_spans()
    assert {format(s.context.trace_id, "032x") for s in spans} == {RID}
    names = {s.name for s in spans}
    assert {"chat", "agent", "tools", "output_guardrail"} <= names  # node by node
    root = next(s for s in spans if s.name == "chat")
    text = json.dumps(dict(root.attributes or {}))
    for fact in ("search_trails", "quiet waterfall", "needs trail data", "Cascade Falls"):
        assert fact in text, fact  # which tool, with what query, and why
    everything = json.dumps([dict(s.attributes or {}) for s in spans])
    assert FAKE_EMAIL not in everything  # personal data is masked before export
    assert CANARY not in everything  # so is the system prompt's canary
    assert "t1" in text  # the session id groups a conversation


def test_the_mask_walks_nested_data() -> None:
    masked: Any = trace_mask(data={"a": [f"mail {FAKE_EMAIL}", {"b": CANARY}], "n": 3})
    assert masked == {"a": ["mail [EMAIL]", {"b": "[CANARY]"}], "n": 3}
