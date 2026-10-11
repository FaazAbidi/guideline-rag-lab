from pathlib import Path

import pytest

from grl.chunking import TokenChunkerConfig
from grl.errors import InvalidInputError, NotFoundError
from grl.indexes import BuildStatus, IndexSpec, IndexStore
from grl.retrieval.bm25 import Bm25Config
from grl.retrieval.dense import DenseConfig
from grl.retrieval.hybrid import HybridConfig
from tests.support.embeddings import FakeEmbedder
from tests.support.workspaces import populated_workspace


def spec(size: int = 8, overlap: int = 2) -> IndexSpec:
    return IndexSpec(
        corpus="test",
        chunker=TokenChunkerConfig(size=size, overlap=overlap, tokenizer="words"),
        retriever=Bm25Config(),
    )


@pytest.fixture
def store(tmp_path: Path) -> IndexStore:
    return IndexStore(populated_workspace(tmp_path))


def test_build_creates_index_with_chunks_from_every_guideline(store: IndexStore):
    result = store.build(spec())
    assert result.status == BuildStatus.BUILT
    record = result.index
    chunks = store.chunks(record.id)
    assert record.chunk_count == len(chunks)
    assert {c.guideline_key for c in chunks} == {"brustschmerz@1", "pankreas@1"}
    assert record.guideline_keys == ["brustschmerz@1", "pankreas@1"]


def test_building_same_spec_again_reuses_index(store: IndexStore):
    first = store.build(spec())
    second = store.build(spec())
    assert second.status == BuildStatus.EXISTS
    assert second.index.id == first.index.id


def test_different_spec_gets_different_id(store: IndexStore):
    assert store.build(spec(8, 2)).index.id != store.build(spec(6, 1)).index.id


def test_search_returns_hits_with_chunks(store: IndexStore):
    index_id = store.build(spec()).index.id
    results = store.search(index_id, "Chemotherapie Pankreaskarzinom", 3)
    assert results[0].chunk.guideline_key == "pankreas@1"
    assert results[0].hit.rank == 1


def test_get_accepts_unique_id_prefix(store: IndexStore):
    index_id = store.build(spec()).index.id
    assert store.get(index_id[:6]).id == index_id


def test_ambiguous_or_unknown_ids_are_rejected(store: IndexStore):
    first = store.build(spec(8, 2)).index.id
    store.build(spec(6, 1))
    with pytest.raises(NotFoundError):
        store.get("zzzz")
    with pytest.raises(InvalidInputError):
        store.get("")
    with pytest.raises(InvalidInputError):
        store.get("*")
    assert store.get(first).id == first


def test_all_lists_built_indexes(store: IndexStore):
    store.build(spec(8, 2))
    store.build(spec(6, 1))
    assert len(store.all()) == 2


def test_building_for_unknown_corpus_fails(store: IndexStore):
    with pytest.raises(NotFoundError):
        store.build(spec().model_copy(update={"corpus": "missing"}))


def test_ambiguous_prefix_is_rejected(tmp_path: Path):
    workspace = populated_workspace(tmp_path)
    for name in ("abc1", "abc2"):
        (workspace.indexes_dir / name).mkdir()
        (workspace.indexes_dir / name / "index.json").write_text("{}")
    with pytest.raises(InvalidInputError, match="ambiguous"):
        IndexStore(workspace).resolve("abc")


def test_plan_reports_id_and_existence_without_building(store: IndexStore):
    planned = store.plan(spec())
    assert planned.exists is False
    assert store.all() == []
    built = store.build(spec())
    assert built.index.id == planned.index_id
    assert store.plan(spec()).exists is True


def test_plan_validates_chunker(store: IndexStore):
    with pytest.raises(InvalidInputError):
        store.plan(spec(4, 4))


def test_opened_index_searches_repeatedly_without_reloading(store: IndexStore):
    index_id = store.build(spec()).index.id
    opened = store.open(index_id)
    assert opened.record.id == index_id
    first = opened.search("Chemotherapie", 2)
    assert first == opened.search("Chemotherapie", 2)
    assert first[0].chunk.guideline_key == "pankreas@1"
    assert opened.chunk(first[0].chunk.id) == first[0].chunk


@pytest.fixture
def embedding_store(tmp_path: Path) -> tuple[IndexStore, FakeEmbedder]:
    embedder = FakeEmbedder()
    return IndexStore(
        populated_workspace(tmp_path), embedder_factory=lambda config: embedder
    ), embedder


@pytest.mark.parametrize("retriever", [DenseConfig(), HybridConfig()])
def test_embedding_indexes_build_open_and_search(embedding_store, retriever):
    store, _ = embedding_store
    record = store.build(spec().model_copy(update={"retriever": retriever})).index
    assert record.spec.retriever.name == retriever.name
    results = store.open(record.id).search("Chemotherapie Pankreaskarzinom", 2)
    assert results[0].chunk.guideline_key == "pankreas@1"


def test_retriever_type_is_part_of_index_identity(embedding_store):
    store, _ = embedding_store
    bm25 = store.build(spec()).index.id
    dense = store.build(spec().model_copy(update={"retriever": DenseConfig()})).index.id
    assert bm25 != dense


def test_bm25_index_ids_are_unchanged_by_retriever_union(store: IndexStore):
    assert (
        store.plan(spec()).index_id
        == store.plan(IndexSpec.model_validate(spec().model_dump())).index_id
    )
