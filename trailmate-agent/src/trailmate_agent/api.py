"""HTTP API and chat UI.

    GET  /              the chat page
    POST /chat          one JSON answer
    POST /chat/stream   Server-Sent Events: start, step, token, tool, retract, done
    GET  /health

Run:  uv run trailmate-agent        (http://127.0.0.1:8010)
"""

import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse
from langgraph.graph.state import CompiledStateGraph
from sse_starlette import EventSourceResponse
from trailmate_observability import (
    RequestIdMiddleware,
    Tracing,
    configure_logging,
    current_request_id,
    get_logger,
)

from trailmate_agent.builder import build_agent_graph
from trailmate_agent.config import Settings, get_settings
from trailmate_agent.llm import make_chat_model
from trailmate_agent.memory import ConversationStore
from trailmate_agent.schemas import ChatRequest, ChatResponse
from trailmate_agent.state import AgentState, initial_state
from trailmate_agent.streaming import chat_events
from trailmate_agent.tools import SearchClient
from trailmate_agent.tracing import decision_record, trace_mask

STATIC = Path(__file__).parent / "static"
log = get_logger("trailmate.agent")


AgentGraph = CompiledStateGraph[Any, Any, Any, Any]


def get_graph(request: Request) -> AgentGraph:
    graph: AgentGraph = request.app.state.graph
    return graph


GraphDep = Annotated[AgentGraph, Depends(get_graph)]


def create_app(settings: Settings | None = None, tracing: Tracing | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging("trailmate-agent", settings.log_level, json=settings.log_json)
    # Langfuse is on only when LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are set.
    tracer = tracing if tracing is not None else Tracing.from_env(mask=trace_mask)
    store = ConversationStore(settings.history_messages)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        search = SearchClient(settings.search_url)
        app.state.graph = build_agent_graph(make_chat_model(settings), search, settings)
        log.info("startup", tier=settings.agent_tier, tracing=tracer.enabled)
        yield
        await search.close()
        tracer.shutdown()  # flush buffered spans

    app = FastAPI(title="TrailMate agent", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    app.state.store = store

    def start(body: ChatRequest) -> AgentState:
        # The middleware's id (the caller's X-Request-ID, or a new one) is the chat's id,
        # so logs, the SSE `start` event, the response, and the Langfuse trace all match.
        request_id = current_request_id() or uuid.uuid4().hex
        thread_id = body.thread_id or uuid.uuid4().hex
        return initial_state(request_id, thread_id, body.message, store.history(thread_id))

    def trace_for(state: AgentState) -> Any:
        return tracer.request(
            request_id=state["request_id"],
            session_id=state["thread_id"],
            name="chat",
            tags=["trailmate-agent"],
        )

    def finished(final: AgentState, started: float) -> dict[str, Any]:
        if not final.get("blocked"):  # a blocked message never enters the conversation
            store.add_turn(final["thread_id"], final["text"], final["response"])
        log.info(  # metadata only: never the message or the reply
            "chat",
            thread_id=final["thread_id"],
            route="blocked" if final.get("blocked") else "agent",
            decisions=final.get("decisions", []),
            searches=final.get("searches", 0),
            tier=final.get("tier"),
            model=final.get("model"),
            fallback=final.get("fallback_used", False),
            blocked=final.get("blocked", False),
            nodes=[step["node"] for step in final.get("trace", [])],
            total_ms=round((time.perf_counter() - started) * 1000, 1),
        )
        return decision_record(final)

    @app.get("/", include_in_schema=False)
    async def ui() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok", "tier": settings.agent_tier, "search_url": settings.search_url}

    @app.post("/chat")
    async def chat(body: ChatRequest, graph: GraphDep) -> ChatResponse:
        started, state = time.perf_counter(), start(body)
        with trace_for(state) as trace:
            final: AgentState = await graph.ainvoke(state, config=trace.config)  # type: ignore[assignment]
            trace.finish(finished(final, started))
        return ChatResponse.from_state(final)

    @app.post("/chat/stream")
    async def chat_stream(body: ChatRequest, graph: GraphDep) -> EventSourceResponse:
        started, state = time.perf_counter(), start(body)

        async def events() -> AsyncIterator[dict[str, str]]:
            with trace_for(state) as trace:
                done = lambda final: trace.finish(finished(final, started))  # noqa: E731
                async for event in chat_events(graph, state, done, config=trace.config):
                    yield event

        return EventSourceResponse(events(), ping=15)

    return app


app = create_app()
