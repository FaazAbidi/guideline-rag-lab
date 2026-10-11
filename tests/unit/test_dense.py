from pathlib import Path

import pytest

from grl.retrieval.base import Hit
from grl.retrieval.bm25 import Bm25Config, Bm25Retriever
from grl.retrieval.dense import DenseConfig, DenseRetriever
from grl.retrieval.hybrid import HybridConfig, HybridRetriever, reciprocal_rank_fusion
from tests.support.embeddings import FakeEmbedder
from tests.unit.test_bm25 import CHUNKS


def test_dense_retriever_ranks_similar_chunk_first():
    retriever = DenseRetriever.build(CHUNKS, DenseConfig(), FakeEmbedder())
    hits = retriever.search("Chemotherapie Pankreaskarzinome", 2)
    assert hits[0].chunk_id == "c2"
    assert [h.rank for h in hits] == [1, 2]
    assert hits[0].score >= hits[1].score


def test_dense_top_k_is_clamped():
    assert len(DenseRetriever.build(CHUNKS, DenseConfig(), FakeEmbedder()).search("EKG", 50)) == 3


def test_dense_index_round_trips(tmp_path: Path):
    embedder = FakeEmbedder()
    retriever = DenseRetriever.build(CHUNKS, DenseConfig(), embedder)
    retriever.save(tmp_path)
    loaded = DenseRetriever.load(tmp_path, [c.id for c in CHUNKS], embedder)
    assert loaded.search("Schmerzen", 3) == retriever.search("Schmerzen", 3)
    assert embedder.passage_calls == 1


def test_dense_load_rejects_mismatched_chunks(tmp_path: Path):
    DenseRetriever.build(CHUNKS, DenseConfig(), FakeEmbedder()).save(tmp_path)
    with pytest.raises(ValueError):
        DenseRetriever.load(tmp_path, ["only-one"], FakeEmbedder())


def test_default_dense_config_uses_e5_prefixes():
    config = DenseConfig()
    assert config.model == "intfloat/multilingual-e5-large"
    assert (config.query_prefix, config.passage_prefix) == ("query: ", "passage: ")


def hits(*ids: str) -> list[Hit]:
    return [Hit(chunk_id=i, rank=r, score=1.0) for r, i in enumerate(ids, start=1)]


def test_rrf_rewards_chunks_ranked_high_in_both_lists():
    fused = reciprocal_rank_fusion([hits("a", "b", "c"), hits("b", "a", "d")], k=60, top_k=3)
    assert [h.chunk_id for h in fused][:2] in (["a", "b"], ["b", "a"])
    assert fused[2].chunk_id in {"c", "d"}
    assert [h.rank for h in fused] == [1, 2, 3]
    assert fused[0].score == pytest.approx(1 / 61 + 1 / 62)


def test_rrf_includes_chunks_found_by_one_retriever_only():
    fused = reciprocal_rank_fusion([hits("a"), []], k=60, top_k=5)
    assert [h.chunk_id for h in fused] == ["a"]


def test_hybrid_fuses_bm25_and_dense_results():
    bm25 = Bm25Retriever.build(CHUNKS, Bm25Config())
    dense = DenseRetriever.build(CHUNKS, DenseConfig(), FakeEmbedder())
    fused = HybridRetriever([bm25, dense], HybridConfig()).search(
        "Chemotherapie Pankreaskarzinom", 2
    )
    assert fused[0].chunk_id == "c2"
    assert len(fused) == 2
