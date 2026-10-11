from collections import Counter
from pathlib import Path

import pytest

from grl.datasets.models import Item, McqFormat
from grl.datasets.store import DatasetStore
from grl.errors import ConflictError, InvalidInputError, NotFoundError
from grl.workspace import Workspace


def items(count: int, types: tuple[str, ...] = ("knowledge", "case")) -> list[Item]:
    return [
        Item(
            id=f"q{i:03d}",
            question="?",
            formats={"mcq4": McqFormat(options={"A": "a", "B": "b"}, answer="A")},
            metadata={"question_type": types[i % len(types)]},
        )
        for i in range(count)
    ]


@pytest.fixture
def store(tmp_path: Path) -> DatasetStore:
    return DatasetStore(Workspace.init(tmp_path / "ws"))


def test_save_and_read_back(store: DatasetStore):
    info = store.save("d", items(3), source_format="jsonl", trainable=False, sources={})
    assert info.item_count == 3
    assert [i.id for i in store.items("d")] == ["q000", "q001", "q002"]
    assert store.item("d", "q001").id == "q001"
    assert [d.name for d in store.all()] == ["d"]


def test_saving_existing_dataset_requires_replace(store: DatasetStore):
    store.save("d", items(2), source_format="jsonl", trainable=False, sources={})
    with pytest.raises(ConflictError):
        store.save("d", items(3), source_format="jsonl", trainable=False, sources={})
    assert (
        store.save(
            "d", items(3), source_format="jsonl", trainable=False, sources={}, replace=True
        ).item_count
        == 3
    )


def test_unknown_dataset_and_item(store: DatasetStore):
    with pytest.raises(NotFoundError):
        store.get("nope")
    store.save("d", items(1), source_format="jsonl", trainable=False, sources={})
    with pytest.raises(NotFoundError):
        store.item("d", "missing")


def test_split_is_reproducible_and_stratified(store: DatasetStore):
    store.save("d", items(40), source_format="jsonl", trainable=False, sources={})
    first = store.split("d", dev_fraction=0.25, seed=7, stratify_by="question_type")
    assert first.counts == {"dev": 10, "test": 30}
    dev = [i for i in store.items("d", split="dev")]
    assert Counter(i.metadata["question_type"] for i in dev) == {"knowledge": 5, "case": 5}
    again = store.split("d", dev_fraction=0.25, seed=7, stratify_by="question_type")
    assert again.assignments == first.assignments
    other = store.split("d", dev_fraction=0.25, seed=8, stratify_by="question_type")
    assert other.assignments != first.assignments


def test_items_by_split_requires_split(store: DatasetStore):
    store.save("d", items(4), source_format="jsonl", trainable=False, sources={})
    with pytest.raises(InvalidInputError, match="split"):
        store.items("d", split="test")


def test_invalid_dev_fraction(store: DatasetStore):
    store.save("d", items(4), source_format="jsonl", trainable=False, sources={})
    with pytest.raises(InvalidInputError):
        store.split("d", dev_fraction=1.0, seed=1)
