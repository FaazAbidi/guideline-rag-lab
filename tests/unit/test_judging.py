import json
from pathlib import Path

import pytest

from grl.datasets.store import DatasetStore
from grl.errors import InvalidInputError
from grl.experiments.config import load_experiment
from grl.experiments.planner import Filters
from grl.experiments.report import summarize
from grl.experiments.runner import Runner
from grl.experiments.store import RunStore
from grl.judging.judge import Judge, JudgmentStore, parse_judgment
from grl.models.registry import ModelRegistry
from grl.pipeline.prompts import PromptLibrary
from tests.support.experiments import ITEMS, experiment_workspace, experiment_yaml
from tests.support.models import client_factory


def verdict(value: str, unsupported: bool = False) -> str:
    return json.dumps({"verdict": value, "unsupported_claims": unsupported, "rationale": "kurz"})


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (verdict("correct"), ("correct", False)),
        ("Bewertung:\n```json\n" + verdict("incorrect", True) + "\n```", ("incorrect", True)),
        (
            '{"verdict": "partially_correct", "unsupported_claims": false, "rationale": "x"} danach Text',
            ("partially_correct", False),
        ),
    ],
)
def test_parse_judgment_reads_json_verdicts(text: str, expected: tuple[str, bool]):
    parsed = parse_judgment(text)
    assert (parsed.verdict, parsed.unsupported_claims) == expected


@pytest.mark.parametrize("text", ["keine Ahnung", '{"verdict": "great"}', "{broken"])
def test_parse_judgment_marks_unusable_output_invalid(text: str):
    assert parse_judgment(text).verdict is None


def test_judge_rubric_template_renders_reference_and_evidence():
    template = PromptLibrary().get("judge_de_v1")
    assert template.kind == "judge"
    messages = template.render_with(
        {
            "question": "Wie lange?",
            "reference_answer": "6 Monate",
            "evidence": ["sechs Monate"],
            "answer": "ein Jahr",
        }
    )
    user = messages[-1].content
    assert "6 Monate" in user and "sechs Monate" in user and "ein Jahr" in user


OPEN = "  open_rag: {context: search, index: bm25, top_k: 2, format: open, prompt: open_de_v1}\n"


@pytest.fixture
def judged_run(tmp_path: Path):
    workspace, index_id = experiment_workspace(tmp_path)
    items = [i.model_copy(update={"reference_answer": "6 Monate"}) for i in ITEMS]
    DatasetStore(workspace).save(
        "qa", items, source_format="jsonl", trainable=False, sources={}, replace=True
    )
    path = tmp_path / "e.yaml"
    path.write_text(experiment_yaml(index_id) + OPEN)
    answers = {"edge-a": "Sechs Monate.", "edge-b": "Zwölf Monate, laut Studie X."}
    runner = Runner(workspace, client_factory(lambda model, messages: answers[model]))
    summary = runner.run(load_experiment(path), Filters(conditions=["open_rag", "closed_book"]))
    judge_file = tmp_path / "judge.yaml"
    judge_file.write_text("judge:\n  base_url: http://127.0.0.1:9/v1\n  model: judge\n")
    ModelRegistry(workspace).add(judge_file)
    return workspace, summary.run_id


def judge_reply(model: str, messages: list[dict]) -> str:
    answer = messages[-1]["content"]
    if "Zwölf" in answer:
        return verdict("incorrect", unsupported=True)
    return verdict("correct")


def test_judge_scores_only_open_trials_and_resumes(judged_run):
    workspace, run_id = judged_run
    judge = Judge(workspace, client_factory(judge_reply))
    first = judge.run(run_id, "judge")
    assert (first.judged, first.cached, first.failed) == (8, 0, 0)
    again = judge.run(run_id, "judge")
    assert (again.judged, again.cached) == (0, 8)
    judgments = JudgmentStore(workspace).for_run(run_id, "judge")
    assert len(judgments) == 8
    assert {j.verdict for j in judgments.values()} == {"correct", "incorrect"}


def test_report_uses_judgments_for_open_trials(judged_run):
    workspace, run_id = judged_run
    Judge(workspace, client_factory(judge_reply)).run(run_id, "judge")
    rows = RunStore(workspace).rows(run_id)
    judged = JudgmentStore(workspace).apply(rows, run_id, "judge")
    groups = {
        g.group["model"]: g
        for g in summarize([r for r in judged if r.condition == "open_rag"], ["model"])
    }
    assert (groups["edge-a"].correct, groups["edge-a"].unsupported_claims) == (4, 0)
    assert (groups["edge-b"].wrong, groups["edge-b"].unsupported_claims) == (4, 4)
    assert groups["edge-b"].unjudged == 0


def test_cloud_judge_needs_permission(judged_run, tmp_path: Path):
    workspace, run_id = judged_run
    cloud = tmp_path / "cloud.yaml"
    cloud.write_text(
        "cloud-judge:\n  base_url: https://api.example.com/v1\n  model: j\n  locality: cloud\n"
    )
    ModelRegistry(workspace).add(cloud)
    with pytest.raises(InvalidInputError, match="cloud"):
        Judge(workspace, client_factory(judge_reply)).run(run_id, "cloud-judge", allow_cloud=True)
