from pydantic import BaseModel, ConfigDict, Field

from grl.datasets.models import Item
from grl.datasets.store import DatasetStore
from grl.errors import InvalidInputError
from grl.experiments.config import Condition, ExperimentConfig
from grl.hashing import stable_hash
from grl.indexes import IndexStore
from grl.models.registry import ModelRegistry, ModelSpec
from grl.pipeline.prompts import PromptLibrary
from grl.workspace import Workspace


class Filters(BaseModel):
    models: list[str] | None = None
    conditions: list[str] | None = None
    items: list[str] | None = None
    limit: int | None = Field(default=None, ge=1)


class TrialSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str
    dataset: str
    model: ModelSpec
    condition_name: str
    condition: Condition
    index_id: str | None
    prompt_hash: str
    item: Item


class Plan(BaseModel):
    config: ExperimentConfig
    index_id: str | None
    trials: list[TrialSpec]


class Planner:
    def __init__(self, workspace: Workspace):
        self._workspace = workspace
        self._models = ModelRegistry(workspace)
        self._datasets = DatasetStore(workspace)
        self._indexes = IndexStore(workspace)
        self._prompts = PromptLibrary()

    def _models_for(self, config: ExperimentConfig, filters: Filters) -> list[ModelSpec]:
        models = self._models.select(config.models)
        if filters.models is not None:
            _require_known("models", filters.models, [m.name for m in models])
            models = [m for m in models if m.name in filters.models]
        cloud = [m.name for m in models if m.locality == "cloud"]
        if cloud and not (config.allow_cloud and self._workspace.settings.allow_cloud):
            raise InvalidInputError(
                f"{', '.join(cloud)} run in the cloud; set allow_cloud: true in both grl.yaml "
                "and the experiment"
            )
        return models

    def _items_for(self, config: ExperimentConfig, filters: Filters) -> list[Item]:
        items = self._datasets.items(
            config.dataset, None if config.split == "all" else config.split
        )
        if filters.items is not None:
            _require_known("items", filters.items, [i.id for i in items])
            items = [i for i in items if i.id in filters.items]
        return items

    def plan(self, config: ExperimentConfig, filters: Filters | None = None) -> Plan:
        filters = filters or Filters()
        conditions = config.conditions
        if filters.conditions is not None:
            _require_known("conditions", filters.conditions, list(conditions))
            conditions = {n: c for n, c in conditions.items() if n in filters.conditions}
        index_id = self._indexes.get(config.index).id if config.index else None
        models = self._models_for(config, filters)
        items = self._items_for(config, filters)
        for name, condition in conditions.items():
            missing = [i.id for i in items if condition.format not in i.formats]
            if missing:
                raise InvalidInputError(
                    f"Condition {name} uses format '{condition.format}', missing on items {missing[:5]}"
                )
        prompt_hashes = {c.prompt: self._prompts.get(c.prompt).hash for c in conditions.values()}
        trials = [
            build_trial(
                config.dataset,
                model,
                name,
                condition,
                index_id,
                prompt_hashes[condition.prompt],
                item,
            )
            for model in models
            for name, condition in conditions.items()
            for item in items
        ]
        return Plan(config=config, index_id=index_id, trials=trials[: filters.limit])


def _require_known(kind: str, requested: list[str], available: list[str]) -> None:
    unknown = sorted(set(requested) - set(available))
    if unknown:
        raise InvalidInputError(f"Unknown {kind}: {', '.join(unknown)}")


def build_trial(
    dataset: str,
    model: ModelSpec,
    condition_name: str,
    condition: Condition,
    index_id: str | None,
    prompt_hash: str,
    item: Item,
) -> TrialSpec:
    retrieves = condition.retriever != "none"
    identity = {
        "model": model.fingerprint,
        "retriever": condition.retriever,
        "top_k": condition.top_k if retrieves else None,
        "index": index_id if retrieves else None,
        "format": condition.format,
        "prompt": prompt_hash,
        "dataset": dataset,
        "item": item.id,
        "item_content": stable_hash(item.model_dump()),
    }
    return TrialSpec(
        key=stable_hash(identity, length=24),
        dataset=dataset,
        model=model,
        condition_name=condition_name,
        condition=condition,
        index_id=index_id if retrieves else None,
        prompt_hash=prompt_hash,
        item=item,
    )
