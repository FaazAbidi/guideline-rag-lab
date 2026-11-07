from typing import Annotated, Any

from fastapi import APIRouter, Depends

from grl.errors import NotFoundError
from grl.experiments.report import compare_conditions, summarize
from grl.experiments.store import RunStore, TrialRow
from grl.judging.judge import JudgmentStore
from grl.models.registry import ModelRegistry
from grl.web.context import WebContext, get_context

router = APIRouter(prefix="/api/analysis")
Context = Annotated[WebContext, Depends(get_context)]


def _rows(context: WebContext, runs: str, judge: str | None) -> list[TrialRow]:
    store = RunStore(context.workspace)
    judgments = JudgmentStore(context.workspace)
    rows: dict[tuple[str, str], TrialRow] = {}
    for run_id in [part for part in runs.split(",") if part]:
        run_rows = store.rows(run_id)
        if judge:
            run_rows = judgments.apply(run_rows, run_id, judge)
        for row in run_rows:
            rows.setdefault((row.key, row.condition), row)
    if not rows:
        raise NotFoundError(f"No trials in runs '{runs}'")
    return list(rows.values())


def _fields(by: str) -> list[str]:
    return [field for field in by.split(",") if field]


@router.get("/report")
def report(
    context: Context, runs: str, by: str = "model,condition", judge: str | None = None
) -> dict[str, Any]:
    rows = _rows(context, runs, judge)
    registry = {spec.name: spec for spec in ModelRegistry(context.workspace).all()}
    models = {
        name: {
            "tier": registry[name].tier if name in registry else None,
            "family": registry[name].family if name in registry else None,
            "params_b": registry[name].params_b if name in registry else None,
        }
        for name in dict.fromkeys(row.model for row in rows)
    }
    return {"by": _fields(by), "groups": summarize(rows, _fields(by)), "models": models}


@router.get("/compare")
def compare(
    context: Context, runs: str, a: str, b: str, by: str = "model", judge: str | None = None
) -> dict[str, Any]:
    rows = _rows(context, runs, judge)
    return {
        "a": a,
        "b": b,
        "by": _fields(by),
        "comparisons": compare_conditions(rows, a, b, _fields(by)),
    }
