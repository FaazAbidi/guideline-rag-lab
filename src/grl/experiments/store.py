import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel

from grl.errors import InvalidInputError, NotFoundError
from grl.experiments.config import Condition
from grl.experiments.planner import TrialSpec
from grl.mitigations.base import StageRecord
from grl.models.client import Completion, Message
from grl.pipeline.answers import Outcome, ParsedAnswer
from grl.workspace import Workspace

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    config TEXT NOT NULL,
    manifest TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS run_trials (
    run_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    trial_key TEXT NOT NULL,
    model TEXT NOT NULL,
    condition TEXT NOT NULL,
    item_id TEXT NOT NULL,
    PRIMARY KEY (run_id, trial_key)
);
CREATE TABLE IF NOT EXISTS judgments (
    trial_key TEXT NOT NULL,
    judge TEXT NOT NULL,
    judge_fingerprint TEXT NOT NULL,
    rubric_hash TEXT NOT NULL,
    record TEXT NOT NULL,
    PRIMARY KEY (trial_key, judge_fingerprint, rubric_hash)
);
CREATE TABLE IF NOT EXISTS trials (
    key TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    outcome TEXT,
    record TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

RunStatus = Literal["running", "completed", "partial", "failed"]


class RetrievedChunk(BaseModel):
    chunk_id: str
    rank: int
    score: float
    guideline_key: str
    page_start: int
    page_end: int
    start: int
    end: int


class TrialRecord(BaseModel):
    key: str
    dataset: str
    item_id: str
    item_metadata: dict[str, Any]
    model: str
    model_fingerprint: str
    condition: str
    condition_spec: Condition
    index_id: str | None
    prompt_hash: str
    retrieved: list[RetrievedChunk]
    context: list[RetrievedChunk] = []
    stages: list[StageRecord] = []
    instructions: list[str] = []
    history_item_ids: list[str] = []
    retrieval_query: str | None = None
    messages: list[Message]
    completion: Completion | None
    parsed: ParsedAnswer | None
    outcome: Outcome | None
    status: Literal["ok", "error"]
    error: str | None
    created_at: datetime


class TrialRow(BaseModel):
    key: str
    model: str
    condition: str
    item_id: str
    status: str
    outcome: str | None
    latency_s: float | None
    metadata: dict[str, Any]
    format: str = "mcq4"
    unsupported_claims: bool | None = None
    context_type: str = "none"
    index_id: str | None = None
    dataset: str | None = None
    retrieved: list[RetrievedChunk] = []
    context: list[RetrievedChunk] = []


class RunRecord(BaseModel):
    id: str
    name: str
    config: dict[str, Any]
    manifest: dict[str, Any]
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None


@contextmanager
def connect(workspace: Workspace) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(workspace.root / "grl.sqlite")
    connection.row_factory = sqlite3.Row
    try:
        connection.executescript(_SCHEMA)
        with connection:
            yield connection
    finally:
        connection.close()


class RunStore:
    def __init__(self, workspace: Workspace):
        self._workspace = workspace

    def _db(self):
        return connect(self._workspace)

    def create_run(
        self, run_id: str, name: str, config: dict, manifest: dict, trials: list[TrialSpec]
    ) -> RunRecord:
        started = datetime.now(UTC)
        with self._db() as db:
            db.execute(
                "INSERT INTO runs VALUES (?, ?, ?, ?, 'running', ?, NULL)",
                (run_id, name, json.dumps(config), json.dumps(manifest), started.isoformat()),
            )
            db.executemany(
                "INSERT OR IGNORE INTO run_trials VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (run_id, position, t.key, t.model.name, t.condition_name, t.item.id)
                    for position, t in enumerate(trials)
                ],
            )
        return self.get(run_id)

    def finish_run(self, run_id: str, status: RunStatus) -> None:
        with self._db() as db:
            db.execute(
                "UPDATE runs SET status = ?, finished_at = ? WHERE id = ?",
                (status, datetime.now(UTC).isoformat(), run_id),
            )

    def resolve(self, id_or_prefix: str) -> str:
        if not id_or_prefix:
            raise InvalidInputError("Run id must not be empty")
        with self._db() as db:
            matches = [
                row["id"]
                for row in db.execute(
                    "SELECT id FROM runs WHERE substr(id, 1, ?) = ?",
                    (len(id_or_prefix), id_or_prefix),
                )
            ]
        if not matches:
            raise NotFoundError(f"Unknown run '{id_or_prefix}'")
        if len(matches) > 1 and id_or_prefix not in matches:
            raise InvalidInputError(f"Run prefix '{id_or_prefix}' is ambiguous")
        return id_or_prefix if id_or_prefix in matches else matches[0]

    def get(self, id_or_prefix: str) -> RunRecord:
        run_id = self.resolve(id_or_prefix)
        with self._db() as db:
            row = db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return _run(row)

    def all(self) -> list[RunRecord]:
        with self._db() as db:
            return [_run(row) for row in db.execute("SELECT * FROM runs ORDER BY started_at")]

    def completed_keys(self, keys: list[str]) -> set[str]:
        with self._db() as db:
            db.execute("CREATE TEMP TABLE wanted (key TEXT PRIMARY KEY)")
            db.executemany("INSERT OR IGNORE INTO wanted VALUES (?)", [(k,) for k in keys])
            rows = db.execute(
                "SELECT trials.key FROM trials JOIN wanted USING (key) WHERE status = 'ok'"
            )
            return {row["key"] for row in rows}

    def save_trial(self, record: TrialRecord) -> None:
        with self._db() as db:
            db.execute(
                "INSERT OR REPLACE INTO trials VALUES (?, ?, ?, ?, ?)",
                (
                    record.key,
                    record.status,
                    record.outcome,
                    record.model_dump_json(),
                    record.created_at.isoformat(),
                ),
            )

    def trial(self, key: str) -> TrialRecord:
        with self._db() as db:
            row = db.execute("SELECT record FROM trials WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise NotFoundError(f"Unknown trial '{key}'")
        return TrialRecord.model_validate_json(row["record"])

    def trials(self, id_or_prefix: str) -> list[TrialRecord]:
        run_id = self.resolve(id_or_prefix)
        with self._db() as db:
            rows = db.execute(
                "SELECT run_trials.model, run_trials.condition, trials.record FROM run_trials "
                "JOIN trials ON trials.key = run_trials.trial_key "
                "WHERE run_id = ? ORDER BY position",
                (run_id,),
            ).fetchall()
        return [
            TrialRecord.model_validate_json(row["record"]).model_copy(
                update={"model": row["model"], "condition": row["condition"]}
            )
            for row in rows
        ]

    def rows(self, id_or_prefix: str) -> list[TrialRow]:
        return [
            TrialRow(
                key=record.key,
                model=record.model,
                condition=record.condition,
                item_id=record.item_id,
                status=record.status,
                outcome=record.outcome,
                latency_s=record.completion.latency_s if record.completion else None,
                metadata=record.item_metadata,
                format=record.condition_spec.format,
                context_type=record.condition_spec.context,
                index_id=record.index_id,
                dataset=record.dataset,
                retrieved=record.retrieved,
                context=record.context,
            )
            for record in self.trials(id_or_prefix)
        ]

    def progress(self, id_or_prefix: str) -> dict[str, int]:
        run_id = self.resolve(id_or_prefix)
        with self._db() as db:
            row = db.execute(
                "SELECT COUNT(*) AS planned, "
                "SUM(trials.status = 'ok') AS ok, SUM(trials.status = 'error') AS failed "
                "FROM run_trials LEFT JOIN trials ON trials.key = run_trials.trial_key "
                "WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        planned, ok, failed = row["planned"], row["ok"] or 0, row["failed"] or 0
        return {"planned": planned, "ok": ok, "failed": failed, "pending": planned - ok - failed}


def _run(row: sqlite3.Row) -> RunRecord:
    return RunRecord(
        id=row["id"],
        name=row["name"],
        config=json.loads(row["config"]),
        manifest=json.loads(row["manifest"]),
        status=row["status"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
    )
