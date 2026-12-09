"""What goes into a Langfuse trace, and what never does.

`decision_record` turns a finished run into the trace's root output: every decision the agent
made, the tool it picked, the query it sent, and the reason it gave. That makes "what did the
agent do, and why?" answerable from the trace alone (Phase 4, Day 2).

`trace_mask` (from Phase 1, which owns the personal-data rules) runs on every value before it
leaves the process: PII redaction, plus the system prompt's canary.
"""

import json
from typing import Any

from langchain_core.messages import AIMessage, ToolMessage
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


def search_results(final: AgentState) -> list[list[str] | None]:
    """The trail names each search returned, in order (None for a search that failed)."""
    found: list[list[str] | None] = []
    for message in final.get("messages", []):
        if not isinstance(message, ToolMessage):
            continue
        try:
            body = json.loads(str(message.content))
        except ValueError:
            body = {}
        results = body.get("results") if isinstance(body, dict) else None
        found.append([r["name"] for r in results] if isinstance(results, list) else None)
    return found


def turn_details(final: AgentState, total_ms: float) -> dict[str, Any]:
    """What the chat page's trace panel shows for one turn, saved with the conversation.

    The same facts the stream's `step`, `tool` and `done` events carry, plus the search
    queries and reasons, so a reopened conversation shows the trace it had when it ran.
    The request id is also the Langfuse trace id.
    """
    record = decision_record(final)
    return {
        "request_id": final["request_id"],
        "decisions": record["decisions"],
        "searches": record["searches"],
        "tool_calls": record["tool_calls"],
        "search_results": search_results(final),
        "tier": final.get("tier"),
        "model": final.get("model"),
        "fallback_used": record["fallback_used"],
        "trace": final.get("trace", []),
        "total_ms": total_ms,
    }


__all__ = ["decision_record", "search_results", "trace_mask", "turn_details"]
