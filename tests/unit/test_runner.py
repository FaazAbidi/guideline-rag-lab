from pathlib import Path

import pytest

from grl.experiments.config import load_experiment
from grl.experiments.planner import Filters
from grl.experiments.runner import Runner
from grl.experiments.store import RunStore
from grl.indexes import IndexStore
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
    assert (summary.planned, summary.executed, summary.cached, summary.failed) == (24, 24, 0, 0)
    assert summary.outcomes == {"correct": 12, "wrong": 12}
    records = RunStore(workspace).trials(summary.run_id)
    assert len(records) == 24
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


def test_oracle_context_contains_gold_chunks(setup):
    workspace, config = setup
    summary = Runner(workspace, client_factory(by_model(ANSWERS))).run(
        config, Filters(conditions=["oracle"])
    )
    record = RunStore(workspace).trials(summary.run_id)[0]
    assert record.retrieved
    assert "Chemotherapie" in record.messages[-1].content
    assert record.retrieved[0].guideline_key == "pankreas@1"


def test_padded_oracle_fills_gold_chunks_up_to_top_k(setup):
    workspace, config = setup
    oracle = config.conditions["oracle"]
    padded = oracle.model_copy(update={"pad": True, "top_k": 3})
    config = config.model_copy(update={"conditions": {"oracle": oracle, "oracle_k3": padded}})
    summary = Runner(workspace, client_factory(by_model(ANSWERS))).run(config)
    records = RunStore(workspace).trials(summary.run_id)
    index = IndexStore(workspace).open(config.indexes["bm25"])
    for gold in (r for r in records if r.condition == "oracle"):
        twin = next(
            r
            for r in records
            if r.condition == "oracle_k3" and (r.model, r.item_id) == (gold.model, gold.item_id)
        )
        gold_ids = {c.chunk_id for c in gold.retrieved}
        padded_ids = [c.chunk_id for c in twin.retrieved]
        found = [r.chunk.id for r in index.search(twin.retrieval_query, 3 + len(gold_ids))]
        fillers = [i for i in found if i not in gold_ids][: max(0, 3 - len(gold_ids))]
        assert twin.key != gold.key
        assert set(padded_ids) == gold_ids | set(fillers)
        assert len(set(padded_ids)) == len(padded_ids)


def test_pad_is_rejected_outside_oracle(setup):
    _, config = setup
    with pytest.raises(ValueError, match="only applies to oracle"):
        type(config).model_validate(
            {
                **config.model_dump(),
                "conditions": {"bm25": {"context": "search", "index": "bm25", "pad": True}},
            }
        )


def test_trials_record_stage_timings(setup):
    workspace, config = setup
    summary = Runner(workspace, client_factory(by_model(ANSWERS))).run(config)
    record = RunStore(workspace).trials(summary.run_id)[0]
    assert set(record.timings) == {"retrieval_s", "after_retrieval_s"}


def test_second_run_reuses_completed_trials(setup):
    workspace, config = setup
    runner = Runner(workspace, client_factory(by_model(ANSWERS)))
    runner.run(config)
    again = runner.run(config)
    assert (again.executed, again.cached) == (0, 24)
    assert again.outcomes == {"correct": 12, "wrong": 12}
    assert len(RunStore(workspace).trials(again.run_id)) == 24


def test_force_reruns_trials(setup):
    workspace, config = setup
    runner = Runner(workspace, client_factory(by_model(ANSWERS)))
    runner.run(config)
    assert runner.run(config, force=True).executed == 24


def test_model_errors_are_recorded_and_retried_on_next_run(setup):
    workspace, config = setup
    failing = {"edge-a": "Antwort: B", "edge-b": "HTTP 400"}
    first = Runner(workspace, client_factory(by_model(failing))).run(config)
    assert (first.executed, first.failed) == (24, 12)
    assert first.status == "partial"
    errors = [r for r in RunStore(workspace).trials(first.run_id) if r.status == "error"]
    assert "rejected" in errors[0].error
    second = Runner(workspace, client_factory(by_model(ANSWERS))).run(config)
    assert (second.executed, second.cached, second.failed) == (12, 12, 0)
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
    assert set(manifest["indexes"]) == {"bm25"}
    assert manifest["dataset"]["name"] == "qa"
    assert set(manifest["models"]) == {"edge-a", "edge-b"}
    assert manifest["grl_version"]
    assert "python" in manifest
    assert run.status == "completed"


def test_progress_callback_sees_each_executed_trial(setup):
    workspace, config = setup
    seen = []
    Runner(workspace, client_factory(by_model(ANSWERS))).run(config, progress=seen.append)
    assert len(seen) == 24
