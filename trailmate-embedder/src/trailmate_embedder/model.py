"""The embedding model, behind a tiny interface so tests can swap in a fake."""

from typing import Protocol


class Embedder(Protocol):
    model_name: str
    dimensions: int

    def embed(self, texts: list[str]) -> list[list[float]]:
        """One vector per text, each of length `dimensions`, normalized to length 1."""
        ...


class SentenceTransformerEmbedder:
    """A sentence-transformers model, loaded once and kept in memory.

    Vectors are L2-normalized, so cosine similarity is just the dot product, and the
    search services can use pgvector's cosine distance directly.
    """

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer  # slow import: only when used

        self._model = SentenceTransformer(model_name)
        self.model_name = model_name
        dimensions = self._model.get_sentence_embedding_dimension()
        if dimensions is None:
            raise ValueError(f"{model_name} does not report an embedding size")
        self.dimensions = dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, batch_size=32, normalize_embeddings=True)
        return [[float(x) for x in vector] for vector in vectors]


class Reranker(Protocol):
    model_name: str

    def score(self, query: str, documents: list[str]) -> list[float]:
        """One relevance score per document: higher is better (not bounded to 0..1)."""
        ...


class CrossEncoderReranker:
    """A sentence-transformers cross-encoder, loaded once and kept in memory."""

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import CrossEncoder

        self._model = CrossEncoder(model_name)
        self.model_name = model_name

    def score(self, query: str, documents: list[str]) -> list[float]:
        scores = self._model.predict([(query, document) for document in documents])
        return [float(x) for x in scores]
