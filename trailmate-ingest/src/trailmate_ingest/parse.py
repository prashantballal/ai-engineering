"""Parse one trail write-up: `# Name`, an italic tagline, then `## Section` blocks.

The "Details" section is a list of `- Key: Value` facts, which become trail columns
(difficulty, distance, ...) so an answer can quote them exactly instead of paraphrasing.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

_TITLE = re.compile(r"^# (.+)$", re.M)
_TAGLINE = re.compile(r"^\*(.+)\*$", re.M)
_SECTION = re.compile(r"^## (.+)$", re.M)
_FACT = re.compile(r"^- ([^:]+):\s*(.+)$", re.M)
_NUMBER = re.compile(r"[\d.]+")


@dataclass(frozen=True)
class Section:
    name: str
    text: str
    position: int


@dataclass(frozen=True)
class Trail:
    trail_id: str
    name: str
    tagline: str
    sections: tuple[Section, ...]
    facts: dict[str, str] = field(default_factory=dict)

    def number(self, fact: str) -> float | None:
        """'3.2 km' -> 3.2; None when the fact is missing."""
        match = _NUMBER.search(self.facts.get(fact, ""))
        return float(match.group()) if match else None


def parse_trail(path: Path) -> Trail:
    text = path.read_text(encoding="utf-8")
    title = _TITLE.search(text)
    if title is None:
        raise ValueError(f"{path.name}: no '# Title' line")
    tagline = _TAGLINE.search(text)
    headings = list(_SECTION.finditer(text))
    sections = []
    for position, heading in enumerate(headings):
        end = headings[position + 1].start() if position + 1 < len(headings) else len(text)
        body = " ".join(text[heading.end() : end].split())  # one line, single spaces
        if body:
            sections.append(Section(heading.group(1).strip(), body, position))
    details = next((s for s in sections if s.name == "Details"), None)
    facts = {}
    if details is not None:
        raw = text[text.index("## Details") :]
        raw = raw[: m.start()] if (m := _SECTION.search(raw, 3)) else raw
        facts = {k.strip(): v.strip() for k, v in _FACT.findall(raw)}
    return Trail(
        trail_id=path.stem,
        name=title.group(1).strip(),
        tagline=tagline.group(1).strip() if tagline else "",
        sections=tuple(sections),
        facts=facts,
    )


def parse_folder(folder: Path) -> list[Trail]:
    return [parse_trail(path) for path in sorted(folder.glob("*.md"))]
