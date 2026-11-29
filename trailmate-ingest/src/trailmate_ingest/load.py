"""Where the chunks go: Postgres + pgvector, or a JSONL file for the in-memory search backend.

Loading is idempotent: run it twice and you get the same rows, not duplicates. Each trail is
upserted, its old chunks deleted and the new ones inserted, all in one transaction.
"""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from trailmate_ingest.chunking import Chunk
from trailmate_ingest.parse import Trail

UPSERT_TRAIL = """
INSERT INTO trails (trail_id, name, tagline, difficulty, distance_km, elevation_gain_m,
                    best_for, dogs_allowed)
VALUES (%(trail_id)s, %(name)s, %(tagline)s, %(difficulty)s, %(distance_km)s,
        %(elevation_gain_m)s, %(best_for)s, %(dogs_allowed)s)
ON CONFLICT (trail_id) DO UPDATE SET
    name = EXCLUDED.name, tagline = EXCLUDED.tagline, difficulty = EXCLUDED.difficulty,
    distance_km = EXCLUDED.distance_km, elevation_gain_m = EXCLUDED.elevation_gain_m,
    best_for = EXCLUDED.best_for, dogs_allowed = EXCLUDED.dogs_allowed
"""
DELETE_CHUNKS = "DELETE FROM trail_chunks WHERE trail_id = %(trail_id)s"
INSERT_CHUNK = """
INSERT INTO trail_chunks (trail_id, section, position, content, embedded_text, embedding)
VALUES (%(trail_id)s, %(section)s, %(position)s, %(content)s, %(embedded_text)s, %(embedding)s)
"""


def trail_row(trail: Trail) -> dict[str, Any]:
    return {
        "trail_id": trail.trail_id,
        "name": trail.name,
        "tagline": trail.tagline,
        "difficulty": trail.facts.get("Difficulty"),
        "distance_km": trail.number("Distance"),
        "elevation_gain_m": trail.number("Elevation Gain"),
        "best_for": trail.facts.get("Best For"),
        "dogs_allowed": trail.facts.get("Dogs Allowed"),
    }


def chunk_row(chunk: Chunk, vector: Sequence[float]) -> dict[str, Any]:
    return {
        "trail_id": chunk.trail_id,
        "section": chunk.section,
        "position": chunk.position,
        "content": chunk.content,
        "embedded_text": chunk.embedded_text,
        "embedding": list(vector),
    }


def load_postgres(database_url: str, trails: list[Trail], chunks: list[Chunk],
                  vectors: list[list[float]]) -> None:  # fmt: skip
    import numpy as np
    import psycopg
    from pgvector.psycopg import register_vector

    with psycopg.connect(database_url) as conn:
        register_vector(conn)  # teaches psycopg to send numpy arrays as `vector` values
        with conn.transaction(), conn.cursor() as cur:
            for trail in trails:
                cur.execute(UPSERT_TRAIL, trail_row(trail))
                cur.execute(DELETE_CHUNKS, {"trail_id": trail.trail_id})
            for chunk, vector in zip(chunks, vectors, strict=True):
                row = chunk_row(chunk, vector)
                row["embedding"] = np.array(vector, dtype=np.float32)
                cur.execute(INSERT_CHUNK, row)


def write_jsonl(out_dir: Path, trails: list[Trail], chunks: list[Chunk],
                vectors: list[list[float]]) -> None:  # fmt: skip
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "trails.json").write_text(
        json.dumps([trail_row(t) for t in trails], indent=2), encoding="utf-8"
    )
    with (out_dir / "chunks.jsonl").open("w", encoding="utf-8") as f:
        for chunk, vector in zip(chunks, vectors, strict=True):
            f.write(json.dumps(chunk_row(chunk, vector)) + "\n")
