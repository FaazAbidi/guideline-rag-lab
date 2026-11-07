from pydantic import BaseModel, ConfigDict, Field

from grl.chunking import Chunk
from grl.datasets.evidence import EvidenceMapper, EvidenceSpan
from grl.datasets.models import Item
from grl.datasets.store import DatasetStore
from grl.errors import InvalidInputError
from grl.experiments.config import Condition, ExperimentConfig, HistoryConfig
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
    oracle_chunk_ids: list[str] | None
    prompt_hash: str
    item: Item
    history: list[Item] = Field(default_factory=list)


class Plan(BaseModel):
    config: ExperimentConfig
    index_ids: dict[str, str]
    trials: list[TrialSpec]
    skipped: dict[str, list[str]]


def oracle_chunks(spans: list[EvidenceSpan], chunks: list[Chunk]) -> list[str]:
    return [
        chunk.id
        for chunk in chunks
        if any(
            chunk.guideline_key == span.guideline_key
            and chunk.start < span.end
            and chunk.end > span.start
            for span in spans
        )
    ]


OPEN_FORMAT = "open"
CAPTURE_VERSION = 2


def history_items(item: Item, pool: list[Item], config: HistoryConfig, format: str) -> list[Item]:
    candidates = [
        other
        for other in pool
        if other.id != item.id
        and (format == OPEN_FORMAT or format in other.formats)
        and (config.source == "any" or other.guideline_key == item.guideline_key)
    ]
    candidates.sort(key=lambda other: stable_hash([item.id, other.id]))
    return candidates[: config.turns]


class Planner:
    def __init__(self, workspace: Workspace):
        self._workspace = workspace
        self._models = ModelRegistry(workspace)
        self._datasets = DatasetStore(workspace)
        self._indexes = IndexStore(workspace)
        self._evidence = EvidenceMapper(workspace)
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

    def _oracle_contexts(self, dataset: str, index_id: str) -> dict[str, list[str]]:
        record = self._indexes.get(index_id)
        spans: dict[str, list[EvidenceSpan]] = {}
        for span in self._evidence.load(dataset, record.spec.corpus).spans:
            spans.setdefault(span.item_id, []).append(span)
        chunks = self._indexes.chunks(index_id)
        return {item_id: oracle_chunks(item_spans, chunks) for item_id, item_spans in spans.items()}

    def plan(self, config: ExperimentConfig, filters: Filters | None = None) -> Plan:
        filters = filters or Filters()
        conditions = config.conditions
        if filters.conditions is not None:
            _require_known("conditions", filters.conditions, list(conditions))
            conditions = {n: c for n, c in conditions.items() if n in filters.conditions}
        used = {c.index for c in conditions.values() if c.index is not None}
        index_ids = {name: self._indexes.get(config.indexes[name]).id for name in sorted(used)}
        models = self._models_for(config, filters)
        items = self._items_for(config, filters)
        for name, condition in conditions.items():
            kind = self._prompts.get(condition.prompt).kind
            if (condition.format == OPEN_FORMAT) != (kind == "open"):
                raise InvalidInputError(
                    f"Condition {name} pairs format '{condition.format}' with {kind} prompt "
                    f"'{condition.prompt}'; open format needs an open prompt and vice versa"
                )
            if condition.format == OPEN_FORMAT:
                if any(m.name == "abstention" for m in condition.mitigations):
                    raise InvalidInputError(
                        f"Condition {name}: abstention needs a multiple-choice format"
                    )
                continue
            missing = [i.id for i in items if condition.format not in i.formats]
            if missing:
                raise InvalidInputError(
                    f"Condition {name} uses format '{condition.format}', missing on items {missing[:5]}"
                )
            if any(m.name == "abstention" for m in condition.mitigations):
                lacking = [i.id for i in items if i.format(condition.format).abstain_label is None]
                if lacking:
                    raise InvalidInputError(
                        f"Condition {name} uses abstention, but format '{condition.format}' has no "
                        f"abstain option on items {lacking[:5]}; use a format such as mcq6"
                    )
        oracle = {
            c.index: self._oracle_contexts(config.dataset, index_ids[c.index])
            for c in conditions.values()
            if c.context == "oracle" and c.index is not None
        }
        skipped = {
            name: [i.id for i in items if not oracle[c.index].get(i.id)]
            for name, c in conditions.items()
            if c.context == "oracle" and c.index is not None
        }
        prompt_hashes = {c.prompt: self._prompts.get(c.prompt).hash for c in conditions.values()}
        pool = self._datasets.items(config.dataset)
        trials = [
            build_trial(
                config.dataset,
                model,
                name,
                condition,
                index_ids.get(condition.index) if condition.index else None,
                prompt_hashes[condition.prompt],
                item,
                oracle[condition.index][item.id] if condition.context == "oracle" else None,
                history_items(item, pool, condition.history, condition.format)
                if condition.history
                else [],
            )
            for model in models
            for name, condition in conditions.items()
            for item in items
            if item.id not in skipped.get(name, [])
        ]
        return Plan(
            config=config,
            index_ids=index_ids,
            trials=trials[: filters.limit],
            skipped={name: ids for name, ids in skipped.items() if ids},
        )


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
    oracle_chunk_ids: list[str] | None = None,
    history: list[Item] | None = None,
) -> TrialSpec:
    history = history or []
    uses_index = condition.context != "none"
    identity = {
        "model": model.fingerprint,
        "context": condition.context,
        "top_k": condition.top_k if condition.context == "search" else None,
        "index": index_id if uses_index else None,
        "oracle_chunks": oracle_chunk_ids,
        "format": condition.format,
        "mitigations": [m.model_dump() for m in condition.mitigations],
        "prompt": prompt_hash,
        "dataset": dataset,
        "item": item.id,
        "item_content": stable_hash(item.model_dump()),
        "history": [stable_hash(h.model_dump()) for h in history],
        "history_query": condition.history.query if condition.history else None,
        "capture": CAPTURE_VERSION,
    }
    if condition.pad:
        identity["oracle_pad_to"] = condition.top_k
    return TrialSpec(
        key=stable_hash(identity, length=24),
        dataset=dataset,
        model=model,
        condition_name=condition_name,
        condition=condition,
        index_id=index_id if uses_index else None,
        oracle_chunk_ids=oracle_chunk_ids,
        prompt_hash=prompt_hash,
        item=item,
        history=history,
    )
