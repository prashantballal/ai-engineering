"""The agent's own nodes. Everything else in the graph is Phase 1's, reused unchanged.

    agent     the model decides: answer, search (a tool call), or ask a question
    tools     runs the search the model asked for, and reports the results back to it
    clarify   sends the model's clarifying question as the reply

Decisions are the model's; limits are code's. The model can ask for a search, but at most
`max_searches` run per message, and after that it is called without tools, so it answers.
"""

import time
from collections.abc import Awaitable
from typing import Any, Literal, Protocol, cast

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    HumanMessage,
    SystemMessage,
    ToolMessage,
    message_chunk_to_message,
)
from langgraph.config import get_stream_writer
from trailmate_observability import get_logger, outgoing_headers
from trailmate_workflow.graph.events import emit_retract, emit_token
from trailmate_workflow.graph.state import trace_step
from trailmate_workflow.guardrails.stream_guard import StreamGuard
from trailmate_workflow.prompts import CANARY

from trailmate_agent.config import Settings
from trailmate_agent.prompts import AGENT_SYSTEM_PROMPT
from trailmate_agent.state import AgentState
from trailmate_agent.tools import (
    CLARIFY_TOOL,
    SEARCH_TOOL,
    TOOLS,
    SearchClient,
    elapsed_ms,
    summarize_results,
    tool_content,
)

log = get_logger("trailmate.agent")


class Node(Protocol):
    """A graph node: LangGraph matches nodes by the parameter name `state`."""

    def __call__(self, state: AgentState) -> Awaitable[dict[str, Any]]: ...


FALLBACK_REPLY = (
    "I can't reach my trail assistant right now, sorry! Tell me what kind of hike you're after "
    "(length, difficulty, scenery, dogs) and try again in a moment."
)
SEPARATOR = "\n\n"  # between text from two agent steps in one reply


def emit_tool(**event: Any) -> None:
    """A `tool` SSE event, so the UI can show what the agent is doing."""
    get_stream_writer()({"type": "tool", **event})


def decision_of(message: AIMessage) -> str:
    if not message.tool_calls:
        return "answer"
    return "clarify" if message.tool_calls[0]["name"] == CLARIFY_TOOL else "search"


def make_agent_node(model: BaseChatModel, settings: Settings) -> Node:
    with_tools = model.bind_tools(TOOLS)

    async def agent(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        turn = state.get("messages") or [HumanMessage(state["text"])]
        first_step = not state.get("messages")
        # Tools are offered only while searches remain; without them the model must answer.
        searches_left = state.get("searches", 0) < settings.max_searches
        llm = with_tools if searches_left else model
        prompt = [SystemMessage(AGENT_SYSTEM_PROMPT), *state.get("history", []), *turn]
        previous_reply, previous_shown = state.get("reply", ""), state.get("streamed_text", "")
        guard = StreamGuard(CANARY, settings.stream_holdback_chars)  # per step, never shared
        separator_due = bool(previous_reply)
        full: AIMessageChunk | None = None
        try:
            async for chunk in llm.astream(prompt):
                full = cast(AIMessageChunk, chunk if full is None else full + chunk)
                text: str = chunk.text
                if text:
                    if separator_due:
                        text, separator_due = SEPARATOR + text, False
                    if released := guard.feed(text):
                        emit_token(released)
                if guard.blocked:
                    break  # the output guardrail will replace this reply anyway
            if tail := guard.flush():
                emit_token(tail)
        except Exception as exc:  # proxy down, timeout, bad response: degrade, don't crash
            if previous_shown or guard.released_text:
                emit_retract("model_error", FALLBACK_REPLY)
            else:
                emit_token(FALLBACK_REPLY)
            log.warning("agent_step", decision="fallback", error=type(exc).__name__)
            return {
                "reply": FALLBACK_REPLY,
                "streamed_text": FALLBACK_REPLY,
                "fallback_used": True,
                "decisions": ["fallback"],
                "tier": settings.agent_tier,
                "trace": [trace_step("agent", "fallback", started, error=type(exc).__name__)],
            }
        message = message_chunk_to_message(full) if full is not None else AIMessage("")
        assert isinstance(message, AIMessage)
        decision = decision_of(message)
        details: dict[str, Any] = {
            "tier": settings.agent_tier,
            "tools_offered": searches_left,
            "model": message.response_metadata.get("model_name"),
        }
        if message.tool_calls:
            details["tool"] = message.tool_calls[0]["name"]
        if guard.blocked:
            details["stopped"] = guard.block_reason
        # Metadata only. The tool's `reason` is model text, so it goes to the trace, not logs.
        log.info(
            "agent_step", decision=decision, **{k: v for k, v in details.items() if v is not None}
        )
        return {
            "messages": [*turn, message] if first_step else [message],
            "decisions": [decision],
            "reply": previous_reply + guard.raw_text,
            "streamed_text": previous_shown + guard.released_text,
            "tier": settings.agent_tier,
            "model": details["model"],
            "fallback_used": False,
            "trace": [trace_step("agent", decision, started, **details)],
        }

    return agent


def make_tools_node(search: SearchClient, settings: Settings) -> Node:
    async def tools(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        last = state["messages"][-1]
        assert isinstance(last, AIMessage)
        replies: list[ToolMessage] = []
        searches = state.get("searches", 0)
        details: dict[str, Any] = {}
        for call in last.tool_calls:
            if call["name"] != SEARCH_TOOL or searches >= settings.max_searches:
                content = '{"error": "not run: no searches left, answer with what you have"}'
                replies.append(ToolMessage(content, tool_call_id=call["id"]))
                continue
            searches += 1
            emit_tool(name=SEARCH_TOOL, status="start")
            try:
                body = await search.search(
                    str(call["args"].get("query", "")), settings.search_k, outgoing_headers()
                )
            except Exception as exc:  # the search service is down: tell the model, carry on
                emit_tool(name=SEARCH_TOOL, status="error")
                content = '{"error": "trail search is unavailable right now"}'
                replies.append(ToolMessage(content, tool_call_id=call["id"]))
                details = {"error": type(exc).__name__}
                continue
            summary = summarize_results(body, settings.close_call_margin)
            names = [r["name"] for r in summary["results"]]
            emit_tool(
                name=SEARCH_TOOL, status="done", results=names, close_call=summary["close_call"]
            )
            replies.append(ToolMessage(tool_content(summary), tool_call_id=call["id"]))
            details = {
                "results": len(names),
                "close_call": summary["close_call"],
                "top": body["results"][0]["trail_id"] if names else None,
            }
        outcome = "error" if "error" in details else "searched"
        log.info(
            "tool_call",
            tool=SEARCH_TOOL,
            outcome=outcome,
            searches=searches,
            ms=elapsed_ms(started),
            **details,
        )
        return {
            "messages": replies,
            "searches": searches,
            "trace": [
                trace_step(
                    "tools",
                    outcome,
                    started,
                    searches=searches,
                    **details,
                    search_ms=elapsed_ms(started),
                )
            ],
        }

    return tools


def make_clarify_node(settings: Settings) -> Node:
    async def clarify(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        last = state["messages"][-1]
        assert isinstance(last, AIMessage)
        question = str(last.tool_calls[0]["args"].get("question", "")).strip()
        previous_reply, previous_shown = state.get("reply", ""), state.get("streamed_text", "")
        text = (SEPARATOR if previous_reply else "") + question
        guard = StreamGuard(CANARY, settings.stream_holdback_chars)  # model text: check it too
        released = guard.feed(text) + guard.flush()
        if released:
            emit_token(released)
        return {
            "reply": previous_reply + guard.raw_text,
            "streamed_text": previous_shown + guard.released_text,
            "trace": [trace_step("clarify", "asked", started)],
        }

    return clarify


def route_after_input(state: AgentState) -> Literal["blocked_reply", "agent"]:
    return "blocked_reply" if state.get("blocked") else "agent"


def route_after_agent(state: AgentState) -> Literal["tools", "clarify", "output_guardrail"]:
    """The model's decision, read from its message: plain code, no second model call."""
    if state.get("fallback_used"):
        return "output_guardrail"
    last = state["messages"][-1]
    if not isinstance(last, AIMessage) or not last.tool_calls:
        return "output_guardrail"
    return "clarify" if last.tool_calls[0]["name"] == CLARIFY_TOOL else "tools"
