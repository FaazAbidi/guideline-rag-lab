from collections import Counter
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from grl.corpus.models import ExtractionStats, Guideline
from grl.corpus.store import CorpusStore, GuidelineStore
from grl.datasets.evidence import EvidenceMap
from grl.datasets.store import DatasetStore
from grl.errors import GrlError, InvalidInputError
from grl.experiments.store import RunRecord, RunStore
from grl.indexes import IndexRecord, IndexStore
from grl.models.registry import ModelRegistry
from grl.storage import read_model
from grl.web.context import WebContext, get_context
from grl.workspace import Workspace

router = APIRouter(prefix="/api")
Context = Annotated[WebContext, Depends(get_context)]
_DISTRIBUTIONS = ("question_type", "context_type", "specialty")


class GuidelineSummary(BaseModel):
    key: str
    guideline: Guideline
    stats: ExtractionStats


class ReadinessStep(BaseModel):
    key: str
    label: str
    done: bool
    detail: str


class EvidenceSummary(BaseModel):
    corpus: str
    matched: int
    unmatched: int
    match_rate: float


def _evidence(workspace: Workspace, dataset: str) -> list[EvidenceSummary]:
    files = sorted(DatasetStore(workspace).directory(dataset).glob("evidence-*.json"))
    summaries = []
    for path in files:
        mapped = read_model(path, EvidenceMap)
        summaries.append(
            EvidenceSummary(
                corpus=mapped.corpus,
                matched=len(mapped.spans),
                unmatched=len(mapped.unmatched),
                match_rate=mapped.match_rate,
            )
        )
    return summaries


def _splits(store: DatasetStore, name: str) -> dict[str, int] | None:
    try:
        return store.splits(name).counts
    except GrlError:
        return None


@router.get("/overview")
def overview(context: Context) -> dict[str, Any]:
    workspace = context.workspace
    guidelines = GuidelineStore(workspace).all()
    corpora = CorpusStore(workspace).all()
    indexes = IndexStore(workspace).all()
    models = ModelRegistry(workspace).all()
    datasets = DatasetStore(workspace)
    infos = datasets.all()
    runs = RunStore(workspace)
    records = runs.all()
    trials = sum(runs.progress(run.id)["planned"] for run in records)
    split_done = any(_splits(datasets, info.name) for info in infos)
    evidence_done = any(_evidence(workspace, info.name) for info in infos)
    retrievers = Counter(index.spec.retriever.name for index in indexes)
    readiness = [
        ReadinessStep(
            key="guidelines",
            label="Guidelines imported",
            done=bool(guidelines),
            detail=f"{len(guidelines)} guidelines",
        ),
        ReadinessStep(
            key="index",
            label="Retrieval index built",
            done=bool(indexes),
            detail=", ".join(f"{n} {name}" for name, n in sorted(retrievers.items())) or "none",
        ),
        ReadinessStep(
            key="models",
            label="Models registered",
            done=bool(models),
            detail=f"{len(models)} models",
        ),
        ReadinessStep(
            key="dataset",
            label="Benchmark imported",
            done=bool(infos),
            detail=", ".join(i.name for i in infos) or "none",
        ),
        ReadinessStep(
            key="evidence",
            label="Gold evidence mapped",
            done=evidence_done,
            detail="mapped" if evidence_done else "not mapped",
        ),
        ReadinessStep(
            key="split",
            label="Dev/test split",
            done=split_done,
            detail="set" if split_done else "not set",
        ),
        ReadinessStep(
            key="run",
            label="First run completed",
            done=any(r.status == "completed" for r in records),
            detail=f"{len(records)} runs",
        ),
    ]
    return {
        "guidelines": {"count": len(guidelines), "pages": sum(g.page_count for g in guidelines)},
        "corpora": [{"name": c.name, "guidelines": len(c.members)} for c in corpora],
        "indexes": dict(sorted(retrievers.items())),
        "models": {
            "count": len(models),
            "by_tier": dict(sorted(Counter(m.tier or "unknown" for m in models).items())),
        },
        "datasets": [{"name": i.name, "items": i.item_count} for i in infos],
        "runs": {
            "count": len(records),
            "trials": trials,
            "by_status": dict(Counter(r.status for r in records)),
        },
        "latest_run": records[-1] if records else None,
        "readiness": readiness,
    }


@router.get("/corpora")
def corpora(context: Context) -> list[dict[str, Any]]:
    return [corpus.model_dump() for corpus in CorpusStore(context.workspace).all()]


@router.get("/guidelines")
def guidelines(context: Context) -> list[GuidelineSummary]:
    store = GuidelineStore(context.workspace)
    return [GuidelineSummary(key=g.key, guideline=g, stats=store.stats(g.key)) for g in store.all()]


@router.get("/guidelines/{key}")
def guideline(key: str, context: Context) -> GuidelineSummary:
    store = GuidelineStore(context.workspace)
    return GuidelineSummary(key=key, guideline=store.get(key), stats=store.stats(key))


@router.get("/guidelines/{key}/pages/{number}")
def guideline_page(key: str, number: int, context: Context) -> dict[str, Any]:
    document = GuidelineStore(context.workspace).document(key)
    if not 1 <= number <= document.page_count:
        raise InvalidInputError(f"{key} has pages 1–{document.page_count}; got {number}")
    return {
        "key": key,
        "page": number,
        "pages": document.page_count,
        "text": document.page_text(number),
    }


@router.get("/indexes/{index_id}")
def index_detail(index_id: str, context: Context) -> dict[str, Any]:
    store = IndexStore(context.workspace)
    record: IndexRecord = store.get(index_id)
    counts = Counter(chunk.guideline_key for chunk in store.chunks(record.id))
    return {"index": record, "chunks_per_guideline": dict(sorted(counts.items()))}


@router.get("/datasets/{name}/summary")
def dataset_summary(name: str, context: Context) -> dict[str, Any]:
    store = DatasetStore(context.workspace)
    items = store.items(name)
    distributions = {
        field: dict(
            sorted(Counter(str(i.metadata[field]) for i in items if field in i.metadata).items())
        )
        for field in _DISTRIBUTIONS
    }
    distributions["guideline_key"] = dict(
        sorted(Counter(str(i.guideline_key) for i in items).items())
    )
    return {
        "dataset": store.get(name),
        "splits": _splits(store, name),
        "distributions": {field: counts for field, counts in distributions.items() if counts},
        "evidence": _evidence(context.workspace, name),
    }


@router.get("/runs/{run_id}/summary")
def run_summary(run_id: str, context: Context) -> dict[str, Any]:
    store = RunStore(context.workspace)
    record: RunRecord = store.get(run_id)
    rows = store.rows(record.id)
    return {
        "run": record,
        "progress": store.progress(record.id),
        "models": list(dict.fromkeys(r.model for r in rows)),
        "conditions": list(dict.fromkeys(r.condition for r in rows)),
        "outcomes": dict(Counter(r.outcome for r in rows if r.outcome)),
    }
