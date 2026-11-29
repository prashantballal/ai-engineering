"""Where the vectors live. Two implementations of one small interface:

- PgvectorRepository: Postgres + pgvector, the production path. `<=>` is cosine distance,
  so similarity = 1 - distance, and the HNSW index makes the ORDER BY fast at scale.
- InMemoryRepository: the same maths in numpy over the JSONL index. Used by tests and on
  machines without pgvector. With unit vectors, cosine similarity is a dot product.
"""

import json
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from trailmate_search.retrieval import ChunkHit

NEAREST_SQL = """
SELECT c.trail_id, c.section, c.content, c.embedded_text,
       1 - (c.embedding <=> %(query)s) AS similarity,
       t.name, t.tagline, t.difficulty, t.distance_km, t.elevation_gain_m,
       t.best_for, t.dogs_allowed
FROM trail_chunks AS c
JOIN trails AS t ON t.trail_id = c.trail_id
ORDER BY c.embedding <=> %(query)s
LIMIT %(limit)s
"""
TRAIL_COLUMNS = ("name", "tagline", "difficulty", "distance_km", "elevation_gain_m",
                 "best_for", "dogs_allowed")  # fmt: skip


class ChunkRepository(Protocol):
    async def nearest(self, vector: list[float], limit: int) -> list[ChunkHit]: ...

    async def count(self) -> int: ...

    async def close(self) -> None: ...


class InMemoryRepository:
    def __init__(self, chunks: list[dict[str, Any]], trails: dict[str, dict[str, Any]]) -> None:
        self._chunks = chunks
        self._trails = trails
        self._matrix = np.array([c["embedding"] for c in chunks], dtype=np.float32)

    @classmethod
    def from_index_dir(cls, index_dir: Path) -> InMemoryRepository:
        chunks_file = index_dir / "chunks.jsonl"
        if not chunks_file.exists():
            raise FileNotFoundError(
                f"{chunks_file} not found: run `uv run trailmate-ingest --target jsonl` first"
            )
        lines = chunks_file.read_text(encoding="utf-8").splitlines()
        chunks = [json.loads(line) for line in lines if line]
        trails_list = json.loads((index_dir / "trails.json").read_text(encoding="utf-8"))
        return cls(chunks, {t["trail_id"]: t for t in trails_list})

    async def nearest(self, vector: list[float], limit: int) -> list[ChunkHit]:
        scores = self._matrix @ np.array(vector, dtype=np.float32)
        order = np.argsort(-scores)[:limit]
        return [self._hit(int(i), float(scores[i])) for i in order]

    def _hit(self, i: int, score: float) -> ChunkHit:
        chunk = self._chunks[i]
        trail = self._trails[chunk["trail_id"]]
        facts = {key: trail.get(key) for key in TRAIL_COLUMNS}
        return ChunkHit(chunk["trail_id"], chunk["section"], chunk["content"],
                        chunk["embedded_text"], score, score, facts)  # fmt: skip

    async def count(self) -> int:
        return len(self._chunks)

    async def close(self) -> None:
        return None


class PgvectorRepository:
    def __init__(self, database_url: str) -> None:
        from pgvector.psycopg import register_vector_async
        from psycopg_pool import AsyncConnectionPool

        async def configure(conn: Any) -> None:
            await register_vector_async(conn)  # send numpy arrays as `vector` values

        self._pool = AsyncConnectionPool(database_url, configure=configure, open=False)

    async def open(self) -> None:
        await self._pool.open()

    async def nearest(self, vector: list[float], limit: int) -> list[ChunkHit]:
        params = {"query": np.array(vector, dtype=np.float32), "limit": limit}
        async with self._pool.connection() as conn, conn.cursor() as cur:
            await cur.execute(NEAREST_SQL, params)
            rows = await cur.fetchall()
        return [
            ChunkHit(row[0], row[1], row[2], row[3], float(row[4]), float(row[4]),
                     dict(zip(TRAIL_COLUMNS, row[5:], strict=True)))
            for row in rows
        ]  # fmt: skip

    async def count(self) -> int:
        async with self._pool.connection() as conn, conn.cursor() as cur:
            await cur.execute("SELECT count(*) FROM trail_chunks")
            row = await cur.fetchone()
        return int(row[0]) if row else 0

    async def close(self) -> None:
        await self._pool.close()
