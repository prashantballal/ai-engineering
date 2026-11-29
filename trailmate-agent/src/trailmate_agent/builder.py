"""The Phase 3 graph: Phase 1's graph with `classify` and its three reply nodes replaced by
an agent loop.

    START → receive → input_guardrail ─(blocked)→ blocked_reply ─────────────────────┐
                                      └(allowed)→ agent ─(answer)──────────────────────┤
                                                    ↑ └─(search)→ tools ─┐               │
                                                    └─────────────────────┘               │
                                                      └─(clarify)→ clarify ─────────────┤
                                                              output_guardrail → respond → END
"""

from typing import Any

from langchain_core.language_models import BaseChatModel
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from trailmate_workflow.graph import nodes as phase1
from trailmate_workflow.graph.guardrail_nodes import (
    make_blocked_reply,
    make_input_guardrail,
    make_output_guardrail,
)
from trailmate_workflow.prompts import CANARY

from trailmate_agent.config import Settings
from trailmate_agent.nodes import (
    make_agent_node,
    make_clarify_node,
    make_tools_node,
    route_after_agent,
    route_after_input,
)
from trailmate_agent.state import AgentState
from trailmate_agent.tools import SearchClient


def build_agent_graph(
    model: BaseChatModel, search: SearchClient, settings: Settings
) -> CompiledStateGraph[Any, Any, Any, Any]:
    graph = StateGraph(AgentState)
    graph.add_node("receive", phase1.receive)  # Phase 1, unchanged
    graph.add_node("input_guardrail", make_input_guardrail(settings.max_input_chars))
    graph.add_node("blocked_reply", make_blocked_reply(settings.max_input_chars))
    graph.add_node("agent", make_agent_node(model, settings))  # Phase 3
    graph.add_node("tools", make_tools_node(search, settings))
    graph.add_node("clarify", make_clarify_node(settings))
    graph.add_node("output_guardrail", make_output_guardrail(CANARY))  # Phase 1, unchanged
    graph.add_node("respond", phase1.respond)

    graph.add_edge(START, "receive")
    graph.add_edge("receive", "input_guardrail")
    graph.add_conditional_edges("input_guardrail", route_after_input, ["blocked_reply", "agent"])
    graph.add_conditional_edges(
        "agent", route_after_agent, ["tools", "clarify", "output_guardrail"]
    )
    graph.add_edge("tools", "agent")  # results go back to the model, which decides again
    graph.add_edge("clarify", "output_guardrail")
    graph.add_edge("blocked_reply", "output_guardrail")
    graph.add_edge("output_guardrail", "respond")
    graph.add_edge("respond", END)
    return graph.compile()
