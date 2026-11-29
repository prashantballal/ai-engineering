"""Parsing and chunking, checked against the real sample dataset."""

import json
from pathlib import Path

import pytest

from trailmate_ingest.chunking import chunk_trail
from trailmate_ingest.cli import main
from trailmate_ingest.load import trail_row, write_jsonl
from trailmate_ingest.parse import Section, Trail, parse_folder, parse_trail

DATA = Path(__file__).resolve().parents[2] / "data/phase-2/trails"


def test_parses_title_tagline_sections_and_facts() -> None:
    trail = parse_trail(DATA / "cascade-falls-loop.md")

    assert trail.trail_id == "cascade-falls-loop"
    assert trail.name == "Cascade Falls Loop"
    assert trail.tagline.startswith("A short, family-friendly loop")
    assert [s.name for s in trail.sections] == ["Overview", "Details", "Trail Notes"]
    assert trail.facts["Difficulty"] == "Easy"
    assert trail.number("Distance") == 3.2 and trail.number("Elevation Gain") == 90


def test_long_document_keeps_all_six_sections() -> None:
    trail = parse_trail(DATA / "thunder-gorge-trail.md")

    assert [s.name for s in trail.sections] == [
        "Overview", "Details", "Water Crossings", "Trail Notes", "Safety Notes", "Best Season",
    ]  # fmt: skip


def test_every_trail_parses_with_facts() -> None:
    trails = parse_folder(DATA)

    assert len(trails) == 16
    assert all(t.facts.get("Difficulty") and t.number("Distance") for t in trails)


def test_one_labelled_chunk_per_section() -> None:
    chunks = chunk_trail(parse_trail(DATA / "cascade-falls-loop.md"))

    assert [c.section for c in chunks] == ["Overview", "Details", "Trail Notes"]
    assert chunks[2].embedded_text.startswith("Cascade Falls Loop — Trail Notes: The trail is wide")
    assert chunks[0].content.startswith("A short, family-friendly loop")  # tagline kept
    assert all(c.embedded_text.endswith(c.content) for c in chunks)


def test_details_are_rewritten_as_words() -> None:
    chunks = chunk_trail(parse_trail(DATA / "cascade-falls-loop.md"))
    details = next(c for c in chunks if c.section == "Details")

    assert details.content == (
        "Easy difficulty. 3.2 km, a short hike. 90 m of elevation gain, gentle climbing. "
        "Best for Families, waterfall views, short outings. Dogs: Yes, on leash, dog-friendly."
    )


def test_flat_trails_are_called_flat() -> None:
    chunks = chunk_trail(parse_trail(DATA / "meadowbrook-path.md"))

    assert "flat" in next(c for c in chunks if c.section == "Details").content


def test_short_document_still_gives_whole_sections() -> None:
    chunks = chunk_trail(parse_trail(DATA / "meadowbrook-path.md"))

    assert [c.section for c in chunks] == ["Overview", "Details", "Trail Notes"]
    assert all(len(c.content) > 40 for c in chunks)


def test_whole_dataset_gives_51_chunks() -> None:
    chunks = [c for t in parse_folder(DATA) for c in chunk_trail(t)]

    assert len(chunks) == 14 * 3 + 3 + 6  # 14 normal trails, Meadowbrook, Thunder Gorge
    assert len({(c.trail_id, c.section) for c in chunks}) == len(chunks)


def test_an_oversized_section_is_split_on_sentences() -> None:
    long_text = " ".join(f"Sentence number {i} about the trail." for i in range(100))
    trail = Trail("t", "Test Trail", "", (Section("Trail Notes", long_text, 0),))

    chunks = chunk_trail(trail, max_chars=500)

    assert len(chunks) > 1
    assert all(len(c.content) <= 500 for c in chunks)
    assert chunks[1].section == "Trail Notes (part 2)"
    assert chunks[1].embedded_text.startswith("Test Trail — Trail Notes (part 2): Sentence")
    assert " ".join(c.content for c in chunks) == long_text


def test_trail_row_maps_facts_to_columns() -> None:
    row = trail_row(parse_trail(DATA / "old-mill-loop.md"))

    assert row["name"] == "Old Mill Loop"
    assert isinstance(row["distance_km"], float)
    assert row["dogs_allowed"] is not None


def test_jsonl_output_round_trips(tmp_path: Path) -> None:
    trail = parse_trail(DATA / "meadowbrook-path.md")
    chunks = chunk_trail(trail)

    write_jsonl(tmp_path, [trail], chunks, [[0.1, 0.2]] * len(chunks))

    lines = (tmp_path / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["section"] for line in lines] == ["Overview", "Details", "Trail Notes"]
    assert json.loads((tmp_path / "trails.json").read_text())[0]["trail_id"] == "meadowbrook-path"


def test_dry_run_embeds_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--dry-run"]) == 0
    assert "16 trails -> 51 chunks" in capsys.readouterr().out


def test_postgres_target_needs_a_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert main(["--target", "postgres"]) == 1
