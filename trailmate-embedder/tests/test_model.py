"""The real model. Downloads ~90 MB the first time: run with RUN_MODEL_TESTS=1."""

import math
import os

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_MODEL_TESTS") != "1", reason="set RUN_MODEL_TESTS=1 to load the model"
)


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))  # vectors are already unit length


def test_real_vectors_capture_meaning() -> None:
    from trailmate_embedder.model import SentenceTransformerEmbedder

    model = SentenceTransformerEmbedder("sentence-transformers/all-MiniLM-L6-v2")
    lake, pond, summit = model.embed(
        ["an easy walk around a lake", "a gentle stroll by a pond", "a steep rocky summit scramble"]
    )

    assert model.dimensions == 384 and len(lake) == 384
    assert math.isclose(sum(x * x for x in lake), 1.0, rel_tol=1e-4)
    assert cosine(lake, pond) > cosine(lake, summit)  # similar meaning, closer vectors


def test_reranker_reads_query_and_passage_together() -> None:
    from trailmate_embedder.model import CrossEncoderReranker

    reranker = CrossEncoderReranker("cross-encoder/ms-marco-MiniLM-L-6-v2")
    quiet, busy = reranker.score(
        "a waterfall hike without the crowds",
        ["Waterfall views without the crowds", "The waterfall platform gets crowded"],
    )

    assert quiet > busy
