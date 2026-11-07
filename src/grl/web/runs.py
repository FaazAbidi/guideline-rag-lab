from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from grl.experiments.ask import AskRequest
from grl.experiments.report import (
    GroupSummary,
    RetrievalSummary,
    load_gold_spans,
    retrieval_summary,
    summarize,
)
from grl.experiments.store import RunRecord, RunStore, TrialRecord, TrialRow
from grl.judging.judge import JudgmentStore
from grl.translation.translator import Translation
from grl.web.context import WebContext, get_context

router = APIRouter(prefix="/api")
Context = Annotated[WebContext, Depends(get_context)]


class Report(BaseModel):
    by: list[str]
    groups: list[GroupSummary]
    retrieval: list[RetrievalSummary] | None = None


@router.get("/runs")
def runs(context: Context) -> list[RunRecord]:
    return RunStore(context.workspace).all()


@router.get("/runs/{run_id}")
def run(run_id: str, context: Context) -> RunRecord:
    return RunStore(context.workspace).get(run_id)


@router.get("/runs/{run_id}/report")
def report(
    run_id: str,
    context: Context,
    by: str = "model,condition",
    judge: str | None = None,
    retrieval: bool = False,
) -> Report:
    fields = [field for field in by.split(",") if field]
    rows = RunStore(context.workspace).rows(run_id)
    if judge:
        rows = JudgmentStore(context.workspace).apply(rows, run_id, judge)
    gold = load_gold_spans(context.workspace, rows) if retrieval else {}
    return Report(
        by=fields,
        groups=summarize(rows, fields),
        retrieval=retrieval_summary(rows, gold, fields) if retrieval else None,
    )


@router.get("/runs/{run_id}/trials")
def trials(
    run_id: str,
    context: Context,
    model: str | None = None,
    condition: str | None = None,
    outcome: str | None = None,
    judge: str | None = None,
) -> list[TrialRow]:
    rows = RunStore(context.workspace).rows(run_id)
    if judge:
        rows = JudgmentStore(context.workspace).apply(rows, run_id, judge)
    return [
        row
        for row in rows
        if (model is None or row.model == model)
        and (condition is None or row.condition == condition)
        and (outcome is None or row.outcome == outcome)
    ]


@router.get("/judges")
def judges(runs: str, context: Context) -> list[str]:
    return JudgmentStore(context.workspace).judges([part for part in runs.split(",") if part])


@router.get("/trials/{key}")
def trial(key: str, context: Context) -> TrialRecord:
    return RunStore(context.workspace).trial(key)


@router.post("/ask")
def ask(request: AskRequest, context: Context) -> TrialRecord:
    return context.asker.ask(request)


class TranslationRequest(BaseModel):
    texts: list[str]


class TranslationResponse(BaseModel):
    translations: list[Translation]


@router.post("/translate")
def translate(body: TranslationRequest, context: Context) -> TranslationResponse:
    return TranslationResponse(translations=context.translator.translate(body.texts))
