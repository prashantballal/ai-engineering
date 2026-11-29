"""Chunking: one chunk per section, labelled with its trail and section before embedding.

Why sections, not fixed-size pieces: each section already has one topic (overview, facts,
notes, safety), and every section here is under ~200 words, so nothing needs cutting.

Why the label: a vector of "The trail is wide and well-maintained..." alone could belong to
any trail. Embedding "Cascade Falls Loop — Trail Notes: The trail is wide..." keeps the
trail's identity inside the vector, which is what lets near-duplicate trails stay apart.

The Details section is rewritten as words before embedding (Day 4 tuning). Embeddings
understand "flat" and "dog-friendly" far better than "Elevation Gain: 10 m" and
"Dogs Allowed: Yes": validated against the test queries, this plus reranking took
hit@1 from 6/10 to 10/10 (docs/phase-2/RETRIEVAL_NOTES.md).

No overlap: overlap protects sentences cut at chunk boundaries, and section boundaries
never cut a sentence. A section longer than `max_chars` (none in this dataset) is split
on paragraph-sized sentence groups, each keeping the same label.
"""

import re
from dataclasses import dataclass

from trailmate_ingest.parse import Trail

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Chunk:
    trail_id: str
    section: str
    position: int
    content: str  # the section text as written
    embedded_text: str  # what is actually embedded: label + content


def label(trail: Trail, section: str) -> str:
    return f"{trail.name} — {section}: "


def describe_details(trail: Trail) -> str:
    """The Details facts as plain sentences, with the words a hiker would use."""
    distance = trail.number("Distance")
    gain = trail.number("Elevation Gain")
    dogs = trail.facts.get("Dogs Allowed", "")
    parts = [f"{trail.facts.get('Difficulty', 'Unknown')} difficulty."]
    if distance is not None:
        length = "short" if distance < 4 else "medium length" if distance <= 10 else "long"
        parts.append(f"{distance:g} km, a {length} hike.")
    if gain is not None:
        climb = (
            "flat" if gain < 50
            else "gentle climbing" if gain < 200
            else "moderate climbing" if gain < 600
            else "steep, a big climb"
        )  # fmt: skip
        parts.append(f"{gain:g} m of elevation gain, {climb}.")
    if best_for := trail.facts.get("Best For"):
        parts.append(f"Best for {best_for}.")
    if dogs:
        friendly = "dog-friendly" if dogs.lower().startswith("yes") else "no dogs allowed"
        parts.append(f"Dogs: {dogs}, {friendly}.")
    return " ".join(parts)


def chunk_trail(trail: Trail, max_chars: int = 1500) -> list[Chunk]:
    chunks = []
    for section in trail.sections:
        content = section.text
        if section.name == "Details" and trail.facts:
            content = describe_details(trail)
        if section.name == "Overview" and trail.tagline:
            content = f"{trail.tagline} {content}"  # the tagline is a one-line summary: keep it
        for i, piece in enumerate(_split(content, max_chars)):
            name = section.name if i == 0 else f"{section.name} (part {i + 1})"
            chunks.append(
                Chunk(trail.trail_id, name, section.position, piece, label(trail, name) + piece)
            )
    return chunks


def _split(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    pieces, current = [], ""
    for sentence in _SENTENCE_END.split(text):
        if current and len(current) + 1 + len(sentence) > max_chars:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    return pieces + [current] if current else pieces
