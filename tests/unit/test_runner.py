from pathlib import Path

import pytest

from grl.experiments.config import load_experiment
from grl.experiments.planner import Filters
from grl.experiments.runner import Runner
from grl.experiments.store import RunStore
from grl.pipeline.answers import Outcome
from tests.support.experiments import experiment_workspace, experiment_yaml
from tests.support.models import by_model, client_factory


@pytest.fixture
def setup(tmp_path: Path):
    workspace, index_id = experiment_workspace(tmp_path)
    path = tmp_path / "e.yaml"
    path.write_text(experiment_yaml(index_id))
    return workspace, load_experiment(path)


ANSWERS = {"edge-a": "Antwort: B", "edge-b": "Ich denke A)"}


def test_run_executes_every_trial_and_scores_it(setup):
    workspace, config = setup
    summary = Runner(workspace, client_factory(by_model(ANSWERS))).run(config)
    assert (summary.planned, summary.executed, summary.cached, summary.failed) == (16, 16, 0, 0)
    assert summary.outcomes == {"correct": 8, "wrong": 8}
    records = RunStore(workspace).trials(summary.run_id)
    assert len(records) == 16
    edge_b = next(r for r in records if r.model == "edge-b")
    assert edge_b.parsed.rule == "lenient"
    assert edge_b.outcome == Outcome.WRONG


def test_retrieval_is_recorded_and_injected_only_for_rag_conditions(setup):
    workspace, config = setup
    summary = Runner(workspace, client_factory(by_model(ANSWERS))).run(config)
    records = RunStore(workspace).trials(summary.run_id)
    closed = next(r for r in records if r.condition == "closed_book")
    rag = next(r for r in records if r.condition == "bm25_k2")
    assert closed.retrieved == []
    assert 1 <= len(rag.retrieved) <= 2
    assert rag.retrieved[0].guideline_key == "pankreas@1"
    assert "Leitlinienauszüge" in rag.messages[-1].content
    assert "F) Ich weiß es nicht" in rag.messages[-1].content
    assert rag.completion.prompt_tokens == 50


def test_second_run_reuses_completed_trials(setup):
    workspace, config = setup
    runner = Runner(workspace, client_factory(by_model(ANSWERS)))
    runner.run(config)
    again = runner.run(config)
    assert (again.executed, again.cached) == (0, 16)
    assert again.outcomes == {"correct": 8, "wrong": 8}
    assert len(RunStore(workspace).trials(again.run_id)) == 16


def test_force_reruns_trials(setup):
    workspace, config = setup
    runner = Runner(workspace, client_factory(by_model(ANSWERS)))
    runner.run(config)
    assert runner.run(config, force=True).executed == 16


def test_model_errors_are_recorded_and_retried_on_next_run(setup):
    workspace, config = setup
    failing = {"edge-a": "Antwort: B", "edge-b": "HTTP 400"}
    first = Runner(workspace, client_factory(by_model(failing))).run(config)
    assert (first.executed, first.failed) == (16, 8)
    assert first.status == "partial"
    errors = [r for r in RunStore(workspace).trials(first.run_id) if r.status == "error"]
    assert "rejected" in errors[0].error
    second = Runner(workspace, client_factory(by_model(ANSWERS))).run(config)
    assert (second.executed, second.cached, second.failed) == (8, 8, 0)
    assert second.status == "completed"


def test_filters_restrict_execution(setup):
    workspace, config = setup
    summary = Runner(workspace, client_factory(by_model(ANSWERS))).run(
        config, Filters(models=["edge-a"], limit=3)
    )
    assert summary.planned == 3


def test_run_manifest_records_versions_and_inputs(setup):
    workspace, config = setup
    summary = Runner(workspace, client_factory(by_model(ANSWERS))).run(config)
    run = RunStore(workspace).get(summary.run_id)
    manifest = run.manifest
    assert manifest["index_id"] == config.index or manifest["index_id"].startswith(config.index)
    assert manifest["dataset"]["name"] == "qa"
    assert set(manifest["models"]) == {"edge-a", "edge-b"}
    assert manifest["grl_version"]
    assert "python" in manifest
    assert run.status == "completed"


def test_progress_callback_sees_each_executed_trial(setup):
    workspace, config = setup
    seen = []
    Runner(workspace, client_factory(by_model(ANSWERS))).run(config, progress=seen.append)
    assert len(seen) == 16
