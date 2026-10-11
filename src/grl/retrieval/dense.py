from __future__ import annotations

from pathlib import Path
from typing import Literal, Protocol

import numpy as np
from pydantic import BaseModel, ConfigDict

from grl.chunking import Chunk
from grl.retrieval.base import Hit

_VECTORS = "vectors.npy"


class DenseConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: Literal["dense"] = "dense"
    model: str = "intfloat/multilingual-e5-large"
    revision: str | None = None
    query_prefix: str = "query: "
    passage_prefix: str = "passage: "


class Embedder(Protocol):
    def embed_queries(self, texts: list[str]) -> np.ndarray: ...

    def embed_passages(self, texts: list[str]) -> np.ndarray: ...


class DenseRetriever:
    def __init__(self, vectors: np.ndarray, chunk_ids: list[str], embedder: Embedder):
        if len(vectors) != len(chunk_ids):
            raise ValueError(f"{len(vectors)} vectors for {len(chunk_ids)} chunks")
        self._vectors = vectors
        self._chunk_ids = chunk_ids
        self._embedder = embedder

    @classmethod
    def build(cls, chunks: list[Chunk], config: DenseConfig, embedder: Embedder) -> DenseRetriever:
        vectors = embedder.embed_passages([chunk.text for chunk in chunks])
        return cls(np.asarray(vectors, dtype=np.float32), [chunk.id for chunk in chunks], embedder)

    @classmethod
    def load(cls, directory: Path, chunk_ids: list[str], embedder: Embedder) -> DenseRetriever:
        return cls(np.load(directory / _VECTORS), chunk_ids, embedder)

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        np.save(directory / _VECTORS, self._vectors)

    def search(self, query: str, top_k: int) -> list[Hit]:
        if not self._chunk_ids:
            return []
        scores = self._vectors @ self._embedder.embed_queries([query])[0]
        k = min(top_k, len(self._chunk_ids))
        best = np.argpartition(-scores, k - 1)[:k]
        ordered = best[np.argsort(-scores[best], kind="stable")]
        return [
            Hit(chunk_id=self._chunk_ids[i], rank=rank, score=float(scores[i]))
            for rank, i in enumerate(ordered, start=1)
        ]
