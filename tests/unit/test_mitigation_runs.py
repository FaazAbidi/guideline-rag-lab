import json
from pathlib import Path

import pytest

from grl.errors import InvalidInputError
from grl.experiments.config import load_experiment
from grl.experiments.planner import Filters, Planner
from grl.experiments.runner import Runner
from grl.experiments.store import RunStore
from tests.support.experiments import experiment_workspace, experiment_yaml
from tests.support.models import client_factory
from tests.support.scorers import OverlapScorer

CONDITIONS = """
  reranked: {context: search, index: bm25, top_k: 4, format: mcq6, mitigations: [{name: rerank, keep: 1}]}
  filtered: {context: search, index: bm25, top_k: 4, format: mcq6, mitigations: [{name: nli_filter, threshold: 0.3}]}
  cautious: {context: search, index: bm25, top_k: 2, format: mcq6, mitigations: [{name: abstention}, {name: citation}]}
  confident: {context: search, index: bm25, top_k: 2, format: mcq6, mitigations: [{name: abstention, mode: threshold, threshold: 0.9}]}
  compressed: {context: search, index: bm25, top_k: 2, format: mcq6, mitigations: [{name: compression}]}
"""


@pytest.fixture
def setup(tmp_path: Path):
    workspace, index_id = experiment_workspace(tmp_path)
    path = tmp_path / "e.yaml"
    path.write_text(experiment_yaml(index_id) + CONDITIONS)
    return workspace, load_experiment(path)


def responder(model: str, messages: list[dict]) -> str:
    if "Fasse die für diese Frage relevanten Informationen zusammen" in messages[-1]["content"]:
        return "Die adjuvante Chemotherapie soll sechs Monate dauern."
    return "Laut [1]: Antwort: B"


def run(setup, condition: str):
    workspace, config = setup
    runner = Runner(
        workspace, client_factory(responder), scorer_factory=lambda kind, model: OverlapScorer()
    )
    summary = runner.run(config, Filters(models=["edge-a"], conditions=[condition], limit=1))
    return RunStore(workspace).trials(summary.run_id)[0]


def test_rerank_trims_context_and_keeps_raw_retrieval(setup):
    record = run(setup, "reranked")
    assert len(record.context) == 1
    assert {c.chunk_id for c in record.context} <= {r.chunk_id for r in record.retrieved}
    assert record.stages[0].name == "rerank"
    assert record.messages[-1].content.count("[1]") == 1
    assert "[2]" not in record.messages[-1].content


def test_nli_filter_stage_is_recorded(setup):
    record = run(setup, "filtered")
    assert record.stages[0].name == "nli_filter"
    assert set(record.stages[0].details["scores"]) == {r.chunk_id for r in record.retrieved}


def test_instructions_are_added_to_the_system_prompt(setup):
    record = run(setup, "cautious")
    system = record.messages[0].content
    assert "Ich weiß es nicht" in system
    assert "eckigen Klammern" in system
    assert record.instructions and len(record.instructions) == 2
    assert record.stages[-1].details["cited"] == [record.context[0].chunk_id]


def test_threshold_abstention_requests_logprobs(setup):
    record = run(setup, "confident")
    assert record.stages[-1].name == "abstention"
    assert record.stages[-1].details["confidence"] is None
    assert record.outcome == "correct"


def test_compression_summary_becomes_the_context(setup):
    record = run(setup, "compressed")
    assert len(record.context) == 1
    assert "Die adjuvante Chemotherapie soll sechs Monate dauern." in record.messages[-1].content
    assert record.stages[0].details["summary"].startswith("Die adjuvante")


def test_mitigations_change_trial_keys(setup):
    workspace, config = setup
    plan = Planner(workspace).plan(
        config, Filters(conditions=["bm25_k2", "cautious"], items=["q0"], models=["edge-a"])
    )
    assert len({t.key for t in plan.trials}) == 2


def test_abstention_needs_a_format_with_an_abstain_option(tmp_path: Path):
    workspace, index_id = experiment_workspace(tmp_path)
    path = tmp_path / "e.yaml"
    path.write_text(
        experiment_yaml(index_id)
        + "  bad: {context: none, format: mcq4, mitigations: [{name: abstention}]}\n"
    )
    with pytest.raises(InvalidInputError, match="abstain"):
        Planner(workspace).plan(load_experiment(path), Filters(conditions=["bad"]))


def test_unknown_mitigation_is_rejected(tmp_path: Path):
    workspace, index_id = experiment_workspace(tmp_path)
    path = tmp_path / "e.yaml"
    path.write_text(
        experiment_yaml(index_id) + "  bad: {context: none, mitigations: [{name: magic}]}\n"
    )
    with pytest.raises(InvalidInputError):
        load_experiment(path)


def test_records_serialise(setup):
    record = run(setup, "cautious")
    assert json.loads(record.model_dump_json())["stages"]
