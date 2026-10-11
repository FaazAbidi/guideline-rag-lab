from __future__ import annotations

from pathlib import Path
from typing import Literal

import bm25s
from pydantic import BaseModel, ConfigDict

from grl.chunking import Chunk
from grl.retrieval.analysis import GermanAnalyzer
from grl.retrieval.base import Hit


class Bm25Config(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: Literal["bm25"] = "bm25"
    k1: float = 1.5
    b: float = 0.75
    stemming: bool = True
    stopwords: bool = True


class Bm25Retriever:
    def __init__(self, model: bm25s.BM25, chunk_ids: list[str], config: Bm25Config):
        self._model = model
        self._chunk_ids = chunk_ids
        self._analyzer = GermanAnalyzer(stemming=config.stemming, stopwords=config.stopwords)

    @classmethod
    def build(cls, chunks: list[Chunk], config: Bm25Config) -> Bm25Retriever:
        analyzer = GermanAnalyzer(stemming=config.stemming, stopwords=config.stopwords)
        model = bm25s.BM25(k1=config.k1, b=config.b)
        model.index([analyzer.analyze(chunk.text) for chunk in chunks], show_progress=False)
        return cls(model, [chunk.id for chunk in chunks], config)

    @classmethod
    def load(cls, directory: Path, chunk_ids: list[str], config: Bm25Config) -> Bm25Retriever:
        return cls(bm25s.BM25.load(str(directory)), chunk_ids, config)

    def save(self, directory: Path) -> None:
        self._model.save(str(directory))

    def search(self, query: str, top_k: int) -> list[Hit]:
        terms = [t for t in self._analyzer.analyze(query) if t in self._model.vocab_dict]
        if not terms or not self._chunk_ids:
            return []
        k = min(top_k, len(self._chunk_ids))
        documents, scores = self._model.retrieve([terms], k=k, show_progress=False)
        ranked = [(int(d), float(s)) for d, s in zip(documents[0], scores[0], strict=True) if s > 0]
        return [
            Hit(chunk_id=self._chunk_ids[document], rank=rank, score=score)
            for rank, (document, score) in enumerate(ranked, start=1)
        ]
