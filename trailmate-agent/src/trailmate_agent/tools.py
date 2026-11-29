"""The agent's tools: their schemas (what the model sees) and the search client (what runs).

The model only ever *asks* for a tool call; the graph's `tools` node decides whether and
how it runs. That keeps limits (how many searches, how long they may take) in code.
"""

import json
import time
from typing import Any

import httpx
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import BaseModel, Field


class SearchTrails(BaseModel):
    """Search TrailMate's trail database for trails that match what the person wants."""

    query: str = Field(description="A short description of the trail the person wants")
    reason: str = Field(description="One short sentence: why a search is needed")


class AskClarifyingQuestion(BaseModel):
    """Ask the person one short question when the request is too vague to search well."""

    question: str = Field(description="The single question to ask")
    reason: str = Field(description="One short sentence: what is missing")


SEARCH_TOOL = "search_trails"
CLARIFY_TOOL = "ask_clarifying_question"


def _tool(name: str, schema: type[BaseModel]) -> dict[str, Any]:
    """The OpenAI-format tool definition the model sees, under a snake_case name."""
    spec = convert_to_openai_tool(schema)
    spec["function"]["name"] = name
    return spec


TOOLS = [_tool(SEARCH_TOOL, SearchTrails), _tool(CLARIFY_TOOL, AskClarifyingQuestion)]


class SearchClient:
    """Calls the Phase 2 search service (Python or Java: same contract)."""

    def __init__(self, base_url: str, timeout: float = 30.0) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout)

    async def search(
        self, query: str, k: int, headers: dict[str, str] | None = None
    ) -> dict[str, Any]:
        response = await self._client.post(
            "/search", json={"query": query, "k": k}, headers=headers
        )
        response.raise_for_status()
        body: dict[str, Any] = response.json()
        return body

    async def close(self) -> None:
        await self._client.aclose()


def summarize_results(body: dict[str, Any], close_call_margin: float) -> dict[str, Any]:
    """What the model gets back: the facts it may quote, plus a close-call hint."""
    results = body.get("results", [])
    close_call = len(results) >= 2 and results[0]["score"] - results[1]["score"] < close_call_margin
    return {
        "close_call": close_call,
        "results": [
            {
                "name": r["name"],
                "difficulty": r["difficulty"],
                "distance_km": r["distance_km"],
                "elevation_gain_m": r["elevation_gain_m"],
                "dogs_allowed": r["dogs_allowed"],
                "best_for": r["best_for"],
                "summary": r["tagline"],
                "matched": f"{r['matched_section']}: {r['snippet'][:280]}",
            }
            for r in results
        ],
    }


def tool_content(summary: dict[str, Any]) -> str:
    return json.dumps(summary, ensure_ascii=False)


def elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 1)
