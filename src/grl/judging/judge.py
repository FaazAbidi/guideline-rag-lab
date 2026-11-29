import json
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ValidationError

from grl.database import connect
from grl.datasets.models import Item
from grl.datasets.store import DatasetStore
from grl.errors import InvalidInputError, ModelError
from grl.experiments.planner import OPEN_FORMAT
from grl.experiments.store import RunStore, TrialRecord, TrialRow
from grl.models.client import ChatClient
from grl.models.registry import ModelRegistry, ModelSpec
from grl.pipeline.prompts import PromptLibrary, PromptTemplate
from grl.workspace import Workspace

Verdict = Literal["correct", "partially_correct", "incorrect", "abstained"]
_OBJECT = re.compile(r"\{.*?\}", re.DOTALL)
_OUTCOMES = {
    "correct": "correct",
    "partially_correct": "wrong",
    "incorrect": "wrong",
    "abstained": "abstained",
}


class _Verdict(BaseModel):
    verdict: Verdict
    unsupported_claims: bool
    rationale: str = ""


class ParsedJudgment(BaseModel):
    verdict: Verdict | None
    unsupported_claims: bool | None
    rationale: str | None


class JudgmentRecord(ParsedJudgment):
    trial_key: str
    judge: str
    judge_fingerprint: str
    rubric: str
    rubric_hash: str
    raw: str | None
    status: Literal["ok", "invalid", "error"]
    error: str | None
    created_at: datetime


class JudgeSummary(BaseModel):
    judged: int
    cached: int
    failed: int
    invalid: int
    skipped: int


def parse_judgment(text: str) -> ParsedJudgment:
    for candidate in _OBJECT.findall(text):
        try:
            parsed = _Verdict.model_validate(json.loads(candidate))
        except (ValueError, ValidationError):
            continue
        return ParsedJudgment(**parsed.model_dump())
    return ParsedJudgment(verdict=None, unsupported_claims=None, rationale=None)


class JudgmentStore:
    def __init__(self, workspace: Workspace):
        self._workspace = workspace

    def save(self, record: JudgmentRecord) -> None:
        with connect(self._workspace) as db:
            db.execute(
                "INSERT OR REPLACE INTO judgments VALUES (?, ?, ?, ?, ?)",
                (
                    record.trial_key,
                    record.judge,
                    record.judge_fingerprint,
                    record.rubric_hash,
                    record.model_dump_json(),
                ),
            )

    def for_run(self, run_id: str, judge: str) -> dict[str, JudgmentRecord]:
        run = RunStore(self._workspace).get(run_id)
        with connect(self._workspace) as db:
            rows = db.execute(
                "SELECT judgments.record FROM judgments JOIN run_trials "
                "ON run_trials.trial_key = judgments.trial_key "
                "WHERE run_trials.run_id = ? AND judgments.judge = ?",
                (run.id, judge),
            ).fetchall()
        records = [JudgmentRecord.model_validate_json(row["record"]) for row in rows]
        return {r.trial_key: r for r in sorted(records, key=lambda r: r.created_at)}

    def judges(self, run_ids: list[str]) -> list[str]:
        runs = RunStore(self._workspace)
        ids = [runs.get(run_id).id for run_id in run_ids]
        if not ids:
            return []
        with connect(self._workspace) as db:
            rows = db.execute(
                "SELECT DISTINCT judgments.judge FROM judgments JOIN run_trials "
                "ON run_trials.trial_key = judgments.trial_key "
                f"WHERE run_trials.run_id IN ({', '.join('?' for _ in ids)}) "
                "ORDER BY judgments.judge",
                ids,
            ).fetchall()
        return [row["judge"] for row in rows]

    def apply(self, rows: list[TrialRow], run_id: str, judge: str) -> list[TrialRow]:
        judgments = self.for_run(run_id, judge)
        applied = []
        for row in rows:
            judgment = judgments.get(row.key)
            if row.format != OPEN_FORMAT or judgment is None or judgment.status == "error":
                applied.append(row)
                continue
            applied.append(
                row.model_copy(
                    update={
                        "outcome": _OUTCOMES.get(judgment.verdict or "", "invalid"),
                        "unsupported_claims": judgment.unsupported_claims,
                    }
                )
            )
        return applied


class Judge:
    def __init__(
        self,
        workspace: Workspace,
        client_factory: Callable[[ModelSpec], ChatClient] = ChatClient,
        prompts: PromptLibrary | None = None,
    ):
        self._workspace = workspace
        self._client_factory = client_factory
        self._prompts = prompts or PromptLibrary()
        self._store = JudgmentStore(workspace)

    def run(
        self,
        run_id: str,
        judge: str,
        rubric: str = "judge_de_v1",
        force: bool = False,
        allow_cloud: bool = False,
        progress: Callable[[JudgmentRecord], None] | None = None,
    ) -> JudgeSummary:
        spec = ModelRegistry(self._workspace).get(judge)
        if spec.locality == "cloud" and not (allow_cloud and self._workspace.settings.allow_cloud):
            raise InvalidInputError(
                f"{judge} runs in the cloud; pass --allow-cloud and set allow_cloud: true in grl.yaml"
            )
        template = self._prompts.get(rubric)
        if template.kind != "judge":
            raise InvalidInputError(f"Prompt '{rubric}' is not a judge rubric")
        trials = [
            t
            for t in RunStore(self._workspace).trials(run_id)
            if t.condition_spec.format == OPEN_FORMAT and t.status == "ok" and t.completion
        ]
        items = self._items(trials)
        done = {} if force else self._store.for_run(run_id, judge)
        pending = [
            t
            for t in trials
            if items[(t.dataset, t.item_id)].reference_answer
            and not _current(done.get(t.key), spec, template)
        ]
        skipped = sum(not items[(t.dataset, t.item_id)].reference_answer for t in trials)
        client = self._client_factory(spec)
        judged: list[JudgmentRecord] = []
        with ThreadPoolExecutor(max_workers=spec.concurrency) as pool:
            futures = [
                pool.submit(self._judge, t, items[(t.dataset, t.item_id)], spec, template, client)
                for t in pending
            ]
            for future in as_completed(futures):
                record = future.result()
                self._store.save(record)
                judged.append(record)
                if progress is not None:
                    progress(record)
        return JudgeSummary(
            judged=len(judged),
            cached=len(trials) - len(pending) - skipped,
            failed=sum(r.status == "error" for r in judged),
            invalid=sum(r.status == "invalid" for r in judged),
            skipped=skipped,
        )

    def _items(self, trials: list[TrialRecord]) -> dict[tuple[str, str], Item]:
        store = DatasetStore(self._workspace)
        datasets = {t.dataset for t in trials}
        return {(name, item.id): item for name in datasets for item in store.items(name)}

    def _judge(
        self,
        trial: TrialRecord,
        item: Item,
        spec: ModelSpec,
        template: PromptTemplate,
        client: ChatClient,
    ) -> JudgmentRecord:
        messages = template.render_with(
            {
                "question": item.question,
                "reference_answer": item.reference_answer,
                "evidence": [e.excerpt for e in item.gold_evidence],
                "answer": trial.completion.text,
            }
        )
        base = {
            "trial_key": trial.key,
            "judge": spec.name,
            "judge_fingerprint": spec.fingerprint,
            "rubric": template.name,
            "rubric_hash": template.hash,
            "created_at": datetime.now(UTC),
        }
        try:
            text = client.complete(messages).text
        except ModelError as error:
            return JudgmentRecord(
                **base,
                verdict=None,
                unsupported_claims=None,
                rationale=None,
                raw=None,
                status="error",
                error=error.message,
            )
        parsed = parse_judgment(text)
        status = "ok" if parsed.verdict else "invalid"
        return JudgmentRecord(**base, **parsed.model_dump(), raw=text, status=status, error=None)


def _current(record: JudgmentRecord | None, spec: ModelSpec, template: PromptTemplate) -> bool:
    return (
        record is not None
        and record.status != "error"
        and record.judge_fingerprint == spec.fingerprint
        and record.rubric_hash == template.hash
    )
