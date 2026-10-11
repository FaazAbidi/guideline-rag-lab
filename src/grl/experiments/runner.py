import platform
import socket
import subprocess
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

from grl.datasets.store import DatasetStore
from grl.errors import ModelError
from grl.experiments.config import ExperimentConfig
from grl.experiments.planner import Filters, Plan, Planner, TrialSpec
from grl.experiments.store import RetrievedChunk, RunStatus, RunStore, TrialRecord
from grl.indexes import IndexStore, OpenIndex, SearchResult
from grl.models.client import ChatClient
from grl.models.registry import ModelSpec
from grl.pipeline.answers import parse_answer, score
from grl.pipeline.prompts import PromptLibrary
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


def execute_trial(
    trial: TrialSpec, client: ChatClient, index: OpenIndex | None, prompts: PromptLibrary
) -> TrialRecord:
    condition = trial.condition
    if trial.oracle_chunk_ids is not None and index is not None:
        results = [
            SearchResult(
                hit=Hit(chunk_id=chunk_id, rank=rank, score=1.0), chunk=index.chunk(chunk_id)
            )
            for rank, chunk_id in enumerate(trial.oracle_chunk_ids, start=1)
        ]
    elif index is not None:
        results = index.search(trial.item.question, condition.top_k)
    else:
        results = []
    mcq = trial.item.format(condition.format)
    messages = prompts.get(condition.prompt).render(
        trial.item.question, mcq.options, [result.chunk for result in results]
    )
    completion, parsed, outcome, error = None, None, None, None
    try:
        completion = client.complete(messages)
    except ModelError as failure:
        error = failure.message
    else:
        parsed = parse_answer(completion.text, list(mcq.options))
        outcome = score(parsed.label, mcq)
    return TrialRecord(
        key=trial.key,
        dataset=trial.dataset,
        item_id=trial.item.id,
        item_metadata=trial.item.metadata,
        model=trial.model.name,
        model_fingerprint=trial.model.fingerprint,
        condition=trial.condition_name,
        condition_spec=condition,
        index_id=trial.index_id,
        prompt_hash=trial.prompt_hash,
        retrieved=[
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
        ],
        messages=messages,
        completion=completion,
        parsed=parsed,
        outcome=outcome,
        status="error" if error else "ok",
        error=error,
        created_at=datetime.now(UTC),
    )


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
    ):
        self._workspace = workspace
        self._client_factory = client_factory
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
            with ThreadPoolExecutor(max_workers=model.concurrency) as pool:
                futures = [
                    pool.submit(
                        execute_trial,
                        trial,
                        client,
                        indexes.get(trial.index_id) if trial.index_id else None,
                        self._prompts,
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
