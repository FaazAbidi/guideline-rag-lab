from pathlib import Path

import pytest

from grl.errors import InvalidInputError
from grl.experiments.config import load_experiment


def write(path: Path, text: str) -> Path:
    path.write_text(text)
    return path


def test_loads_conditions_with_defaults(tmp_path: Path):
    config = load_experiment(
        write(
            tmp_path / "e.yaml",
            "name: pilot\ndataset: qa\nindexes: {bm25: abc}\nmodels: [tier=edge]\n"
            "conditions:\n  closed: {context: none}\n"
            "  rag: {context: search, index: bm25, top_k: 3, prompt: mcq_de_cot_v1}\n",
        )
    )
    assert config.split == "test"
    assert config.conditions["closed"].format == "mcq4"
    assert config.conditions["closed"].prompt == "mcq_de_direct_v1"
    assert config.conditions["rag"].top_k == 3
    assert config.allow_cloud is False


@pytest.mark.parametrize(
    "condition",
    ["{context: search}", "{context: oracle}", "{context: search, index: dense}"],
)
def test_context_conditions_need_a_declared_index(tmp_path: Path, condition: str):
    text = (
        "name: p\ndataset: qa\nindexes: {bm25: abc}\nmodels: [a]\n"
        f"conditions:\n  c: {condition}\n"
    )
    with pytest.raises(InvalidInputError, match="index"):
        load_experiment(write(tmp_path / "e.yaml", text))


@pytest.mark.parametrize(
    "text",
    [
        "name: p\ndataset: qa\nmodels: []\nconditions:\n  c: {}\n",
        "name: p\ndataset: qa\nmodels: [a]\nconditions: {}\n",
        "name: p\ndataset: qa\nmodels: [a]\nconditions:\n  c: {context: magic}\n",
        "name: p\ndataset: qa\nmodels: [a]\nconditions:\n  c: {unknown_field: 1}\n",
        "[not, a, mapping]\n",
    ],
)
def test_invalid_configs_are_rejected(tmp_path: Path, text: str):
    with pytest.raises(InvalidInputError):
        load_experiment(write(tmp_path / "e.yaml", text))
