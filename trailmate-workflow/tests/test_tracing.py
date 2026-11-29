"""Phase 4 on the Phase 1 workflow: the request id is the trace id, and nodes are spans."""

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from fake_pii import FAKE_EMAIL
from helpers import graph_with
from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from trailmate_observability import REQUEST_ID_HEADER, Tracing

from trailmate_workflow.api import create_app, get_graph
from trailmate_workflow.guardrails.trace_mask import trace_mask
from trailmate_workflow.prompts import CANARY

RID = "fedcba9876543210fedcba9876543210"


def tracing(exporter: InMemorySpanExporter) -> Tracing:
    key = f"pk-lf-local-test-{uuid.uuid4().hex}"  # one Langfuse client per key: isolate tests
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    client = Langfuse(
        public_key=key,
        secret_key="sk-lf-local-test",  # noqa: S106 - fake key, spans go to memory
        base_url="http://127.0.0.1:9",
        tracer_provider=provider,
        span_exporter=exporter,
        mask=trace_mask,
    )
    return Tracing(client, key)


@asynccontextmanager
async def client(traced: Tracing) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(tracing=traced)
    compiled = graph_with()
    app.dependency_overrides[get_graph] = lambda: compiled
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.parametrize("endpoint", ["/chat", "/chat/stream"])
async def test_each_node_is_a_span_in_one_trace_named_by_the_request_id(endpoint: str) -> None:
    exporter = InMemorySpanExporter()
    traced = tracing(exporter)
    async with client(traced) as c:
        r = await c.post(
            endpoint,
            json={"message": f"easy hike near a lake? email me at {FAKE_EMAIL}"},
            headers={REQUEST_ID_HEADER: RID},
        )
    assert r.headers[REQUEST_ID_HEADER] == RID
    traced.flush()
    spans = exporter.get_finished_spans()
    assert {format(s.context.trace_id, "032x") for s in spans} == {RID}
    names = {s.name for s in spans}
    assert {"chat", "input_guardrail", "classify", "trail_reply", "output_guardrail"} <= names
    root = next(s for s in spans if s.name == "chat")
    assert '"route": "trail"' in json.dumps(dict(root.attributes or {})).replace('\\"', '"')
    everything = json.dumps([dict(s.attributes or {}) for s in spans])
    assert FAKE_EMAIL not in everything and CANARY not in everything


def test_the_mask_walks_nested_data() -> None:
    masked: Any = trace_mask(data={"a": [f"mail {FAKE_EMAIL}", {"b": CANARY}], "n": 3})
    assert masked == {"a": ["mail [EMAIL]", {"b": "[CANARY]"}], "n": 3}
