from datetime import UTC, datetime
from pathlib import Path

from grl.datasets.models import DatasetInfo, Item, Splits
from grl.errors import ConflictError, InvalidInputError, NotFoundError
from grl.hashing import stable_hash
from grl.storage import read_jsonl, read_model, write_jsonl, write_model
from grl.workspace import Workspace

_INFO = "dataset.json"
_ITEMS = "items.jsonl"
_SPLITS = "splits.json"


class DatasetStore:
    def __init__(self, workspace: Workspace):
        self._root = workspace.root / "datasets"

    def directory(self, name: str) -> Path:
        return self._root / name

    def save(
        self,
        name: str,
        items: list[Item],
        source_format: str,
        trainable: bool,
        sources: dict[str, str],
        replace: bool = False,
    ) -> DatasetInfo:
        directory = self.directory(name)
        if (directory / _INFO).is_file() and not replace:
            raise ConflictError(f"Dataset '{name}' exists; pass replace to overwrite it")
        info = DatasetInfo(
            name=name,
            source_format=source_format,
            trainable=trainable,
            item_count=len(items),
            sources=sources,
            created_at=datetime.now(UTC),
        )
        (directory / _SPLITS).unlink(missing_ok=True)
        write_jsonl(directory / _ITEMS, items)
        write_model(directory / _INFO, info)
        return info

    def get(self, name: str) -> DatasetInfo:
        path = self.directory(name) / _INFO
        if not path.is_file():
            raise NotFoundError(f"Unknown dataset '{name}'")
        return read_model(path, DatasetInfo)

    def all(self) -> list[DatasetInfo]:
        return [read_model(path, DatasetInfo) for path in sorted(self._root.glob(f"*/{_INFO}"))]

    def items(self, name: str, split: str | None = None) -> list[Item]:
        self.get(name)
        items = list(read_jsonl(self.directory(name) / _ITEMS, Item))
        if split is None:
            return items
        assignments = self.splits(name).assignments
        return [item for item in items if assignments[item.id] == split]

    def item(self, name: str, item_id: str) -> Item:
        found = next((item for item in self.items(name) if item.id == item_id), None)
        if found is None:
            raise NotFoundError(f"Dataset '{name}' has no item '{item_id}'")
        return found

    def splits(self, name: str) -> Splits:
        path = self.directory(name) / _SPLITS
        if not path.is_file():
            raise InvalidInputError(f"Dataset '{name}' has no split yet; run 'grl dataset split'")
        return read_model(path, Splits)

    def split(
        self, name: str, dev_fraction: float, seed: int, stratify_by: str | None = None
    ) -> Splits:
        if not 0 < dev_fraction < 1:
            raise InvalidInputError(f"dev fraction must be between 0 and 1; got {dev_fraction}")
        groups: dict[str, list[str]] = {}
        for item in self.items(name):
            key = str(item.metadata.get(stratify_by)) if stratify_by else ""
            groups.setdefault(key, []).append(item.id)
        assignments: dict[str, str] = {}
        for ids in groups.values():
            ordered = sorted(ids, key=lambda item_id: stable_hash([seed, item_id]))
            dev_count = round(len(ordered) * dev_fraction)
            assignments.update({item_id: "dev" for item_id in ordered[:dev_count]})
            assignments.update({item_id: "test" for item_id in ordered[dev_count:]})
        splits = Splits(
            dev_fraction=dev_fraction, seed=seed, stratify_by=stratify_by, assignments=assignments
        )
        write_model(self.directory(name) / _SPLITS, splits)
        return splits
