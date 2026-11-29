"""Fakes for the agent's two outside dependencies: the model and the search service."""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from pydantic import Field


def says(text: str) -> AIMessage:
    """A scripted turn: the model answers with text."""
    return AIMessage(text)


def calls(tool: str, text: str = "", **args: Any) -> AIMessage:
    """A scripted turn: the model asks for a tool (optionally after some text)."""
    return AIMessage(text, tool_calls=[{"name": tool, "args": args, "id": f"call_{tool}"}])


class ScriptedToolModel(BaseChatModel):
    """Plays scripted turns in order, streaming text word by word, then any tool call.

    Records every prompt (`seen`) and whether tools were offered for it (`offered`).
    `fail=True` raises ConnectionError like an unreachable proxy.
    """

    turns: list[AIMessage]
    fail: bool = False
    seen: list[list[BaseMessage]] = Field(default_factory=list)
    offered: list[bool] = Field(default_factory=list)
    tools_bound: bool = False

    @property
    def _llm_type(self) -> str:
        return "scripted-tools"

    def bind_tools(self, tools: Any, **kwargs: Any) -> ScriptedToolModel:
        bound = self.model_copy(update={"tools_bound": True})
        bound.seen, bound.offered = self.seen, self.offered  # share the recordings
        object.__setattr__(bound, "turns", self.turns)  # and the script
        return bound

    def _next(self, messages: list[BaseMessage]) -> AIMessage:
        self.seen.append(list(messages))
        self.offered.append(self.tools_bound)
        if self.fail:
            raise ConnectionError("proxy unreachable")
        return self.turns.pop(0)

    def _generate(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self._next(messages))])

    async def _astream(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any
    ) -> AsyncIterator[ChatGenerationChunk]:
        turn = self._next(messages)
        for word in turn.text.split(" ") if turn.text else []:
            await asyncio.sleep(0)
            yield ChatGenerationChunk(message=AIMessageChunk(content=word + " "))
        for i, call in enumerate(turn.tool_calls):
            chunk = {
                "name": call["name"],
                "args": json.dumps(call["args"]),
                "id": call["id"],
                "index": i,
            }
            yield ChatGenerationChunk(message=AIMessageChunk(content="", tool_call_chunks=[chunk]))


def result(trail_id: str, name: str, score: float) -> dict[str, Any]:
    return {
        "trail_id": trail_id,
        "name": name,
        "tagline": f"{name} tagline",
        "score": score,
        "similarity": 0.5,
        "matched_section": "Overview",
        "snippet": f"About {name}.",
        "difficulty": "Easy",
        "distance_km": 3.2,
        "elevation_gain_m": 90.0,
        "best_for": "Families",
        "dogs_allowed": "Yes, on leash",
    }


class FakeSearch:
    """Stands in for the Phase 2 search service."""

    def __init__(self, results: list[dict[str, Any]] | None = None, down: bool = False) -> None:
        self.results = (
            results
            if results is not None
            else [
                result("cascade-falls-extension", "Cascade Falls Extension", 3.7),
                result("cascade-falls-loop", "Cascade Falls Loop", 2.0),
            ]
        )
        self.down = down
        self.queries: list[str] = []
        self.headers: list[dict[str, str] | None] = []

    async def search(
        self, query: str, k: int, headers: dict[str, str] | None = None
    ) -> dict[str, Any]:
        self.queries.append(query)
        self.headers.append(headers)
        if self.down:
            raise ConnectionError("search service down")
        return {"query": query, "results": self.results[:k], "took_ms": 1.0}

    async def close(self) -> None:
        return None
