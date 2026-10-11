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
            "name: pilot\ndataset: qa\nindex: abc\nmodels: [tier=edge]\n"
            "conditions:\n  closed: {retriever: none}\n  rag: {retriever: bm25, top_k: 3, prompt: mcq_de_cot_v1}\n",
        )
    )
    assert config.split == "test"
    assert config.conditions["closed"].format == "mcq4"
    assert config.conditions["closed"].prompt == "mcq_de_direct_v1"
    assert config.conditions["rag"].top_k == 3
    assert config.allow_cloud is False


def test_bm25_conditions_need_an_index(tmp_path: Path):
    with pytest.raises(InvalidInputError, match="index"):
        load_experiment(
            write(
                tmp_path / "e.yaml",
                "name: p\ndataset: qa\nmodels: [a]\nconditions:\n  rag: {retriever: bm25}\n",
            )
        )


@pytest.mark.parametrize(
    "text",
    [
        "name: p\ndataset: qa\nmodels: []\nconditions:\n  c: {}\n",
        "name: p\ndataset: qa\nmodels: [a]\nconditions: {}\n",
        "name: p\ndataset: qa\nmodels: [a]\nconditions:\n  c: {retriever: magic}\n",
        "name: p\ndataset: qa\nmodels: [a]\nconditions:\n  c: {unknown_field: 1}\n",
        "[not, a, mapping]\n",
    ],
)
def test_invalid_configs_are_rejected(tmp_path: Path, text: str):
    with pytest.raises(InvalidInputError):
        load_experiment(write(tmp_path / "e.yaml", text))
