from pathlib import Path

import pytest

from grl.errors import InvalidInputError, NotFoundError
from grl.models.registry import ModelRegistry, ModelSpec
from grl.workspace import Workspace

QWEN = {
    "base_url": "http://127.0.0.1:8080/v1",
    "model": "qwen3.5-4b-q4_k_m",
    "locality": "local",
    "tier": "edge",
    "family": "qwen",
    "params_b": 4.7,
}


def spec(name: str = "qwen3.5-4b", **overrides) -> ModelSpec:
    return ModelSpec.model_validate({"name": name, **QWEN, **overrides})


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8080/v1",
        "http://localhost:8080/v1",
        "http://[::1]:8080/v1",
        "http://192.168.1.20:8080/v1",
        "http://10.0.0.5/v1",
        "http://gpu-node01:8000/v1",
        "http://workstation.local:8000/v1",
    ],
)
def test_local_models_accept_private_addresses(url: str):
    assert spec(base_url=url).locality == "local"


@pytest.mark.parametrize("url", ["https://api.openai.com/v1", "http://8.8.8.8/v1"])
def test_local_models_reject_public_addresses(url: str):
    with pytest.raises(ValueError, match="cloud"):
        spec(base_url=url)


def test_cloud_models_may_use_public_addresses():
    assert spec(base_url="https://api.example.com/v1", locality="cloud").locality == "cloud"


def test_decoding_defaults_are_deterministic():
    decoding = spec().decoding
    assert decoding.temperature == 0
    assert decoding.top_p == 1
    assert decoding.seed is not None


def test_fingerprint_changes_with_settings_that_affect_outputs():
    base = spec()
    assert base.fingerprint == spec().fingerprint
    assert base.fingerprint != spec(model="other").fingerprint
    changed = spec(decoding={"temperature": 0.7})
    assert base.fingerprint != changed.fingerprint
    assert base.fingerprint == spec(concurrency=4, timeout_s=999).fingerprint


@pytest.fixture
def registry(tmp_path: Path) -> ModelRegistry:
    return ModelRegistry(Workspace.init(tmp_path / "ws"))


def write(path: Path, text: str) -> Path:
    path.write_text(text)
    return path


def test_add_merges_models_from_yaml(registry: ModelRegistry, tmp_path: Path):
    first = write(
        tmp_path / "a.yaml",
        "qwen3.5-4b:\n  base_url: http://127.0.0.1:8080/v1\n  model: q\n  tier: edge\n",
    )
    second = write(
        tmp_path / "b.yaml",
        "gemma-4-e4b:\n  base_url: http://127.0.0.1:8081/v1\n  model: g\n  tier: edge\n",
    )
    registry.add(first)
    added = registry.add(second)
    assert [m.name for m in added] == ["gemma-4-e4b"]
    assert [m.name for m in registry.all()] == ["gemma-4-e4b", "qwen3.5-4b"]


def test_add_replaces_existing_model(registry: ModelRegistry, tmp_path: Path):
    registry.add(write(tmp_path / "a.yaml", "m:\n  base_url: http://127.0.0.1:1/v1\n  model: x\n"))
    registry.add(write(tmp_path / "b.yaml", "m:\n  base_url: http://127.0.0.1:1/v1\n  model: y\n"))
    assert registry.get("m").model == "y"


def test_invalid_yaml_is_rejected(registry: ModelRegistry, tmp_path: Path):
    with pytest.raises(InvalidInputError):
        registry.add(write(tmp_path / "a.yaml", "m:\n  model: x\n"))
    with pytest.raises(InvalidInputError):
        registry.add(write(tmp_path / "b.yaml", "- not a mapping\n"))


def test_unknown_model(registry: ModelRegistry):
    with pytest.raises(NotFoundError):
        registry.get("nope")


def test_select_by_names_and_tags(registry: ModelRegistry, tmp_path: Path):
    registry.add(
        write(
            tmp_path / "m.yaml",
            "a:\n  base_url: http://127.0.0.1:1/v1\n  model: a\n  tier: edge\n"
            "b:\n  base_url: http://127.0.0.1:1/v1\n  model: b\n  tier: large\n"
            "c:\n  base_url: http://127.0.0.1:1/v1\n  model: c\n  tier: edge\n",
        )
    )
    assert [m.name for m in registry.select(["tier=edge"])] == ["a", "c"]
    assert [m.name for m in registry.select(["b", "tier=edge"])] == ["b", "a", "c"]
    with pytest.raises(NotFoundError):
        registry.select(["tier=missing"])
