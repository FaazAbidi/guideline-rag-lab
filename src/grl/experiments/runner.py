import platform
import socket
import subprocess
import time
import uuid
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from importlib.metadata import version
from itertools import groupby
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from grl.datasets.models import Item
from grl.datasets.store import DatasetStore
from grl.errors import ModelError
from grl.experiments.config import ExperimentConfig
from grl.experiments.planner import OPEN_FORMAT, Filters, Plan, Planner, TrialSpec
from grl.experiments.store import RetrievedChunk, RunStatus, RunStore, TrialRecord
from grl.hashing import stable_hash
from grl.indexes import IndexStore, OpenIndex, SearchResult
from grl.mitigations.base import Mitigation, TrialContext
from grl.mitigations.factory import MitigationFactory, ScorerFactory
from grl.mitigations.scorers import load_scorer
from grl.models.client import ChatClient, Message
from grl.models.registry import ModelRegistry, ModelSpec
from grl.pipeline.answers import parse_answer, score
from grl.pipeline.prompts import PromptLibrary, PromptTemplate
from grl.retrieval.base import Hit
from grl.workspace import Workspace

ClientFactory = Callable[[ModelSpec], ChatClient]


class RunSummary(BaseModel):
    run_id: str
    status: RunStatus
    planned: int
    executed: int
    cached: int
    failed: int
    outcomes: dict[str, int]


def _chunk_refs(results: list[SearchResult]) -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            chunk_id=r.chunk.id,
            rank=r.hit.rank,
            score=r.hit.score,
            guideline_key=r.chunk.guideline_key,
            page_start=r.chunk.page_start,
            page_end=r.chunk.page_end,
            start=r.chunk.start,
            end=r.chunk.end,
        )
        for r in results
    ]


def _query(trial: TrialSpec) -> str:
    if trial.condition.history and trial.condition.history.query == "history":
        return " ".join([*(h.question for h in trial.history), trial.item.question])
    return trial.item.question


def _history_messages(trial: TrialSpec, template: PromptTemplate) -> list[Message]:
    messages: list[Message] = []
    for item in trial.history:
        if trial.condition.format == OPEN_FORMAT:
            options, answer = {}, item.reference_answer or ""
        else:
            mcq = item.format(trial.condition.format)
            options, answer = mcq.options, f"Antwort: {mcq.answer}"
        messages.append(template.render(item.question, options, [])[-1])
        messages.append(Message(role="assistant", content=answer))
    return messages


def _retrieve(trial: TrialSpec, index: OpenIndex | None, query: str) -> list[SearchResult]:
    if index is None:
        return []
    if trial.oracle_chunk_ids is not None:
        ids = trial.oracle_chunk_ids
        if trial.condition.pad:
            top_k = trial.condition.top_k
            fillers = [
                r.chunk.id for r in index.search(query, top_k + len(ids)) if r.chunk.id not in ids
            ]
            ids = sorted(
                [*ids, *fillers[: max(0, top_k - len(ids))]],
                key=lambda chunk_id: stable_hash([trial.item.id, chunk_id]),
            )
        return [
            SearchResult(
                hit=Hit(chunk_id=chunk_id, rank=rank, score=1.0), chunk=index.chunk(chunk_id)
            )
            for rank, chunk_id in enumerate(ids, start=1)
        ]
    return index.search(query, trial.condition.top_k)


def execute_trial(
    trial: TrialSpec,
    client: ChatClient,
    index: OpenIndex | None,
    prompts: PromptLibrary,
    mitigations: list[Mitigation] | None = None,
) -> TrialRecord:
    mitigations = mitigations or []
    mcq = (
        None if trial.condition.format == OPEN_FORMAT else trial.item.format(trial.condition.format)
    )
    query = _query(trial)
    timings: dict[str, float] = {}
    started = time.perf_counter()
    results = _retrieve(trial, index, query)
    timings["retrieval_s"] = time.perf_counter() - started
    context = TrialContext(
        question=trial.item.question,
        options=mcq.options if mcq else {},
        abstain_label=mcq.abstain_label if mcq else None,
        passages=results,
    )
    messages: list[Message] = []
    instructions: list[str] = []
    outcome, error = None, None
    try:
        started = time.perf_counter()
        for mitigation in mitigations:
            context = mitigation.after_retrieval(context)
        timings["after_retrieval_s"] = time.perf_counter() - started
        instructions = [line for m in mitigations for line in m.prompt_instructions(context)]
        template = prompts.get(trial.condition.prompt)
        messages = template.render(
            context.question,
            context.options,
            [p.chunk for p in context.passages],
            _history_messages(trial, template),
        )
        if instructions:
            system = messages[0].model_copy(
                update={"content": "\n".join([messages[0].content, *instructions])}
            )
            messages = [system, *messages[1:]]
        completion = client.complete(messages, logprobs=True)
        parsed = parse_answer(completion.text, list(mcq.options)) if mcq else None
        context = context.model_copy(update={"completion": completion, "parsed": parsed})
        for mitigation in mitigations:
            context = mitigation.after_generation(context)
        outcome = score(context.parsed.label, mcq) if mcq and context.parsed else None
    except ModelError as failure:
        error = failure.message
    return TrialRecord(
        key=trial.key,
        dataset=trial.dataset,
        item_id=trial.item.id,
        item_metadata=trial.item.metadata,
        model=trial.model.name,
        model_fingerprint=trial.model.fingerprint,
        condition=trial.condition_name,
        condition_spec=trial.condition,
        index_id=trial.index_id,
        prompt_hash=trial.prompt_hash,
        retrieved=_chunk_refs(results),
        context=_chunk_refs(context.passages),
        stages=context.stages,
        timings=timings,
        instructions=instructions,
        history_item_ids=[h.id for h in trial.history],
        retrieval_query=query if index is not None else None,
        messages=messages,
        completion=context.completion,
        parsed=context.parsed,
        outcome=outcome,
        status="error" if error else "ok",
        error=error,
        created_at=datetime.now(UTC),
    )


def rescore(record: TrialRecord, item: Item) -> TrialRecord:
    """Re-parse a stored multiple-choice answer with the current parser; threshold abstentions stay."""
    if record.status != "ok" or record.completion is None or record.parsed is None:
        return record
    if record.parsed.rule == "threshold":
        return record
    mcq = item.format(record.condition_spec.format)
    parsed = parse_answer(record.completion.text, list(mcq.options))
    return record.model_copy(update={"parsed": parsed, "outcome": score(parsed.label, mcq)})


def _git_state() -> dict[str, Any]:
    root = Path(__file__).resolve().parent
    try:
        commit = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "dirty": None}
    return {"commit": commit, "dirty": bool(dirty)}


class Runner:
    def __init__(
        self,
        workspace: Workspace,
        client_factory: ClientFactory = ChatClient,
        indexes: IndexStore | None = None,
        scorer_factory: ScorerFactory = load_scorer,
    ):
        self._workspace = workspace
        self._client_factory = client_factory
        self._scorer_factory = scorer_factory
        self._models = ModelRegistry(workspace)
        self._planner = Planner(workspace)
        self._store = RunStore(workspace)
        self._indexes = indexes or IndexStore(workspace)
        self._prompts = PromptLibrary()

    def _manifest(self, plan: Plan) -> dict[str, Any]:
        models = {t.model.name: t.model for t in plan.trials}
        return {
            "grl_version": version("guideline-rag-lab"),
            "git": _git_state(),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "hostname": socket.gethostname(),
            "dataset": DatasetStore(self._workspace)
            .get(plan.config.dataset)
            .model_dump(mode="json"),
            "split": plan.config.split,
            "indexes": {
                name: self._indexes.get(index_id).model_dump(mode="json")
                for name, index_id in plan.index_ids.items()
            },
            "skipped": plan.skipped,
            "models": {
                name: {**spec.model_dump(mode="json"), "fingerprint": spec.fingerprint}
                for name, spec in models.items()
            },
            "prompts": {
                c.prompt: self._prompts.get(c.prompt).hash for c in plan.config.conditions.values()
            },
        }

    def run(
        self,
        config: ExperimentConfig,
        filters: Filters | None = None,
        force: bool = False,
        progress: Callable[[TrialRecord], None] | None = None,
    ) -> RunSummary:
        plan = self._planner.plan(config, filters)
        run_id = f"{datetime.now(UTC):%Y%m%d-%H%M%S}-{config.name}-{uuid.uuid4().hex[:6]}"
        self._store.create_run(
            run_id, config.name, config.model_dump(mode="json"), self._manifest(plan), plan.trials
        )
        done = set() if force else self._store.completed_keys([t.key for t in plan.trials])
        pending = [t for t in plan.trials if t.key not in done]
        indexes = {index_id: self._indexes.open(index_id) for index_id in plan.index_ids.values()}
        failed = 0
        for model, trials in groupby(pending, key=lambda t: t.model):
            client = self._client_factory(model)
            factory = MitigationFactory(
                self._scorer_factory,
                lambda name, client=client: (
                    client if name is None else self._client_factory(self._models.get(name))
                ),
            )
            mitigations = {name: factory.build(c) for name, c in config.conditions.items()}
            with ThreadPoolExecutor(max_workers=model.concurrency) as pool:
                futures = [
                    pool.submit(
                        execute_trial,
                        trial,
                        client,
                        indexes.get(trial.index_id) if trial.index_id else None,
                        self._prompts,
                        mitigations[trial.condition_name],
                    )
                    for trial in trials
                ]
                for future in as_completed(futures):
                    record = future.result()
                    self._store.save_trial(record)
                    failed += record.status == "error"
                    if progress is not None:
                        progress(record)
        status: RunStatus = "partial" if failed else "completed"
        self._store.finish_run(run_id, status)
        outcomes = Counter(r.outcome for r in self._store.rows(run_id) if r.outcome is not None)
        return RunSummary(
            run_id=run_id,
            status=status,
            planned=len(plan.trials),
            executed=len(pending),
            cached=len(plan.trials) - len(pending),
            failed=failed,
            outcomes=dict(sorted(outcomes.items())),
        )
