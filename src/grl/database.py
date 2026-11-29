import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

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
CREATE TABLE IF NOT EXISTS review_sets (
    id TEXT PRIMARY KEY,
    record TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS review_tasks (
    id TEXT PRIMARY KEY,
    review_set TEXT NOT NULL,
    position INTEGER NOT NULL,
    trial_key TEXT NOT NULL,
    required_ratings INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS ratings (
    task_id TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    record TEXT NOT NULL,
    PRIMARY KEY (task_id, reviewer)
);
CREATE TABLE IF NOT EXISTS translations (
    key TEXT PRIMARY KEY,
    record TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trials (
    key TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    outcome TEXT,
    record TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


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
