from pathlib import Path

import pytest

from grl.errors import InvalidInputError, NotFoundError
from grl.experiments.config import load_experiment
from grl.experiments.planner import Filters
from grl.experiments.runner import Runner
from grl.experiments.store import RunStore
from tests.support.experiments import experiment_workspace, experiment_yaml
from tests.support.models import by_model, client_factory


@pytest.fixture
def finished(tmp_path: Path):
    workspace, index_id = experiment_workspace(tmp_path)
    path = tmp_path / "e.yaml"
    path.write_text(experiment_yaml(index_id))
    runner = Runner(
        workspace, client_factory(by_model({"edge-a": "Antwort: B", "edge-b": "HTTP 400"}))
    )
    summary = runner.run(load_experiment(path), Filters(conditions=["closed_book"]))
    return RunStore(workspace), summary


def test_progress_counts_ok_failed_and_pending(finished):
    store, summary = finished
    assert store.progress(summary.run_id) == {"planned": 8, "ok": 4, "failed": 4, "pending": 0}


def test_runs_resolve_by_prefix(finished):
    store, summary = finished
    assert store.get(summary.run_id[:10]).id == summary.run_id
    assert [r.id for r in store.all()] == [summary.run_id]
    with pytest.raises(NotFoundError):
        store.get("19990101")
    with pytest.raises(InvalidInputError):
        store.get("")


def test_trial_lookup_by_key(finished):
    store, summary = finished
    record = store.trials(summary.run_id)[0]
    assert store.trial(record.key) == record.model_copy(update={"model": record.model})
    with pytest.raises(NotFoundError):
        store.trial("missing")
