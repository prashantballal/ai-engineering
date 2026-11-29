-- TrailMate Phase 2 schema: one row per trail, one row per embedded chunk.
-- Shared by trailmate-ingest (writes), trailmate-search (Python, reads) and
-- trailmate-search-java (reads). Safe to run more than once.

CREATE EXTENSION IF NOT EXISTS vector;

-- The facts from each trail's "Details" section, so answers can quote them exactly.
CREATE TABLE IF NOT EXISTS trails (
    trail_id          TEXT PRIMARY KEY,          -- the file name without .md, e.g. cascade-falls-loop
    name              TEXT NOT NULL,             -- "Cascade Falls Loop"
    tagline           TEXT NOT NULL DEFAULT '',  -- the italic line under the title
    difficulty        TEXT,
    distance_km       REAL,
    elevation_gain_m  REAL,
    best_for          TEXT,
    dogs_allowed      TEXT
);

-- One row per "## Section" of a trail. `embedded_text` is exactly what was embedded:
-- the section text prefixed with "<trail name> — <section>: ".
CREATE TABLE IF NOT EXISTS trail_chunks (
    id             BIGSERIAL PRIMARY KEY,
    trail_id       TEXT NOT NULL REFERENCES trails (trail_id) ON DELETE CASCADE,
    section        TEXT NOT NULL,
    position       INTEGER NOT NULL,             -- order of the section in its document
    content        TEXT NOT NULL,                -- the section text as written
    embedded_text  TEXT NOT NULL,
    embedding      vector(384) NOT NULL,         -- all-MiniLM-L6-v2 vectors have 384 dimensions
    UNIQUE (trail_id, section)
);

-- Approximate nearest-neighbour index for cosine distance (the <=> operator).
-- At ~50 rows an exact scan is just as fast; the index is here to learn the pattern.
CREATE INDEX IF NOT EXISTS trail_chunks_embedding_hnsw
    ON trail_chunks USING hnsw (embedding vector_cosine_ops);
