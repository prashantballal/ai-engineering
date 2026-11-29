"""The agent's state. It extends Phase 1's state with the agent's conversation and decisions.

Phase 1's nodes (receive, input_guardrail, blocked_reply, output_guardrail, respond) read
and write the same keys they always did, which is why they can be reused unchanged.
"""

import operator
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from trailmate_workflow.graph.state import TraceStep


class AgentState(TypedDict, total=False):
    request_id: str
    thread_id: str
    message: str  # the raw message: never logged, traced, or sent to the model
    text: str  # normalized and redacted by Phase 1's nodes: what the model sees
    history: list[AnyMessage]  # earlier turns of this conversation, oldest first
    messages: Annotated[list[AnyMessage], add_messages]  # this turn: question, tool calls, results
    decisions: Annotated[list[str], operator.add]  # e.g. ["search", "answer"]
    searches: int
    reply: str
    response: str
    trace: Annotated[list[TraceStep], operator.add]
    tier: str | None
    model: str | None
    fallback_used: bool
    input_verdict: str
    blocked: bool
    block_reason: str | None
    streamed_text: str
    output_verdict: str


def initial_state(
    request_id: str, thread_id: str, message: str, history: list[AnyMessage]
) -> AgentState:
    return {
        "request_id": request_id,
        "thread_id": thread_id,
        "message": message,
        "history": history,
        "trace": [],
        "decisions": [],
        "searches": 0,
    }
