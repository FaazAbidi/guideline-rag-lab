import yaml
from fastapi.testclient import TestClient

from grl.web.app import create_app
from grl.workspace import Workspace
from tests.support.models import client_factory


def configure(workspace: Workspace, model: str | None) -> Workspace:
    path = workspace.root / "grl.yaml"
    settings = yaml.safe_load(path.read_text())
    settings["translation_model"] = model
    path.write_text(yaml.safe_dump(settings))
    return Workspace.open(workspace.root)


def english(model: str, messages: list[dict]) -> str:
    return messages[-1]["content"].replace("Monate", "months")


def test_translate_returns_translations_in_order(lab):
    client, _ = lab
    workspace = configure(client.app.state.context.workspace, "edge-a")
    api = TestClient(create_app(workspace, client_factory=client_factory(english)))
    response = api.post("/api/translate", json={"texts": ["6 Monate", "12 Monate"]})
    assert response.status_code == 200
    body = response.json()
    assert [t["text"] for t in body["translations"]] == ["6 months", "12 months"]
    assert body["translations"][0]["model"] == "edge-a"


def test_translate_without_configuration_is_unprocessable(lab):
    client, _ = lab
    response = client.post("/api/translate", json={"texts": ["6 Monate"]})
    assert response.status_code == 422
    assert "translation_model" in response.json()["error"]["message"]
