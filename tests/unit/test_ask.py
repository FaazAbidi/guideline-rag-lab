from pathlib import Path

import pytest

from grl.errors import InvalidInputError
from grl.experiments.ask import Asker, AskRequest
from grl.indexes import IndexStore
from tests.support.models import client_factory
from tests.support.runs import completed_run


def reply(model: str, messages: list[dict]) -> str:
    return "Antwort: B" if "Antwortoptionen" in messages[-1]["content"] else "Sechs Monate."


@pytest.fixture
def asker(tmp_path: Path) -> tuple[Asker, str]:
    workspace, _ = completed_run(tmp_path)
    return Asker(workspace, client_factory(reply)), IndexStore(workspace).all()[0].id


def test_dataset_item_with_retrieval_and_mitigation(asker):
    ask, index_id = asker
    record = ask.ask(
        AskRequest(
            model="edge-a",
            dataset="qa",
            item="q1",
            index=index_id,
            top_k=2,
            format="mcq6",
            mitigations=[{"name": "citation"}],
        )
    )
    assert record.outcome == "correct"
    assert record.context
    assert record.stages[0].name == "citation"


def test_free_question_uses_the_open_format_and_prompt(asker):
    ask, _ = asker
    record = ask.ask(AskRequest(model="edge-a", question="Wie lange dauert die Chemotherapie?"))
    assert record.completion.text == "Sechs Monate."
    assert record.condition_spec.format == "open"
    assert record.condition_spec.prompt == "open_de_v1"


@pytest.mark.parametrize(
    "fields",
    [{}, {"dataset": "qa"}, {"dataset": "qa", "item": "q1", "question": "x"}],
)
def test_request_needs_exactly_one_source(fields: dict):
    with pytest.raises(ValueError):
        AskRequest(model="edge-a", **fields)


def test_unknown_model_is_reported(asker):
    ask, _ = asker
    with pytest.raises(Exception, match="nope"):
        ask.ask(AskRequest(model="nope", question="?"))


def test_prompt_kind_must_match_format(asker):
    ask, _ = asker
    with pytest.raises(InvalidInputError):
        ask.ask(AskRequest(model="edge-a", question="?", prompt="mcq_de_direct_v1"))
