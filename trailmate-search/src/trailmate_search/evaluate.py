"""`trailmate-search-eval`: validate retrieval against data/phase-2/test_queries.md.

Two kinds of check:
- QUERIES: is a sensible trail at the top (hit@1), or at least in the top 3 (hit@3)?
- PAIRS: the near-duplicate trails. Does the query that should favour one of a pair rank
  it above its twin? This is the check that shows whether chunks keep the details that
  tell similar trails apart.

    uv run trailmate-search-eval                         # in-process: embedder + JSONL index
    uv run trailmate-search-eval --url http://127.0.0.1:8002   # a running search service
"""

import argparse
import asyncio
import sys
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

import httpx

from trailmate_search.config import get_settings
from trailmate_search.embedder_client import EmbedderClient
from trailmate_search.models import SearchResponse
from trailmate_search.repository import InMemoryRepository
from trailmate_search.service import SearchService

# The table in data/phase-2/test_queries.md, query for query.
QUERIES: list[tuple[str, set[str]]] = [
    ("I want an easy trail near water for tomorrow morning",
     {"silver-lake-circuit", "hidden-spring-trail", "cascade-falls-loop"}),
    ("Something short and dog-friendly, totally flat", {"willow-creek-wander", "old-mill-loop"}),
    ("Looking for a hard scramble with a waterfall", {"thunder-gorge-trail"}),
    ("Best sunset viewpoint hike", {"sunset-bluff-trail"}),
    ("Family hike with wildflowers, nothing too long", {"meadowbrook-path"}),
    ("Alpine trail where I might see snow", {"timberline-pass"}),
    ("Coastal hike with some exposure", {"rocky-point-trail"}),
    ("Quiet forest trail with a creek crossing", {"fern-valley-loop"}),
    ("A waterfall hike but not too crowded", {"cascade-falls-extension"}),
    ("Steep climb with a big payoff view, I don't mind exposure",
     {"eagles-perch-trail", "blackrock-summit"}),
]  # fmt: skip

# (query, the trail that should win, its near-duplicate twin). The first two queries are
# quoted in test_queries.md; the others ask the same thing in different words.
PAIRS: list[tuple[str, str, str]] = [
    ("A waterfall hike but not too crowded", "cascade-falls-extension", "cascade-falls-loop"),
    ("quiet version of the popular waterfall hike", "cascade-falls-extension",
     "cascade-falls-loop"),
    ("longer waterfall hike that continues past the falls", "cascade-falls-extension",
     "cascade-falls-loop"),
    ("flat dog-friendly walk with some history", "old-mill-loop", "willow-creek-wander"),
    ("easy walk past old ruins", "old-mill-loop", "willow-creek-wander"),
    ("short flat dog walk along a creek", "willow-creek-wander", "old-mill-loop"),
]  # fmt: skip

Search = Callable[[str, int], Awaitable[SearchResponse]]


@dataclass
class Report:
    hit1: int = 0
    hit3: int = 0
    pairs_ok: int = 0
    lines: list[str] | None = None


def rank(response: SearchResponse, trail_id: str) -> int | None:
    ids = [r.trail_id for r in response.results]
    return ids.index(trail_id) + 1 if trail_id in ids else None


async def evaluate(search: Search) -> Report:
    report = Report(lines=[])
    assert report.lines is not None
    report.lines.append("| # | Query | Top 3 (score) | hit@1 | hit@3 |")
    report.lines.append("| --- | --- | --- | --- | --- |")
    for n, (query, expected) in enumerate(QUERIES, 1):
        response = await search(query, 3)
        top = [r.trail_id for r in response.results]
        hit1, hit3 = top[0] in expected, bool(expected & set(top))
        report.hit1 += hit1
        report.hit3 += hit3
        shown = ", ".join(f"{r.trail_id} ({r.score:.2f})" for r in response.results)
        report.lines.append(f"| {n} | {query} | {shown} | {'yes' if hit1 else 'NO'} "
                            f"| {'yes' if hit3 else 'NO'} |")  # fmt: skip
    report.lines += [
        "",
        "| Pair query | Should win | Twin | Ranks | OK |",
        "| --- | --- | --- | --- | --- |",
    ]
    for query, winner, twin in PAIRS:
        response = await search(query, 10)
        a, b = rank(response, winner), rank(response, twin)
        ok = a is not None and (b is None or a < b)
        report.pairs_ok += ok
        report.lines.append(
            f"| {query} | {winner} | {twin} | {a} vs {b} | {'yes' if ok else 'NO'} |"
        )
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate retrieval against the test queries.")
    parser.add_argument("--url", help="a running search service; default: search in-process")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    return asyncio.run(_run(args.url))


async def _run(url: str | None) -> int:
    if url:
        client = httpx.AsyncClient(base_url=url, timeout=30)

        async def search(query: str, k: int) -> SearchResponse:
            response = await client.post("/search", json={"query": query, "k": k})
            response.raise_for_status()
            return SearchResponse.model_validate(response.json())
    else:
        settings = get_settings()
        service = SearchService(EmbedderClient(settings.embedder_url),
                                InMemoryRepository.from_index_dir(settings.index_dir),
                                settings.candidates, settings.rerank)  # fmt: skip
        search = service.search

    report = await evaluate(search)
    print("\n".join(report.lines or []))
    print(f"\nhit@1 {report.hit1}/{len(QUERIES)} · hit@3 {report.hit3}/{len(QUERIES)} · "
          f"near-duplicate pairs {report.pairs_ok}/{len(PAIRS)}")  # fmt: skip
    return 0
