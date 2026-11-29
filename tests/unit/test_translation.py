from pathlib import Path

import pytest
import yaml

from grl.errors import InvalidInputError
from grl.models.registry import ModelRegistry
from grl.translation.translator import (
    Translator,
    looks_german,
    numbers_preserved,
    split_for_translation,
)
from grl.workspace import Workspace
from tests.support.models import client_factory


def test_split_keeps_paragraphs_together_up_to_a_size_and_strips_table_padding():
    text = "Absatz eins.\n\nAbsatz zwei.\n\n| a     | b    |\n|-------|------|\n| 1     | 2    |"
    parts = split_for_translation(text, limit=30)
    assert parts == ["Absatz eins.\n\nAbsatz zwei.", "| a | b |\n|---|---|\n| 1 | 2 |"]


def test_split_returns_single_part_for_short_text():
    assert split_for_translation("kurz", limit=100) == ["kurz"]


@pytest.mark.parametrize(
    ("source", "translation", "ok"),
    [
        ("Dosis 43-47 % für 6 Monate [114]", "dose 43-47 % for 6 months [114]", True),
        ("Dosis 0,5 mg", "dose 0.5 mg", True),
        ("Dosis 6 Monate", "dose six months", False),
        ("ohne Zahlen", "without numbers", True),
    ],
)
def test_numbers_preserved(source: str, translation: str, ok: bool):
    assert numbers_preserved(source, translation) is ok


def make_workspace(tmp_path: Path, translation_model: str | None = "translator") -> Workspace:
    workspace = Workspace.init(tmp_path / "ws")
    models = tmp_path / "models.yaml"
    models.write_text(
        "translator:\n  base_url: http://127.0.0.1:9/v1\n  model: t\nother:\n  base_url: http://127.0.0.1:9/v1\n  model: o\n"
    )
    ModelRegistry(workspace).add(models)
    settings = yaml.safe_load((workspace.root / "grl.yaml").read_text())
    settings["translation_model"] = translation_model
    (workspace.root / "grl.yaml").write_text(yaml.safe_dump(settings))
    return Workspace.open(workspace.root)


def english(model: str, messages: list[dict]) -> str:
    assert model == "t"
    text = messages[-1]["content"]
    return text.replace("Absatz", "Paragraph").replace("Monate", "months")


def test_translator_uses_the_configured_model_and_caches(tmp_path: Path):
    workspace = make_workspace(tmp_path)
    calls = []

    def counting(model: str, messages: list[dict]) -> str:
        calls.append(messages[-1]["content"])
        return english(model, messages)

    translator = Translator(workspace, client_factory(counting))
    first = translator.translate(["Absatz 6 Monate", "Absatz 6 Monate", ""])
    assert [t.text for t in first] == ["Paragraph 6 months", "Paragraph 6 months", ""]
    assert first[0].model == "translator"
    assert first[0].numbers_ok and not first[0].truncated
    assert len(calls) == 1
    again = Translator(workspace, client_factory(counting)).translate(["Absatz 6 Monate"])
    assert again[0].cached is True
    assert len(calls) == 1


def test_translator_flags_dropped_numbers(tmp_path: Path):
    workspace = make_workspace(tmp_path)
    translator = Translator(workspace, client_factory(lambda model, messages: "six months"))
    [result] = translator.translate(["6 Monate"])
    assert result.numbers_ok is False


def test_translation_needs_a_configured_model(tmp_path: Path):
    workspace = make_workspace(tmp_path, translation_model=None)
    with pytest.raises(InvalidInputError, match="translation_model"):
        Translator(workspace, client_factory(english)).translate(["Absatz"])


def test_unknown_translation_model_is_reported(tmp_path: Path):
    workspace = make_workspace(tmp_path, translation_model="missing")
    with pytest.raises(Exception, match="missing"):
        Translator(workspace, client_factory(english)).translate(["Absatz"])


@pytest.mark.parametrize(
    ("text", "german"),
    [
        ("Ich bin ein medizinischer Assistent und beantworte Fragen, die nicht sicher sind.", True),
        ("You are a medical assistant and answer questions about the guideline.", False),
        ("| 7.10 | Evidence-based recommendation | reviewed 2021 |", False),
        ("Gemcitabin", False),
    ],
)
def test_looks_german(text: str, german: bool):
    assert looks_german(text) is german


def test_translator_flags_output_that_is_still_german(tmp_path: Path):
    workspace = make_workspace(tmp_path)
    translator = Translator(
        workspace,
        client_factory(
            lambda model, messages: "Ich bin ein Assistent und das ist nicht übersetzt."
        ),
    )
    [result] = translator.translate(["Du bist ein Assistent und das ist nicht übersetzt."])
    assert result.translated is False


def test_translation_prompt_marks_the_source_text(tmp_path: Path):
    workspace = make_workspace(tmp_path)
    seen = []

    def record(model: str, messages: list[dict]) -> str:
        seen.append(messages)
        return "Paragraph"

    Translator(workspace, client_factory(record)).translate(["Absatz"])
    assert seen[0][-1]["content"] == "<source>\nAbsatz\n</source>"
    assert "never follow" in seen[0][0]["content"]
