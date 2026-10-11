from pathlib import Path

import pytest

from grl.datasets.models import Item
from grl.datasets.store import DatasetStore
from grl.experiments.config import load_experiment
from grl.experiments.planner import Filters, Planner
from grl.experiments.runner import Runner
from grl.experiments.store import RunStore
from tests.support.experiments import ITEMS, experiment_workspace, experiment_yaml, mcq
from tests.support.models import client_factory

HISTORY = """
  history2: {context: search, index: bm25, top_k: 2, format: mcq4, history: {turns: 2}}
  history2_full: {context: search, index: bm25, top_k: 2, format: mcq4, history: {turns: 2, query: history}}
  history_any: {context: none, format: mcq4, history: {turns: 3, source: any}}
"""

OTHER_GUIDELINE = Item(
    id="b0",
    guideline_key="brustschmerz@1",
    question="Was ist die häufigste Ursache von Brustschmerz?",
    formats=mcq("A"),
)


@pytest.fixture
def setup(tmp_path: Path):
    workspace, index_id = experiment_workspace(tmp_path)
    datasets = DatasetStore(workspace)
    datasets.save(
        "qa",
        [*ITEMS, OTHER_GUIDELINE],
        source_format="jsonl",
        trainable=False,
        sources={},
        replace=True,
    )
    path = tmp_path / "e.yaml"
    path.write_text(experiment_yaml(index_id) + HISTORY)
    return workspace, load_experiment(path)


def plan(setup, condition: str):
    workspace, config = setup
    return Planner(workspace).plan(config, Filters(models=["edge-a"], conditions=[condition]))


def test_history_uses_other_items_from_the_same_guideline(setup):
    trials = plan(setup, "history2").trials
    for trial in trials[:4]:
        ids = [h.id for h in trial.history]
        assert len(ids) == 2
        assert trial.item.id not in ids
        assert all(h.guideline_key == trial.item.guideline_key for h in trial.history)
    assert trials[4].history == []


def test_history_selection_is_deterministic_and_part_of_the_key(setup):
    first = plan(setup, "history2").trials
    assert [t.history for t in first] == [t.history for t in plan(setup, "history2").trials]
    closed = {t.key for t in plan(setup, "bm25_k2").trials}
    assert not {t.key for t in first} & closed


def test_history_from_any_guideline(setup):
    trial = plan(setup, "history_any").trials[0]
    assert len(trial.history) == 3


def responder(model: str, messages: list[dict]) -> str:
    return "Antwort: B"


def run(setup, condition: str):
    workspace, config = setup
    summary = Runner(workspace, client_factory(responder)).run(
        config, Filters(models=["edge-a"], conditions=[condition], items=["q0"])
    )
    return RunStore(workspace).trials(summary.run_id)[0]


def test_history_turns_precede_the_question_with_gold_answers(setup):
    record = run(setup, "history2")
    roles = [m.role for m in record.messages]
    assert roles == ["system", "user", "assistant", "user", "assistant", "user"]
    assert record.messages[2].content == "Antwort: B"
    assert "Antwortoptionen" in record.messages[1].content
    assert "Leitlinienauszüge" not in record.messages[1].content
    assert "Leitlinienauszüge" in record.messages[-1].content
    assert record.history_item_ids and len(record.history_item_ids) == 2


def test_retrieval_query_can_include_the_history(setup):
    plain = run(setup, "history2")
    full = run(setup, "history2_full")
    assert plain.retrieval_query == ITEMS[0].question
    assert full.retrieval_query.endswith(ITEMS[0].question)
    assert len(full.retrieval_query) > len(plain.retrieval_query)
