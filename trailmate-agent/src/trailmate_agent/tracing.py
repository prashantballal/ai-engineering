"""What goes into a Langfuse trace, and what never does.

`decision_record` turns a finished run into the trace's root output: every decision the agent
made, the tool it picked, the query it sent, and the reason it gave. That makes "what did the
agent do, and why?" answerable from the trace alone (Phase 4, Day 2).

`trace_mask` (from Phase 1, which owns the personal-data rules) runs on every value before it
leaves the process: PII redaction, plus the system prompt's canary.
"""

from typing import Any

from langchain_core.messages import AIMessage
from trailmate_workflow.guardrails.trace_mask import trace_mask

from trailmate_agent.state import AgentState


def decision_record(final: AgentState) -> dict[str, Any]:
    """The run's decisions, in order, with each tool call's arguments (including `reason`)."""
    tool_calls = [
        {"tool": call["name"], **call["args"]}
        for message in final.get("messages", [])
        if isinstance(message, AIMessage)
        for call in message.tool_calls
    ]
    return {
        "route": "blocked" if final.get("blocked") else "agent",
        "decisions": final.get("decisions", []),
        "tool_calls": tool_calls,
        "searches": final.get("searches", 0),
        "blocked": final.get("blocked", False),
        "fallback_used": final.get("fallback_used", False),
        "response": final.get("response", ""),
    }


__all__ = ["decision_record", "trace_mask"]
