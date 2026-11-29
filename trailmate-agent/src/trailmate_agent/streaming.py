"""One graph run as SSE events, exactly as in Phase 1, plus `tool` events.

start → step… / token… / tool… / retract → done      (or → error)
"""

import json
from collections.abc import AsyncIterator, Callable
from typing import Any

from trailmate_observability import get_logger

from trailmate_agent.schemas import ChatResponse
from trailmate_agent.state import AgentState

log = get_logger("trailmate.agent")
GENERIC_ERROR = "Something went wrong. Please try again."


def _event(name: str, payload: dict[str, Any]) -> dict[str, str]:
    return {"event": name, "data": json.dumps(payload)}


async def chat_events(
    graph: Any,
    state: AgentState,
    on_done: Callable[[AgentState], Any],
    config: dict[str, Any] | None = None,
) -> AsyncIterator[dict[str, str]]:
    yield _event("start", {"request_id": state["request_id"], "thread_id": state["thread_id"]})
    final: AgentState | None = None
    try:
        async for part in graph.astream(
            state, config=config, stream_mode=["updates", "custom", "values"], version="v2"
        ):
            kind, data = part["type"], part["data"]
            if kind == "updates":
                for update in data.values():
                    for step in (update or {}).get("trace", []):  # never the raw update
                        yield _event("step", step)
            elif kind == "custom":
                yield _event(data["type"], {k: v for k, v in data.items() if k != "type"})
            elif kind == "values":
                final = data
    except Exception as exc:
        log.error("stream_failed", error=type(exc).__name__)
        yield _event("error", {"message": GENERIC_ERROR})
        return
    assert final is not None
    on_done(final)
    yield _event("done", ChatResponse.from_state(final).model_dump())
