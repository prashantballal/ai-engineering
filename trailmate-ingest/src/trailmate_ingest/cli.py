"""`trailmate-ingest`: parse, chunk, embed and load the trail dataset.

uv run trailmate-ingest --dry-run                       # show the chunks, embed nothing
uv run trailmate-ingest --target jsonl                  # ../data/index (in-memory search)
uv run trailmate-ingest --target postgres               # DATABASE_URL (pgvector search)
"""

import argparse
import os
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from trailmate_ingest.chunking import chunk_trail
from trailmate_ingest.embedding import EmbedderClient
from trailmate_ingest.load import load_postgres, write_jsonl
from trailmate_ingest.parse import parse_folder

ROOT = Path(__file__).resolve().parents[3]  # ai-engineering/


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load the trail dataset for search.")
    parser.add_argument("--data", type=Path, default=ROOT / "data/phase-2/trails")
    parser.add_argument("--target", choices=["jsonl", "postgres"], default="jsonl")
    parser.add_argument("--out", type=Path, default=ROOT / "data/index")
    parser.add_argument(
        "--embedder-url", default=os.environ.get("EMBEDDER_URL", "http://127.0.0.1:8001")
    )
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    parser.add_argument("--dry-run", action="store_true", help="print the chunks and stop")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    trails = parse_folder(args.data)
    chunks = [chunk for trail in trails for chunk in chunk_trail(trail)]
    print(f"{len(trails)} trails -> {len(chunks)} chunks")
    if args.dry_run:
        for chunk in chunks:
            print(f"  {chunk.trail_id:<24} {chunk.section:<16} {len(chunk.content):>4} chars")
        return 0
    if args.target == "postgres" and not args.database_url:
        print("Set DATABASE_URL (or pass --database-url) to load into Postgres.", file=sys.stderr)
        return 1

    started = time.perf_counter()
    vectors = EmbedderClient(args.embedder_url).embed([c.embedded_text for c in chunks])
    print(f"embedded {len(vectors)} chunks in {time.perf_counter() - started:.1f}s")
    if args.target == "postgres":
        load_postgres(args.database_url, trails, chunks, vectors)
        print("loaded into Postgres")
    else:
        write_jsonl(args.out, trails, chunks, vectors)
        print(f"wrote {args.out / 'chunks.jsonl'} and {args.out / 'trails.json'}")
    return 0
