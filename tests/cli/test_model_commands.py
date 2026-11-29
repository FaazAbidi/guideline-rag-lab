from pathlib import Path

from tests.cli.conftest import Invoke, payload


def test_list_and_show_models(invoke: Invoke, lab: dict):
    names = [m["name"] for m in payload(invoke("models", "list", "--json"))["models"]]
    assert names == ["good", "judge", "vague"]
    shown = payload(invoke("models", "show", "good", "--json"))["model"]
    assert shown["tier"] == "edge"
    assert len(shown["fingerprint"]) == 16


def test_check_reaches_endpoint_and_finds_model(invoke: Invoke, lab: dict):
    data = payload(invoke("models", "check", "good", "--json"))
    assert data["reachable"] is True
    assert data["served"] is True
    assert data["reply"] == "Antwort: B"


def test_check_unreachable_endpoint_fails(invoke: Invoke, workspace_dir: Path, tmp_path: Path):
    invoke("init", str(workspace_dir))
    models = tmp_path / "m.yaml"
    models.write_text("down:\n  base_url: http://127.0.0.1:9/v1\n  model: x\n  max_retries: 0\n")
    invoke("models", "add", str(models))
    data = payload(invoke("models", "check", "down", "--json", expect=1))
    assert data["error"]["code"] == "model_error"


def test_add_rejects_public_local_model(invoke: Invoke, workspace_dir: Path, tmp_path: Path):
    invoke("init", str(workspace_dir))
    models = tmp_path / "m.yaml"
    models.write_text("bad:\n  base_url: https://api.example.com/v1\n  model: x\n")
    assert (
        payload(invoke("models", "add", str(models), "--json", expect=2))["error"]["code"]
        == "invalid_input"
    )


def test_mitigations_list_shows_names_and_settings(invoke: Invoke):
    data = payload(invoke("mitigations", "list", "--json"))
    by_name = {m["name"]: m for m in data["mitigations"]}
    assert set(by_name) == {"rerank", "nli_filter", "abstention", "citation", "compression"}
    assert by_name["rerank"]["settings"]["keep"]["default"] == 5


def test_translate_command(invoke: Invoke, lab: dict, workspace_dir):
    settings = workspace_dir / "grl.yaml"
    settings.write_text(settings.read_text() + "translation_model: good\n")
    data = payload(invoke("models", "translate", "6 Monate", "--json"))
    assert data["translations"][0]["model"] == "good"
