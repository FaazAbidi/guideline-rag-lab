from pathlib import Path

from grl.chunking import Chunk
from grl.retrieval.bm25 import Bm25Config, Bm25Retriever


def chunk(chunk_id: str, text: str) -> Chunk:
    return Chunk(
        id=chunk_id,
        guideline_key="g@1",
        ordinal=0,
        text=text,
        start=0,
        end=len(text),
        page_start=1,
        page_end=1,
        section=None,
    )


CHUNKS = [
    chunk("c1", "Bei Brustschmerz soll ein EKG geschrieben werden."),
    chunk("c2", "Die Therapie der Pankreaskarzinome umfasst Chemotherapie."),
    chunk("c3", "Schmerzen nach Operationen werden mit Analgetika behandelt."),
]


def test_most_relevant_chunk_ranks_first():
    hits = Bm25Retriever.build(CHUNKS, Bm25Config()).search(
        "Chemotherapie beim Pankreaskarzinom", 2
    )
    assert hits[0].chunk_id == "c2"
    assert [h.rank for h in hits] == list(range(1, len(hits) + 1))


def test_stemming_matches_inflected_forms():
    hits = Bm25Retriever.build(CHUNKS, Bm25Config()).search("Schmerz Operation", 1)
    assert [h.chunk_id for h in hits] == ["c3"]


def test_results_exclude_chunks_without_matching_terms():
    hits = Bm25Retriever.build(CHUNKS, Bm25Config()).search("EKG", 3)
    assert [h.chunk_id for h in hits] == ["c1"]


def test_query_without_known_terms_returns_nothing():
    assert Bm25Retriever.build(CHUNKS, Bm25Config()).search("Glutarazidurie", 3) == []


def test_top_k_larger_than_corpus_is_clamped():
    hits = Bm25Retriever.build(CHUNKS, Bm25Config()).search("werden", 50)
    assert {h.chunk_id for h in hits} <= {"c1", "c3"}


def test_saved_index_returns_same_results(tmp_path: Path):
    retriever = Bm25Retriever.build(CHUNKS, Bm25Config())
    retriever.save(tmp_path)
    loaded = Bm25Retriever.load(tmp_path, [c.id for c in CHUNKS], Bm25Config())
    query = "Therapie Schmerzen"
    assert loaded.search(query, 3) == retriever.search(query, 3)
