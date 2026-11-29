"""HTTP layer: the FastAPI app, its lifespan, and routes.

Run it with:  uv run uvicorn trailmate_workflow.api:app --host 127.0.0.1 --port 8000
"""

import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from langgraph.graph.state import CompiledStateGraph
from sse_starlette import EventSourceResponse
from trailmate_observability import (
    RequestIdMiddleware,
    Tracing,
    configure_logging,
    current_request_id,
    get_logger,
)

from trailmate_workflow.config import Settings, get_settings
from trailmate_workflow.graph.builder import build_graph
from trailmate_workflow.graph.state import initial_state
from trailmate_workflow.guardrails.trace_mask import trace_mask
from trailmate_workflow.llm import make_reply_models
from trailmate_workflow.observability import log_request
from trailmate_workflow.schemas import ChatRequest, ChatResponse
from trailmate_workflow.streaming import chat_events


def get_graph(request: Request) -> CompiledStateGraph:
    """Dependency: the graph compiled once at startup. Tests override this."""
    return request.app.state.graph


GraphDep = Annotated[CompiledStateGraph, Depends(get_graph)]


def create_app(settings: Settings | None = None, tracing: Tracing | None = None) -> FastAPI:
    settings = settings or get_settings()
    # Phase 4: Langfuse is on only when LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are set.
    tracer = tracing if tracing is not None else Tracing.from_env(mask=trace_mask)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Runs once at startup (before `yield`) and once at shutdown (after it).
        # Phase 4: JSON lines with service and request_id (LOG_JSON=false for plain console).
        configure_logging("trailmate-workflow", settings.log_level, json=settings.log_json)
        get_logger("trailmate").info("startup", tracing=tracer.enabled)
        # Compile once and reuse: a compiled graph holds no per-request state, so all
        # requests can share it safely. Building the model clients makes no network call.
        app.state.graph = build_graph(make_reply_models(settings), settings)
        yield
        tracer.shutdown()  # flush buffered spans

    app = FastAPI(title="TrailMate workflow", version="0.1.0", lifespan=lifespan)
    # Phase 4: reuse the caller's X-Request-ID (or make one), echo it, bind it to every log line.
    app.add_middleware(RequestIdMiddleware)

    def new_request_id() -> str:
        return current_request_id() or uuid.uuid4().hex

    def trace_for(request_id: str) -> Any:
        # One Langfuse trace per request; its trace id is the request id.
        return tracer.request(
            request_id=request_id, session_id=request_id, name="chat", tags=["trailmate-workflow"]
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/chat")
    async def chat(body: ChatRequest, graph: GraphDep) -> ChatResponse:
        """Run one message through the graph and return the final state as JSON."""
        request_id = new_request_id()
        started = time.perf_counter()
        with trace_for(request_id) as trace:
            state = await graph.ainvoke(
                initial_state(request_id, body.message), config=trace.config
            )
            response = ChatResponse.from_state(state)
            trace.finish(response.model_dump())  # route, rule ids, verdicts: the decisions
        log_request(response, started)
        return response

    @app.post("/chat/stream")
    async def chat_stream(body: ChatRequest, graph: GraphDep) -> EventSourceResponse:
        """Same graph, streamed as Server-Sent Events: start, step…, token…, done.

        sse-starlette sends a keep-alive comment every 15 s and cancels the generator
        (and so the graph run and the model call) when the client disconnects.
        """
        request_id = new_request_id()

        async def events() -> AsyncIterator[dict[str, str]]:
            with trace_for(request_id) as trace:
                finish = lambda response: trace.finish(response.model_dump())  # noqa: E731
                async for event in chat_events(
                    graph, request_id, body.message, trace.config, finish
                ):
                    yield event

        return EventSourceResponse(events(), ping=15)

    return app


app = create_app()
