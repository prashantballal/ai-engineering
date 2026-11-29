"""The HTTP contract for the agent."""

from typing import Any

from pydantic import BaseModel, Field
from trailmate_workflow.schemas import TraceStepOut

from trailmate_agent.state import AgentState


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10_000)
    # Messages with the same thread_id are one conversation. Omit it to start a new one.
    thread_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class ChatResponse(BaseModel):
    request_id: str
    thread_id: str
    response: str
    route: str  # "agent" or "blocked"
    decisions: list[str]  # what the agent decided, in order: ["search", "answer"]
    searches: int
    tier: str | None = None
    model: str | None = None
    fallback_used: bool = False
    blocked: bool = False
    trace: list[TraceStepOut]

    @classmethod
    def from_state(cls, state: AgentState) -> ChatResponse:
        blocked = bool(state.get("blocked"))
        values: dict[str, Any] = {
            "request_id": state["request_id"],
            "thread_id": state["thread_id"],
            "response": state["response"],
            "route": "blocked" if blocked else "agent",
            "decisions": state.get("decisions", []),
            "searches": state.get("searches", 0),
            "tier": state.get("tier"),
            "model": state.get("model"),
            "fallback_used": state.get("fallback_used", False),
            "blocked": blocked,
            "trace": state["trace"],
        }
        return cls(**values)
