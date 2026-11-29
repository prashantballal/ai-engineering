# trailmate-ingest (Phase 2)

Turns `data/phase-2/trails/*.md` into searchable chunks: parse → chunk → embed (through `trailmate-embedder`) → load.

```
trail .md ──parse──▶ Trail(name, tagline, sections, facts)
          ──chunk──▶ one Chunk per "## section", text prefixed "<Trail> — <Section>: "
          ──embed──▶ POST /embed (input_type=document, batches of 32)
          ──load───▶ Postgres + pgvector  (--target postgres)
                     or data/index/chunks.jsonl + trails.json  (--target jsonl, no database needed)
```

## Chunking decisions (see [RETRIEVAL_NOTES.md](../docs/phase-2/RETRIEVAL_NOTES.md))

- **One chunk per `##` section.** The trail files are short and cleanly sectioned, so the sections already *are* the units of meaning. No overlap is needed. A sentence split applies only above 1,500 characters, which no current file reaches.
- **Every chunk names its trail and section.** Without that, "Dogs are welcome on a leash" matches every dog question equally, whatever the trail.
- **The tagline goes into Overview.**
- **The Details table is rewritten as words.** "Distance: 2.1 km" becomes "short", "Elevation gain: 15 m" becomes "flat", plus "dog-friendly". A query says "short and flat", not "2.1 km". The raw numbers still go to the `trails` table for display.

16 trails produce 51 chunks.

## Run

```bash
cd trailmate-ingest
uv run trailmate-ingest --dry-run                    # parse + chunk only, print a summary
uv run trailmate-ingest --target jsonl               # needs the embedder on :8001 → data/index/
DATABASE_URL=postgresql://trailmate:${POSTGRES_PASSWORD}@127.0.0.1:5433/trailmate \
  uv run trailmate-ingest --target postgres          # needs infra/docker-compose.yml up
```

Re-running is safe: trails are upserted, and each trail's chunks are deleted and re-inserted in one transaction.

## Test

```bash
uv run pytest -q && uv run ruff check . && uv run mypy src
```
