from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from grl.retrieval.base import Hit, Retriever
from grl.retrieval.bm25 import Bm25Config
from grl.retrieval.dense import DenseConfig


class HybridConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: Literal["hybrid"] = "hybrid"
    bm25: Bm25Config = Bm25Config()
    dense: DenseConfig = DenseConfig()
    rrf_k: int = Field(default=60, ge=1)
    candidates: int = Field(default=50, ge=1)


def reciprocal_rank_fusion(rankings: list[list[Hit]], k: int, top_k: int) -> list[Hit]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for hit in ranking:
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1 / (k + hit.rank)
    ordered = sorted(scores.items(), key=lambda entry: -entry[1])[:top_k]
    return [Hit(chunk_id=c, rank=rank, score=s) for rank, (c, s) in enumerate(ordered, start=1)]


class HybridRetriever:
    def __init__(self, retrievers: list[Retriever], config: HybridConfig):
        self._retrievers = retrievers
        self._config = config

    def search(self, query: str, top_k: int) -> list[Hit]:
        rankings = [r.search(query, self._config.candidates) for r in self._retrievers]
        return reciprocal_rank_fusion(rankings, self._config.rrf_k, top_k)
