from pathlib import Path

import pytest

from grl.datasets.importers import import_cpgqa_de
from grl.datasets.store import DatasetStore
from grl.errors import InvalidInputError
from grl.experiments.config import load_experiment
from grl.experiments.planner import Filters, Planner
from grl.experiments.report import summarize
from grl.experiments.runner import Runner
from grl.experiments.store import RunStore
from grl.pipeline.prompts import PromptLibrary
from tests.support.cpgqa import GUIDELINE_MAP, write_cpgqa_de
from tests.support.experiments import ITEMS, experiment_workspace, experiment_yaml
from tests.support.models import client_factory

OPEN = """
  open_rag: {context: search, index: bm25, top_k: 2, format: open, prompt: open_de_v1}
  open_wrong_prompt: {context: none, format: open}
  mcq_open_prompt: {context: none, format: mcq4, prompt: open_de_v1}
  open_abstain: {context: none, format: open, prompt: open_de_v1, mitigations: [{name: abstention}]}
"""


def test_cpgqa_de_reference_answer_is_the_correct_answer_text(tmp_path: Path):
    items = import_cpgqa_de(write_cpgqa_de(tmp_path / "c"), GUIDELINE_MAP)
    assert items[0].reference_answer == "Brustwandsyndrom"


def test_prompt_templates_declare_their_kind():
    library = PromptLibrary()
    assert library.get("open_de_v1").kind == "open"
    assert library.get("mcq_de_direct_v1").kind == "mcq"


def test_open_template_has_no_options():
    messages = PromptLibrary().get("open_de_v1").render("Wie lange?", {}, [])
    assert "Antwortoptionen" not in messages[-1].content
    assert "Wie lange?" in messages[-1].content


@pytest.fixture
def setup(tmp_path: Path):
    workspace, index_id = experiment_workspace(tmp_path)
    items = [i.model_copy(update={"reference_answer": "6 Monate"}) for i in ITEMS]
    DatasetStore(workspace).save(
        "qa", items, source_format="jsonl", trainable=False, sources={}, replace=True
    )
    path = tmp_path / "e.yaml"
    path.write_text(experiment_yaml(index_id) + OPEN)
    return workspace, load_experiment(path)


@pytest.mark.parametrize("condition", ["open_wrong_prompt", "mcq_open_prompt", "open_abstain"])
def test_format_and_prompt_kind_must_agree(setup, condition: str):
    workspace, config = setup
    with pytest.raises(InvalidInputError):
        Planner(workspace).plan(config, Filters(conditions=[condition]))


def test_open_trials_store_free_text_without_an_outcome(setup):
    workspace, config = setup
    runner = Runner(
        workspace, client_factory(lambda model, messages: "Die Therapie dauert sechs Monate.")
    )
    summary = runner.run(config, Filters(models=["edge-a"], conditions=["open_rag"]))
    records = RunStore(workspace).trials(summary.run_id)
    assert all(r.status == "ok" and r.outcome is None and r.parsed is None for r in records)
    assert records[0].completion.text == "Die Therapie dauert sechs Monate."
    [group] = summarize(RunStore(workspace).rows(summary.run_id), ["condition"])
    assert (group.n, group.unjudged) == (0, 4)
